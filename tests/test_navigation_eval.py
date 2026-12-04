"""Regression coverage for the navigation reader, trace grading and pinned Git evidence."""
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest
import yaml


EVALS = Path(__file__).resolve().parents[1] / "skills" / "ea-convention" / "evals"
spec = importlib.util.spec_from_file_location("navigation_eval", EVALS / "run_navigation.py")
nav = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nav)


def load(name):
    return yaml.safe_load((EVALS / "example" / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", ["resolved", "blocked"])
def test_document_browser_and_score(name):
    case = load(name + ".yml")
    targets = iter(case["required_reads"][1:])

    def reader(prompt):
        packet = json.loads(prompt.split("\n", 1)[1])
        assert "expected_answer" not in packet
        target = next(targets, None)
        if target is None:
            return {"answer": case["expected_answer"]}
        number = next(k for k, link in packet["links"].items() if link["to"] == target)
        return {"open": int(number)}

    report = {"reads": []}
    assert nav.evaluate(case, {}, load("documents.yml"), reader, report) == []
    assert [r["doc"] for r in report["reads"]] == case["required_reads"]
    assert report["reads"][-1]["linked_from"] == case["required_reads"][-2]


def test_answer_without_following_links_fails():
    case = load("resolved.yml")
    failures = nav.evaluate(case, {}, load("documents.yml"),
                            lambda _: {"answer": case["expected_answer"]}, {"reads": []})
    assert failures


def test_missing_entrypoint_requires_observed_failure():
    case = load("resolved.yml")
    missing = case["required_reads"].pop()
    case["required_missing"] = missing
    case["expected_answer"] = {"status": "blocked", "reason": "entrypoint"}
    reads = [{"available": True, "doc": d} for d in case["required_reads"]]
    for parent, child in zip(reads, reads[1:]):
        child["linked_from"] = parent["doc"]
    assert nav.grade(case, case["expected_answer"], reads)
    observation = {"available": False, "doc": missing, "linked_from": reads[-1]["doc"]}
    assert nav.grade(case, case["expected_answer"], reads + [observation]) == []
    observation["linked_from"] = reads[0]["doc"]
    assert nav.grade(case, case["expected_answer"], reads + [observation])


def test_read_bound_commit_and_worktree(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args], text=True).strip()

    git("init", "-q")
    entry = tmp_path / "DOMAIN.md"
    entry.write_text("committed", encoding="utf-8")
    git("add", "DOMAIN.md")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.org",
        "commit", "-qm", "fixture")
    revision = git("rev-parse", "HEAD")
    entry.write_text("changed", encoding="utf-8")
    mounts = {"owner": tmp_path}
    assert nav.read_document(nav.Document("owner", revision, "DOMAIN.md"), mounts, None) == ("committed", revision)
    assert nav.read_document(nav.Document("owner", "WORKTREE", "DOMAIN.md"), mounts, None)[0] == "changed"
    assert nav.read_document(nav.Document("owner", revision, "absent.md"), mounts, None)[0] is None
    with pytest.raises(nav.SetupError):
        nav.read_document(nav.Document("owner", "unknown-ref", "DOMAIN.md"), mounts, None)
