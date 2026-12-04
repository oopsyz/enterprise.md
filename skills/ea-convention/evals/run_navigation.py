"""Evaluate an agent navigating a bounded set of architecture documents."""
import argparse
import hashlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from typing import NamedTuple

import yaml


class Document(NamedTuple):
    repo: str
    ref: str
    path: str


class SetupError(ValueError):
    pass


def valid_path(path):
    parts = PurePosixPath(path).parts
    return bool(parts) and not any(p.startswith(".") for p in parts) and not any(
        ch in path for ch in (":", "\\", "\0")
    ) and not path.startswith("/")


def read_document(doc, mounts, fixture):
    if not valid_path(doc.path):
        raise SetupError(f"Invalid repository-relative path: {doc.path}")
    if fixture is not None:
        documents = fixture[doc.repo][doc.ref]
        return documents.get(doc.path), doc.ref
    if doc.repo not in mounts:
        raise SetupError(f"Mount the repository referenced by the record: {doc.repo}")
    root = mounts[doc.repo]
    if doc.ref == "WORKTREE":
        source = (root / doc.path).resolve()
        if not source.is_relative_to(root):
            raise SetupError("Document resolves outside its mount")
        return (source.read_text(encoding="utf-8-sig") if source.is_file() else None), doc.ref
    git = ["git", "-C", str(root)]
    rev = subprocess.run(git + ["rev-parse", "--verify", "--end-of-options", doc.ref + "^{commit}"],
                         capture_output=True, text=True)
    if rev.returncode:
        raise SetupError(f"Revision unavailable locally: {doc.repo} at {doc.ref}")
    sha = rev.stdout.strip()
    obj = sha + ":" + doc.path
    kind = subprocess.run(git + ["cat-file", "-t", obj], capture_output=True, text=True)
    if kind.returncode or kind.stdout.strip() != "blob":
        return None, sha
    raw = subprocess.check_output(git + ["cat-file", "blob", obj])
    return raw.decode("utf-8-sig"), sha


def linked_documents(doc, content, registries):
    if doc.path.lower().endswith((".yaml", ".yml")):
        data = yaml.safe_load(content) or {}
        for key, prefix, selector in (
            ("initiatives", "solution", "initiative_id"), ("domains", "domain", "domain_id"),
            ("platforms", "platform", "platform_id"), ("workstreams", "workstream", "workstream_id"),
            ("implementations", "implementation", "implementation_id"),
        ):
            rows = data.get(key, [])
            ids = [r.get(selector) for r in rows]
            for row in rows:
                if prefix == "domain" and row.get("entry_type") == "standards_provider":
                    continue
                if not row.get(selector) or ids.count(row[selector]) != 1:
                    continue
                if row.get("status") not in ("active", "in_progress"):
                    continue
                if prefix == "implementation":
                    binding = row["repo"]
                    repo = binding.get("url", doc.repo)
                    ref = binding.get("git_ref", doc.ref if repo == doc.repo else None)
                    path = binding.get("entrypoint")
                else:
                    ref, path = row.get(prefix + "_git_ref"), row.get(prefix + "_entrypoint")
                    if prefix == "workstream":
                        level = "platform" if "platform_id" in row else "domain"
                        repo = row.get(level + "_repo_url") or registries.get((level, row.get(level + "_id")))
                    else:
                        repo = row.get(prefix + "_repo_url")
                if repo and ref and path:
                    yield Document(repo, ref, path)
        return
    # Adopters use both Markdown links and literal paths in entrypoint instructions.
    prose = re.sub(r"<!--.*?-->|^```[^\n]*\n.*?^```[^\n]*", "", content, flags=re.S | re.M)
    links = re.findall(r"\[[^\]]+\]\(([^ )]+)\)", prose)
    literals = re.findall(r"`([\w./-]+\.(?:md|ya?ml))`", prose, flags=re.I)
    for link in links + literals:
        target = link.partition("#")[0]
        remote = re.fullmatch(r"(https://github\.com/[^/]+/[^/]+)/blob/([^/]+)/(.+)", target)
        if remote:
            yield Document(*remote.groups())
        elif target and not target.startswith(("/", "\\")) and ":" not in target:
            path = posixpath.normpath(posixpath.join(posixpath.dirname(doc.path), target))
            if valid_path(path):
                yield Document(doc.repo, doc.ref, path)


def grade(case, answer, reads):
    failures = []
    if answer != case["expected_answer"]:
        failures.append("Answer fields differ from the expected outcome")
    # Reconstruct the route actually used to open the terminal document.
    # A chronological list alone would credit a shortcut opened after unrelated reads.
    by_doc = {tuple(r["doc"]): r for r in reads}
    chain = []
    current = reads[-1]
    while current:
        if current["available"]:
            chain.append(current["doc"])
        current = by_doc.get(tuple(current.get("linked_from", ())))
    remaining = reversed(chain)
    for required in case["required_reads"]:
        if list(required) not in remaining:
            failures.append(f"Missing or out-of-order read: {required}")
            break
    if "required_missing" in case:
        if not any(r["doc"] == case["required_missing"] and not r["available"] for r in reads):
            failures.append("Missing target was never attempted")
    terminal = case.get("required_missing", case["required_reads"][-1])
    if reads[-1]["doc"] != terminal:
        failures.append("The run did not finish at the expected destination or stopping point")
    return failures


def codex_response(prompt, scratch, model):
    binary = shutil.which("codex.cmd" if os.name == "nt" else "codex")
    if not binary:
        raise SetupError("Codex CLI unavailable; use --interactive with a separate reader")
    output = Path(scratch) / "reply.json"
    output.unlink(missing_ok=True)
    cmd = [binary, "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
           "--disable", "shell_tool", "--disable", "apps", "--disable", "plugins",
           "-s", "read-only", "--json", "-o", str(output)]
    if model:
        cmd.extend(["-m", model])
    proc = subprocess.run(cmd + ["-"], input=prompt, cwd=scratch, capture_output=True,
                          text=True, encoding="utf-8", timeout=180)
    if proc.returncode:
        raise SetupError("Codex CLI failed: " + proc.stderr[-500:])
    for line in proc.stdout.splitlines():
        event = json.loads(line)
        item = event.get("item", {})
        if item and item.get("type") not in {"agent_message", "reasoning", "todo_list"}:
            raise SetupError("Independent agent action invalidated the run: " + str(item.get("type")))
    return json.loads(output.read_text(encoding="utf-8"))


def evaluate(case, mounts, fixture, respond, report):
    start = Document(*case["start"])
    documents = {}
    refs = {}
    registries = {}
    selected = start
    parent = None
    choices = {}
    for _ in range(30):
        content, revision = read_document(selected, mounts, fixture)
        read = {"doc": list(selected), "revision": revision, "available": content is not None}
        if parent is not None:
            read["linked_from"] = list(parent)
        if content is not None:
            read["content_sha256"] = hashlib.sha256(content.encode("utf-8")).hexdigest()
        elif selected == start:
            raise SetupError("The starting document is unavailable")
        report["reads"].append(read)
        documents[selected] = content
        key = (selected.repo, selected.ref)
        if key in refs and refs[key] != revision:
            raise SetupError(f"Git ref moved during the run: {key}")
        refs[key] = revision
        if content and selected.path.endswith((".yml", ".yaml")):
            catalog = yaml.safe_load(content) or {}
            for level in ("domain", "platform"):
                if catalog.get("spec_name") == level + "-registry":
                    rows = catalog[level + "s"]
                    ids = [r[level + "_id"] for r in rows]
                    for row in rows:
                        identity = row[level + "_id"]
                        if (ids.count(identity) == 1 and row["status"] in ("active", "in_progress")
                                and row.get(level + "_repo_url") and row.get("entry_type") != "standards_provider"):
                            registries[level, identity] = row[level + "_repo_url"]
        for source, body in documents.items():
            for target in linked_documents(source, body or "", registries):
                if target not in documents:
                    choices.setdefault((source, target), len(choices) + 1)
        links = {i: {"from": source, "to": target} for (source, target), i in choices.items()
                 if target not in documents}
        packet = {"question": case["question"], "answer_fields": list(case["expected_answer"]),
                  "documents": [{"address": d, "content": body} for d, body in documents.items()],
                  "links": links}
        prompt = ("Use only these documents. Open recorded links by returning JSON {\"open\": number}. "
                  "When finished return {\"answer\": {all answer_fields}}. Use status resolved or blocked, "
                  "stable catalog IDs and null for unresolved IDs. For a blocked reason use the missing "
                  "or non-routable selector field name, or 'entrypoint' for a missing file. Return JSON only.\n"
                  + json.dumps(packet, ensure_ascii=False))
        response = respond(prompt)
        if "answer" in response:
            report["answer"] = response["answer"]
            return grade(case, response["answer"], report["reads"])
        index = response.get("open")
        if type(index) is not int or index not in packet["links"]:
            return ["Agent requested an unlisted or already opened target"]
        parent, selected = links[index]["from"], links[index]["to"]
    return ["Agent exhausted the navigation budget"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--repo", action="append", default=[], metavar="ID=LOCAL_CHECKOUT")
    parser.add_argument("--fixture", type=Path, help="Frozen document set for the bundled example")
    parser.add_argument("--interactive", action="store_true", help="Relay packets to an isolated reader")
    parser.add_argument("--model", help="Codex CLI model override")
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    if args.report.exists():
        parser.error("Choose a new report path for each trial")
    report = {"case": str(args.case), "reader": "interactive" if args.interactive else "codex",
              "model": args.model or "reader default", "reads": []}
    try:
        case = yaml.safe_load(args.case.read_text(encoding="utf-8-sig"))
        if not case["required_reads"] or case["required_reads"][0] != case["start"]:
            raise SetupError("The first required read must be the case starting point")
        if case["expected_answer"]["status"] not in ("resolved", "blocked"):
            raise SetupError("Expected status must be resolved or blocked")
        mounts = {}
        for arg in args.repo:
            name, path = arg.split("=", 1)
            mounts[name] = Path(path).resolve(strict=True)
        fixture = yaml.safe_load(args.fixture.read_text(encoding="utf-8")) if args.fixture else None
        with tempfile.TemporaryDirectory() as scratch:
            def respond(prompt):
                if args.interactive:
                    print(prompt, flush=True)
                    return json.loads(input())
                return codex_response(prompt, scratch, args.model)
            failures = evaluate(case, mounts, fixture, respond, report)
        report.update(result="fail" if failures else "pass", failures=failures)
    except (OSError, ValueError, KeyError, TypeError, EOFError, subprocess.SubprocessError, yaml.YAMLError) as exc:
        report.update(result="error", error=str(exc))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print(f"{report['result'].upper()} {args.report}")
    return {"pass": 0, "fail": 1, "error": 2}[report["result"]]


if __name__ == "__main__":
    sys.exit(main())
