#!/usr/bin/env python3
"""
Enterprise Convention Validator
Validates referential integrity and schema conformance for EA, SA, Domain, and
Platform convention artifacts.

Usage:
    python validate_convention.py [--root REPO_ROOT] [--schema-dir SCHEMA_DIR]
                                  [--repo-url REPO_URL]
                                  [--initiatives PATH] [--domain-registry PATH]
                                  [--solution-index PATH] [--workstreams PATH]
                                  [--platform-registry PATH]
                                  [--platform-workstreams PATH]
                                  [--da-root PATH] [--platform-root PATH]
                                  [--active-only] [--allow-empty]

Path arguments are relative to --root. They default to the reference layout
(ea/architecture/portfolio/initiatives.yml etc.). Repos using a different layout
must supply the correct paths explicitly.

Partial-adoption topology support:
  The spec allows partial EA, SA, Domain, and Platform topologies.
  Missing layer catalogs are treated as absent (skipped with a note) unless the
  user explicitly supplied that path — in which case the file is expected to exist.
  This means a DA-only repo will not fail on missing EA or SA catalogs.
  If no catalog artifacts are found at all, validation fails with ERR_NO_CONTEXT
  unless --allow-empty is supplied.

DA layout:
  The validator supports either a flat single-domain DA repo with
  domain-implementations.yml at --da-root, or a nested layout with one
  subdirectory per domain under --da-root. Custom layouts may still require
  explicit review.

Platform layout follows the same rule using platform-implementations.yml at
--platform-root or one subdirectory per platform.

Exit codes:
    0  clean
    1  validation errors found
    2  missing required files or import errors
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

# --- YAML loading ---

try:
    import yaml
    def load_yaml(path: Path) -> Any:
        with open(path, encoding="utf-8-sig") as f:
            return yaml.safe_load(f)
except ImportError:
    print("ERROR: pyyaml is required. Install with: pip install pyyaml", file=sys.stderr)
    sys.exit(2)

# --- Schema validation (optional, requires jsonschema) ---

try:
    from jsonschema import Draft202012Validator, FormatChecker
    HAS_JSONSCHEMA = True
except ImportError:
    HAS_JSONSCHEMA = False

# --- Default paths (reference implementation layout) ---

DEFAULTS = {
    "initiatives":     "ea/architecture/portfolio/initiatives.yml",
    "domain_registry": "ea/architecture/enterprise/domain-registry.yml",
    "platform_registry": "ea/architecture/enterprise/platform-registry.yml",
    "solution_index":  "sa/solution-index.yml",
    "workstreams":     "sa/architecture/solution/domain-workstreams.yml",
    "platform_workstreams": "sa/architecture/solution/platform-workstreams.yml",
    "da_root":         "da",
    "platform_root":   "platform",
}

SCHEMA_BY_BASENAME = {
    "initiatives.yml":             "initiatives.schema.json",
    "domain-workstreams.yml":      "domain-workstreams.schema.json",
    "domain-implementations.yml":  "domain-implementations.schema.json",
    "domain-registry.yml":         "domain-registry.schema.json",
    "solution-index.yml":          "solution-index.schema.json",
    "domain-roadmap.yml":          "domain-roadmap.schema.json",
    "domain-change-handoff.yml":  "domain-change-handoff.schema.json",
    "platform-registry.yml":      "platform-registry.schema.json",
    "platform-workstreams.yml":   "platform-workstreams.schema.json",
    "platform-implementations.yml": "platform-implementations.schema.json",
    "platform-change-handoff.yml": "platform-change-handoff.schema.json",
}

ROUTABLE_STATUSES = {"active", "in_progress"}
SUPPORTED_MAJORS = {
    "initiatives": {1},
    "domain-registry": {1, 2},
    "pattern-index": {1},
    "standards-resolution-receipt": {1},
    "domain-change-handoff": {1},
    "platform-registry": {1},
    "platform-workstreams": {1},
    "platform-implementations": {1},
    "platform-change-handoff": {1},
}

# --- Error collection ---

errors: list[str] = []
warnings: list[str] = []


def err(code: str, message: str, path: Any = None) -> None:
    location = f" [{path}]" if path else ""
    errors.append(f"  {code}{location}: {message}")


def warn(message: str, path: Any = None) -> None:
    location = f" [{path}]" if path else ""
    warnings.append(f"  WARN{location}: {message}")


def note(message: str) -> None:
    print(f"  (skipped: {message})")


def as_list(value: Any) -> list:
    """Return value if it is a list, else an empty list.

    Used to guard iteration sites so a mapping/scalar where a list is expected
    cannot raise AttributeError. Type errors on these fields are separately
    reported by ensure_unique_ids or by schema validation."""
    return value if isinstance(value, list) else []


def as_mapping(data: Any, path: Any) -> dict:
    """Coerce a loaded YAML document to a mapping.

    Records ERR_INVALID_YAML and returns {} when the top level is not a mapping
    (for example a list or scalar document), so downstream .get() access cannot
    raise AttributeError and the artifact fails as a controlled validation error.
    """
    if data is None:
        return {}
    if isinstance(data, dict):
        return data
    err("ERR_INVALID_YAML",
        f"expected a YAML mapping at the top level, got {type(data).__name__}",
        path=path)
    return {}


# --- Schema validation ---

_schema_skipped_warned = False


def validate_schema(data: Any, schema_path: Path, artifact_path: Path) -> None:
    global _schema_skipped_warned
    if not schema_path.exists():
        err("ERR_SCHEMA_MISSING", f"schema file '{schema_path}' not found", path=artifact_path)
        return
    if not HAS_JSONSCHEMA:
        if not _schema_skipped_warned:
            warn("jsonschema is not installed — structural schema validation was "
                 "skipped (degraded validation, Section 7). Install with: pip install jsonschema")
            _schema_skipped_warned = True
        return
    with open(schema_path, encoding="utf-8-sig") as f:
        schema = json.load(f)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for error in sorted(validator.iter_errors(data), key=str):
        err("ERR_INVALID_SCHEMA", f"schema violation: {error.message}", path=artifact_path)


# --- Helpers ---

def file_exists_local(root: Path, rel_path: str) -> bool:
    return (root / rel_path).exists()


def is_local_path(repo_url: Any, this_repo_url: str | None) -> bool:
    """
    True if repo_url refers to this repo.
    - No url AND this_repo_url is provided means monorepo (local by definition).
    - No url AND no this_repo_url means we cannot confirm locality — skip check.
    - If this_repo_url is not provided, remote entrypoint checks are skipped.
    """
    if not repo_url:
        return bool(this_repo_url)
    if not this_repo_url:
        return False
    return repo_url.rstrip("/") == this_repo_url.rstrip("/")


def canonical_repo_id(artifact_path: Path, repo_url: str | None) -> str:
    if repo_url:
        return repo_url.rstrip("/").lower()
    return f"self:{artifact_path.resolve().parent.as_posix().lower()}"


def normalize_repo_url(repo_url: Any) -> str | None:
    if isinstance(repo_url, str) and repo_url:
        return repo_url.rstrip("/")
    return None


def normalize_repo_path(repo_path: str) -> str:
    path = repo_path.replace("\\", "/").strip()
    while path.startswith("./"):
        path = path[2:]
    return path


def semver_parts(value: Any) -> tuple[int, int, int] | None:
    if not isinstance(value, str):
        return None
    parts = value.split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        return None
    return tuple(int(part) for part in parts)


def validate_supported_version(data: dict, path: Path) -> tuple[int, int, int] | None:
    spec_name = data.get("spec_name")
    version = semver_parts(data.get("spec_version"))
    if version and spec_name in SUPPORTED_MAJORS and version[0] not in SUPPORTED_MAJORS[spec_name]:
        err("ERR_VERSION_UNSUPPORTED",
            f"{spec_name} major version {version[0]} is not supported",
            path=path)
    return version


def safe_repo_target(root: Path, relative: Any) -> Path | None:
    if not isinstance(relative, str) or not relative:
        return None
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        return None
    return candidate


def git_blob_bytes(
    root: Path, commit_sha: str, artifact_path: str, *, error_path: Path
) -> bytes | None:
    """Read exact artifact bytes from an immutable Git commit.

    The handoff digest binds Git-tree bytes, not a potentially dirty working
    file. Callers validate the full commit and safe repo-relative path before
    reaching this helper.
    """
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "show", f"{commit_sha}:{artifact_path}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        err("ERR_CHANGE_HANDOFF_UNVERIFIED",
            f"could not read the handoff from Git: {exc}",
            path=error_path)
        return None
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", errors="replace").strip()
        err("ERR_CHANGE_HANDOFF_UNVERIFIED",
            f"could not read handoff '{artifact_path}' at commit '{commit_sha}': {detail}",
            path=error_path)
        return None
    return completed.stdout


def validate_change_handoff(
    *,
    root: Path,
    schema_dir: Path,
    workstreams_path: Path,
    workstream_index: int,
    workstream: dict[str, Any],
    schema_basename: str = "domain-change-handoff.schema.json",
    target_id_field: str = "domain_id",
) -> None:
    """Validate an accessible typed SA handoff and its catalog agreement."""
    ref = workstream.get("change_handoff_ref")
    if not isinstance(ref, dict):
        err("ERR_CHANGE_HANDOFF_INVALID",
            f"workstreams[{workstream_index}] change_handoff_ref must be a mapping",
            path=workstreams_path)
        return

    artifact_path = ref.get("artifact_path")
    commit_sha = ref.get("commit_sha")
    recorded_digest = ref.get("digest")
    safe_path = safe_repo_target(root, artifact_path)
    if safe_path is None:
        err("ERR_CHANGE_HANDOFF_INVALID",
            f"workstreams[{workstream_index}] change_handoff_ref artifact_path is unsafe",
            path=workstreams_path)
        return
    if not isinstance(commit_sha, str) or not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", commit_sha):
        err("ERR_CHANGE_HANDOFF_INVALID",
            f"workstreams[{workstream_index}] change_handoff_ref requires a full commit SHA",
            path=workstreams_path)
        return
    if not isinstance(recorded_digest, str) or not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", recorded_digest):
        err("ERR_CHANGE_HANDOFF_INVALID",
            f"workstreams[{workstream_index}] change_handoff_ref requires a sha256 digest",
            path=workstreams_path)
        return

    blob = git_blob_bytes(
        root, commit_sha, str(artifact_path), error_path=workstreams_path
    )
    if blob is None:
        return
    actual_digest = f"sha256:{hashlib.sha256(blob).hexdigest()}"
    if actual_digest.lower() != recorded_digest.lower():
        err("ERR_CHANGE_HANDOFF_DIGEST_MISMATCH",
            f"workstreams[{workstream_index}] handoff digest is {actual_digest}, expected {recorded_digest}",
            path=workstreams_path)
        return

    try:
        raw = yaml.safe_load(blob.decode("utf-8-sig"))
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        err("ERR_CHANGE_HANDOFF_INVALID",
            f"workstreams[{workstream_index}] handoff is not valid UTF-8 YAML: {exc}",
            path=workstreams_path)
        return
    handoff = as_mapping(raw, f"{commit_sha}:{artifact_path}")
    validate_schema(
        raw,
        schema_dir / schema_basename,
        Path(str(artifact_path)),
    )
    validate_supported_version(handoff, Path(str(artifact_path)))

    agreements = (
        ("workstream_id", workstream.get("workstream_id"), handoff.get("workstream_id")),
        ("initiative_id", workstream.get("initiative_id"), handoff.get("initiative_id")),
        (f"target.{target_id_field}", workstream.get(target_id_field), (handoff.get("target") or {}).get(target_id_field) if isinstance(handoff.get("target"), dict) else None),
    )
    for field, catalog_value, handoff_value in agreements:
        if catalog_value != handoff_value:
            err("ERR_CHANGE_HANDOFF_CONFLICT",
                f"workstreams[{workstream_index}] {field} '{catalog_value}' does not match handoff value '{handoff_value}'",
                path=workstreams_path)

    criteria = handoff.get("acceptance_criteria", [])
    ensure_unique_ids(criteria, "criterion_id", f"{commit_sha}:{artifact_path}")


def validate_standards_entrypoint(
    root: Path, entrypoint_ref: Any, pattern_index_ref: Any, artifact_path: Path, label: str
) -> None:
    entrypoint_path = safe_repo_target(root, entrypoint_ref)
    if entrypoint_path is None or not entrypoint_path.is_file():
        err("ERR_STANDARDS_ENTRYPOINT_INVALID",
            f"{label} standards entrypoint '{entrypoint_ref}' is missing or unsafe",
            path=artifact_path)
        return
    try:
        content = entrypoint_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        err("ERR_STANDARDS_ENTRYPOINT_INVALID",
            f"{label} standards entrypoint cannot be read: {exc}",
            path=artifact_path)
        return

    required_headings = (
        "Purpose", "Ownership", "Pattern Index", "Publication Policy", "Escalation"
    )
    lowered_lines = {
        line.lstrip("#").strip().lower()
        for line in content.splitlines()
        if line.lstrip().startswith("#")
    }
    missing = [heading for heading in required_headings if heading.lower() not in lowered_lines]
    if missing:
        err("ERR_STANDARDS_ENTRYPOINT_INVALID",
            f"{label} standards entrypoint is missing headings: {', '.join(missing)}",
            path=artifact_path)
    if isinstance(pattern_index_ref, str) and pattern_index_ref not in content:
        err("ERR_STANDARDS_ENTRYPOINT_INVALID",
            f"{label} standards entrypoint does not link its default pattern index '{pattern_index_ref}'",
            path=artifact_path)
    lowered = content.lower()
    if "receipt" not in lowered or not any(term in lowered for term in ("alternate", "override")):
        err("ERR_STANDARDS_ENTRYPOINT_INVALID",
            f"{label} standards entrypoint must explain approved alternate indexes and resolution receipts",
            path=artifact_path)


def validate_pattern_index(
    root: Path, pattern_index_ref: Any, schema_dir: Path, artifact_path: Path, label: str
) -> None:
    index_path = safe_repo_target(root, pattern_index_ref)
    if index_path is None:
        err("ERR_PATTERN_INDEX_INVALID",
            f"{label} pattern index path '{pattern_index_ref}' is unsafe",
            path=artifact_path)
        return
    if not index_path.is_file():
        err("ERR_PATTERN_INDEX_MISSING",
            f"{label} pattern index '{pattern_index_ref}' not found",
            path=artifact_path)
        return

    index_raw = load_yaml(index_path)
    validate_schema(index_raw, schema_dir / "pattern-index.schema.json", index_path)
    index_data = as_mapping(index_raw, index_path)
    validate_supported_version(index_data, index_path)
    patterns = index_data.get("patterns", [])
    ensure_unique_ids(patterns, "pattern_id", index_path)
    for pattern_index, pattern in enumerate(as_list(patterns)):
        if not isinstance(pattern, dict):
            continue
        document_ref = pattern.get("path")
        document_path = safe_repo_target(root, document_ref)
        if document_path is None or not document_path.is_file():
            err("ERR_PATTERN_INDEX_INVALID",
                f"patterns[{pattern_index}] document '{document_ref}' is missing or unsafe",
                path=index_path)


def glob_static_prefix(pattern: str) -> str:
    wildcard_positions = [
        pos
        for pos in (pattern.find("*"), pattern.find("?"), pattern.find("["))
        if pos >= 0
    ]
    if not wildcard_positions:
        return pattern
    return pattern[:min(wildcard_positions)]


def glob_paths_overlap(left: str, right: str) -> bool:
    left = normalize_repo_path(left)
    right = normalize_repo_path(right)
    if left == right or left == "*" or right == "*":
        return True

    left_prefix = glob_static_prefix(left)
    right_prefix = glob_static_prefix(right)
    if not left_prefix or not right_prefix:
        return True

    return left_prefix.startswith(right_prefix) or right_prefix.startswith(left_prefix)


def is_literal_repo_path(value: str) -> bool:
    """Return True only for an exact, normalized repo-relative path."""
    normalized = normalize_repo_path(value)
    if not normalized or normalized.startswith("/"):
        return False
    if any(part == ".." for part in normalized.split("/")):
        return False
    return not any(marker in normalized for marker in ("*", "?", "["))


def repo_binding_contains_literal(binding: str, literal_path: str) -> bool:
    """Prove an exact path is covered by an exact or terminal /** binding."""
    normalized_binding = normalize_repo_path(binding)
    normalized_literal = normalize_repo_path(literal_path)
    if not is_literal_repo_path(normalized_literal):
        return False
    if normalized_binding == normalized_literal:
        return True
    if normalized_binding.endswith("/**"):
        ancestor = normalized_binding[:-3].rstrip("/")
        return bool(ancestor) and normalized_literal.startswith(ancestor + "/")
    return False


def implementation_repo_ids(artifact_path: Path, implementation: dict[str, Any]) -> list[str]:
    repo = implementation.get("repo") or {}
    if not isinstance(repo, dict):
        return []
    repo_ids = [canonical_repo_id(artifact_path, repo.get("url"))]
    aliases = repo.get("aliases") or []
    if isinstance(aliases, list):
        repo_ids.extend(
            alias.rstrip("/").lower()
            for alias in aliases
            if isinstance(alias, str) and alias
        )
    return list(dict.fromkeys(repo_ids))


def validate_shared_path_successions(
    implementations: list[Any], artifact_path: Path
) -> set[tuple[int, int, str, str]]:
    """Validate exhausted-predecessor evidence and return allowed exact overlaps.

    Each returned tuple is (successor index, predecessor index, canonical repo
    identity, exact shared path). The ordinary non-overlap invariant remains in
    force for every binding not represented by one of these tuples.
    """
    index_by_id = {
        impl.get("implementation_id"): index
        for index, impl in enumerate(implementations)
        if isinstance(impl, dict)
        and isinstance(impl.get("implementation_id"), str)
        and impl.get("implementation_id")
    }
    allowed: set[tuple[int, int, str, str]] = set()
    edges: dict[str, set[str]] = defaultdict(set)

    for successor_index, successor in enumerate(implementations):
        if not isinstance(successor, dict):
            continue
        successor_id = successor.get("implementation_id")
        metadata = successor.get("metadata") or {}
        if not isinstance(metadata, dict):
            continue
        succession = metadata.get("shared_path_succession")
        if not isinstance(succession, dict) or "predecessors" not in succession:
            continue

        predecessors = succession.get("predecessors")
        if not isinstance(predecessors, list) or not predecessors:
            err(
                "ERR_SUCCESSION_INVALID",
                f"implementations[{successor_index}] shared_path_succession.predecessors must be a non-empty list",
                path=artifact_path,
            )
            continue

        successor_evidence_valid = True
        required_successor_evidence = (
            (metadata.get("development_authority") == "completed_and_exhausted",
             "metadata.development_authority must be 'completed_and_exhausted'"),
            (metadata.get("additional_development_authority") is False,
             "metadata.additional_development_authority must be false"),
            (succession.get("governing_predicate") == "no_concurrent_development_authority_overlap",
             "governing_predicate must be 'no_concurrent_development_authority_overlap'"),
            (succession.get("no_concurrent_development_authority_overlap") is True,
             "no_concurrent_development_authority_overlap must be true"),
            (succession.get("future_change_authority") is False,
             "future_change_authority must be false"),
        )
        for is_valid, message in required_successor_evidence:
            if not is_valid:
                successor_evidence_valid = False
                err(
                    "ERR_SUCCESSION_INVALID",
                    f"implementations[{successor_index}] {message}",
                    path=artifact_path,
                )

        seen_predecessors: set[str] = set()
        for predecessor_offset, predecessor_ref in enumerate(predecessors):
            if not isinstance(predecessor_ref, dict):
                err(
                    "ERR_SUCCESSION_INVALID",
                    f"implementations[{successor_index}] predecessors[{predecessor_offset}] must be a mapping",
                    path=artifact_path,
                )
                continue

            predecessor_id = predecessor_ref.get("implementation_id")
            if not isinstance(predecessor_id, str) or not predecessor_id:
                err(
                    "ERR_SUCCESSION_INVALID",
                    f"implementations[{successor_index}] predecessors[{predecessor_offset}] requires implementation_id",
                    path=artifact_path,
                )
                continue
            if predecessor_id in seen_predecessors:
                err(
                    "ERR_SUCCESSION_INVALID",
                    f"implementations[{successor_index}] repeats predecessor '{predecessor_id}'",
                    path=artifact_path,
                )
                continue
            seen_predecessors.add(predecessor_id)

            if predecessor_id == successor_id:
                err(
                    "ERR_SUCCESSION_INVALID",
                    f"implementation '{successor_id}' cannot succeed itself",
                    path=artifact_path,
                )
                continue
            predecessor_index = index_by_id.get(predecessor_id)
            if predecessor_index is None:
                err(
                    "ERR_SELECTOR_MISSING",
                    f"implementations[{successor_index}] succession references missing implementation_id '{predecessor_id}'",
                    path=artifact_path,
                )
                continue
            edges[str(successor_id)].add(predecessor_id)

            predecessor = implementations[predecessor_index]
            predecessor_metadata = predecessor.get("metadata") or {}
            relationship_valid = successor_evidence_valid
            required_predecessor_evidence = (
                (isinstance(predecessor_metadata, dict)
                 and predecessor_metadata.get("development_authority") == "completed_and_exhausted",
                 "referenced predecessor metadata.development_authority must be 'completed_and_exhausted'"),
                (isinstance(predecessor_metadata, dict)
                 and predecessor_metadata.get("additional_development_authority") is False,
                 "referenced predecessor metadata.additional_development_authority must be false"),
                (predecessor_ref.get("development_authority") == "completed_and_exhausted",
                 "predecessor evidence development_authority must be 'completed_and_exhausted'"),
                (predecessor_ref.get("additional_development_authority") is False,
                 "predecessor evidence additional_development_authority must be false"),
                (predecessor_ref.get("disposition") == "immutable_accepted_baseline",
                 "predecessor evidence disposition must be 'immutable_accepted_baseline'"),
            )
            for is_valid, message in required_predecessor_evidence:
                if not is_valid:
                    relationship_valid = False
                    err(
                        "ERR_SUCCESSION_INVALID",
                        f"implementations[{successor_index}] predecessor '{predecessor_id}' {message}",
                        path=artifact_path,
                    )

            shared_paths = predecessor_ref.get("shared_paths")
            if not isinstance(shared_paths, list) or not shared_paths:
                err(
                    "ERR_SUCCESSION_INVALID",
                    f"implementations[{successor_index}] predecessor '{predecessor_id}' shared_paths must be a non-empty list",
                    path=artifact_path,
                )
                continue

            successor_repo = successor.get("repo") or {}
            predecessor_repo = predecessor.get("repo") or {}
            successor_paths = {
                normalize_repo_path(path)
                for path in (successor_repo.get("paths") or ["*"])
                if isinstance(path, str)
            } if isinstance(successor_repo, dict) else set()
            predecessor_paths = [
                normalize_repo_path(path)
                for path in (predecessor_repo.get("paths") or ["*"])
                if isinstance(path, str)
            ] if isinstance(predecessor_repo, dict) else []
            shared_repo_ids = set(implementation_repo_ids(artifact_path, successor)).intersection(
                implementation_repo_ids(artifact_path, predecessor)
            )
            if not shared_repo_ids:
                relationship_valid = False
                err(
                    "ERR_SUCCESSION_INVALID",
                    f"implementations[{successor_index}] predecessor '{predecessor_id}' does not share a canonical repo identity",
                    path=artifact_path,
                )

            seen_shared_paths: set[str] = set()
            for shared_path in shared_paths:
                if not isinstance(shared_path, str) or not is_literal_repo_path(shared_path):
                    relationship_valid = False
                    err(
                        "ERR_SUCCESSION_INVALID",
                        f"implementations[{successor_index}] predecessor '{predecessor_id}' shared_paths must contain only exact repo-relative paths",
                        path=artifact_path,
                    )
                    continue
                normalized_shared_path = normalize_repo_path(shared_path)
                if normalized_shared_path in seen_shared_paths:
                    relationship_valid = False
                    err(
                        "ERR_SUCCESSION_INVALID",
                        f"implementations[{successor_index}] predecessor '{predecessor_id}' repeats shared path '{normalized_shared_path}'",
                        path=artifact_path,
                    )
                    continue
                seen_shared_paths.add(normalized_shared_path)
                if (normalized_shared_path not in successor_paths
                        or not any(
                            repo_binding_contains_literal(path, normalized_shared_path)
                            for path in predecessor_paths
                        )):
                    relationship_valid = False
                    err(
                        "ERR_SUCCESSION_INVALID",
                        f"implementations[{successor_index}] predecessor '{predecessor_id}' shared path '{normalized_shared_path}' must be exact in the successor and covered by an exact or terminal '/**' predecessor binding",
                        path=artifact_path,
                    )

            if relationship_valid:
                for shared_repo_id in shared_repo_ids:
                    for shared_path in seen_shared_paths:
                        allowed.add(
                            (successor_index, predecessor_index, shared_repo_id, shared_path)
                        )

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(implementation_id: str) -> None:
        if implementation_id in visiting:
            err(
                "ERR_SUCCESSION_INVALID",
                f"shared-path succession contains a cycle at implementation '{implementation_id}'",
                path=artifact_path,
            )
            return
        if implementation_id in visited:
            return
        visiting.add(implementation_id)
        for predecessor_id in edges.get(implementation_id, set()):
            visit(predecessor_id)
        visiting.remove(implementation_id)
        visited.add(implementation_id)

    for implementation_id in edges:
        visit(implementation_id)

    return allowed


def ensure_unique_ids(
    entries: list[dict[str, Any]], key: str, path: Any
) -> set[str]:
    seen: dict[str, int] = {}
    ids: set[str] = set()
    if not isinstance(entries, list):
        err("ERR_INVALID_YAML", f"expected a list for '{key}' entries", path=path)
        return ids
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            err("ERR_INVALID_YAML", f"entry {index} is not a mapping", path=path)
            continue
        value = entry.get(key)
        if not isinstance(value, str) or not value:
            continue
        if value in seen:
            err("ERR_SELECTOR_AMBIGUOUS",
                f"duplicate {key} '{value}' at entries {seen[value]} and {index}",
                path=path)
        else:
            seen[value] = index
            ids.add(value)
    return ids


def resolve_schema_dir(root: Path, explicit_schema_dir: str | None) -> Path:
    if explicit_schema_dir:
        return Path(explicit_schema_dir).resolve()

    script_dir = Path(__file__).resolve().parent
    candidates = [
        # 1. Target repo vendors its own schemas/ (adopter override).
        root / "schemas",
        # 2. This tool's own top-level schemas/ (skill checked out inside enterprise.md).
        script_dir.parent.parent.parent / "schemas",
        # 3. Legacy bundled layout for older checkouts.
        script_dir.parent / "references",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()

    # Nothing found: return the conventional location so the error names schemas/.
    return (root / "schemas").resolve()


# --- Main validation ---

def run(root: Path, schema_dir: Path, paths: dict, explicit_paths: set,
        this_repo_url: str | None, active_only: bool, allow_empty: bool) -> int:
    """
    explicit_paths: set of path keys the user passed explicitly on the CLI.
    If a catalog is absent AND its key is not in explicit_paths, it is treated
    as 'layer not present here' (skipped). If its key IS in explicit_paths,
    the file is expected to exist and its absence is an error.
    """
    routable_statuses = {"active"} if active_only else ROUTABLE_STATUSES
    catalog_count = 0

    print(f"Validating convention at: {root}")
    print(f"Repo URL: {this_repo_url or '(not provided — remote entrypoint checks skipped)'}")
    print()

    # -------------------------
    # 1. ENTERPRISE LAYER
    # -------------------------
    print("[ EA Layer ]")

    initiatives_path = root / paths["initiatives"]
    domain_registry_path = root / paths["domain_registry"]
    platform_registry_path = root / paths["platform_registry"]

    initiative_ids: set[str] = set()
    has_initiatives = False
    if not initiatives_path.exists():
        if "initiatives" in explicit_paths:
            err("ERR_ENTRYPOINT_MISSING", f"{paths['initiatives']} not found")
        else:
            note("initiatives.yml absent — EA layer not present in this repo")
    else:
        catalog_count += 1
        has_initiatives = True
        initiatives_raw = load_yaml(initiatives_path)
        validate_schema(initiatives_raw, schema_dir / "initiatives.schema.json", initiatives_path)
        initiatives_data = as_mapping(initiatives_raw, initiatives_path)
        initiatives_version = validate_supported_version(initiatives_data, initiatives_path)
        initiatives_list = initiatives_data.get("initiatives", [])
        initiative_ids = ensure_unique_ids(initiatives_list, "initiative_id", initiatives_path)
        for index, init in enumerate(as_list(initiatives_list)):
            if not isinstance(init, dict):
                continue  # non-mapping entry already reported by ensure_unique_ids
            sol_url = init.get("solution_repo_url", "")
            sol_ep = init.get("solution_entrypoint", "")
            if initiatives_version and initiatives_version < (1, 1, 0):
                if "standards_domain_id" in init or "pattern_index_ref" in init:
                    err("ERR_VERSION_UNSUPPORTED",
                        f"initiatives[{index}] standards fields require initiatives spec_version >= 1.1.0",
                        path=initiatives_path)
            if sol_ep and is_local_path(sol_url, this_repo_url):
                if not file_exists_local(root, sol_ep):
                    err("ERR_ENTRYPOINT_MISSING",
                        f"initiatives[{index}] solution_entrypoint '{sol_ep}' not found",
                        path=initiatives_path)
        print(f"  initiatives: {len(initiative_ids)} ({', '.join(sorted(initiative_ids)) or 'none'})")

    domain_ids: set[str] = set()
    domain_entry_types_by_id: dict[str, str] = {}
    domain_repo_urls_by_id: dict[str, str] = {}
    active_standards_provider_ids: set[str] = set()
    active_default_providers: list[str] = []
    registry_version: tuple[int, int, int] | None = None
    has_domain_registry = False
    if not domain_registry_path.exists():
        if "domain_registry" in explicit_paths:
            err("ERR_ENTRYPOINT_MISSING", f"{paths['domain_registry']} not found")
        else:
            note("domain-registry.yml absent — EA domain registry not present in this repo")
    else:
        catalog_count += 1
        has_domain_registry = True
        registry_raw = load_yaml(domain_registry_path)
        validate_schema(registry_raw, schema_dir / "domain-registry.schema.json", domain_registry_path)
        registry_data = as_mapping(registry_raw, domain_registry_path)
        registry_version = validate_supported_version(registry_data, domain_registry_path)
        domains_list = registry_data.get("domains", [])
        domain_ids = ensure_unique_ids(domains_list, "domain_id", domain_registry_path)
        for index, domain in enumerate(as_list(domains_list)):
            if not isinstance(domain, dict):
                continue  # non-mapping entry already reported by ensure_unique_ids
            domain_id = domain.get("domain_id", "")
            entry_type = domain.get("entry_type", "domain")
            d_url = domain.get("domain_repo_url", "")
            d_ep = domain.get("domain_entrypoint", "")
            standards_provider = domain.get("standards_provider")
            normalized_d_url = normalize_repo_url(d_url)
            if isinstance(domain_id, str) and domain_id:
                domain_entry_types_by_id[domain_id] = entry_type
            if registry_version and registry_version[0] == 1:
                if "entry_type" in domain or standards_provider is not None:
                    err("ERR_VERSION_UNSUPPORTED",
                        f"domains[{index}] standards-provider fields require domain-registry 2.x",
                        path=domain_registry_path)
            if entry_type in {"standards_provider", "both"}:
                if domain.get("status") != "active":
                    warn(f"standards provider '{domain_id}' is not active and is not routable",
                         path=domain_registry_path)
                else:
                    active_standards_provider_ids.add(domain_id)
                if isinstance(standards_provider, dict) and standards_provider.get("enterprise_default") is True and domain.get("status") == "active":
                    active_default_providers.append(domain_id)
            if isinstance(domain_id, str) and domain_id and normalized_d_url:
                domain_repo_urls_by_id[domain_id] = normalized_d_url
            if d_ep and is_local_path(d_url, this_repo_url):
                if not file_exists_local(root, d_ep):
                    err("ERR_ENTRYPOINT_MISSING",
                        f"domains[{index}] domain_entrypoint '{d_ep}' not found",
                        path=domain_registry_path)
            if isinstance(standards_provider, dict) and is_local_path(d_url, this_repo_url):
                s_ep = standards_provider.get("entrypoint")
                p_ref = standards_provider.get("pattern_index_ref")
                if not file_exists_local(root, "AGENTS.md"):
                    err("ERR_STANDARDS_INSTRUCTIONS_MISSING",
                        f"domains[{index}] local standards provider requires root AGENTS.md",
                        path=domain_registry_path)
                validate_standards_entrypoint(
                    root, s_ep, p_ref, domain_registry_path, f"domains[{index}]"
                )
                validate_pattern_index(
                    root, p_ref, schema_dir, domain_registry_path, f"domains[{index}]"
                )
        if len(active_default_providers) > 1:
            err("ERR_STANDARDS_DEFAULT_AMBIGUOUS",
                f"multiple active enterprise standards defaults: {', '.join(active_default_providers)}",
                path=domain_registry_path)
        print(f"  domains: {len(domain_ids)} ({', '.join(sorted(domain_ids)) or 'none'})")

    platform_ids: set[str] = set()
    platform_repo_urls_by_id: dict[str, str] = {}
    has_platform_registry = False
    if not platform_registry_path.exists():
        if "platform_registry" in explicit_paths:
            err("ERR_ENTRYPOINT_MISSING", f"{paths['platform_registry']} not found")
        else:
            note("platform-registry.yml absent — EA Platform registry not present in this repo")
    else:
        catalog_count += 1
        has_platform_registry = True
        platform_registry_raw = load_yaml(platform_registry_path)
        validate_schema(
            platform_registry_raw,
            schema_dir / "platform-registry.schema.json",
            platform_registry_path,
        )
        platform_registry_data = as_mapping(platform_registry_raw, platform_registry_path)
        validate_supported_version(platform_registry_data, platform_registry_path)
        platforms_list = platform_registry_data.get("platforms", [])
        platform_ids = ensure_unique_ids(platforms_list, "platform_id", platform_registry_path)
        for index, platform in enumerate(as_list(platforms_list)):
            if not isinstance(platform, dict):
                continue
            platform_id = platform.get("platform_id", "")
            platform_url = platform.get("platform_repo_url", "")
            platform_entrypoint = platform.get("platform_entrypoint", "")
            normalized_platform_url = normalize_repo_url(platform_url)
            if isinstance(platform_id, str) and platform_id and normalized_platform_url:
                platform_repo_urls_by_id[platform_id] = normalized_platform_url
            if platform_entrypoint and is_local_path(platform_url, this_repo_url):
                if not file_exists_local(root, platform_entrypoint):
                    err(
                        "ERR_ENTRYPOINT_MISSING",
                        f"platforms[{index}] platform_entrypoint '{platform_entrypoint}' not found",
                        path=platform_registry_path,
                    )
        print(f"  platforms: {len(platform_ids)} ({', '.join(sorted(platform_ids)) or 'none'})")

    if has_initiatives:
        for index, init in enumerate(as_list(initiatives_data.get("initiatives", []))):
            if not isinstance(init, dict):
                continue
            standards_id = init.get("standards_domain_id")
            if standards_id and registry_version and registry_version[0] < 2:
                err("ERR_VERSION_UNSUPPORTED",
                    f"initiatives[{index}] standards selection requires domain-registry 2.x",
                    path=initiatives_path)
            if standards_id:
                if not has_domain_registry or standards_id not in domain_ids:
                    err("ERR_STANDARDS_DOMAIN_NOT_FOUND",
                        f"initiatives[{index}] standards_domain_id '{standards_id}' not found",
                        path=initiatives_path)
                elif standards_id not in active_standards_provider_ids:
                    err("ERR_STANDARDS_DOMAIN_NOT_ELIGIBLE",
                        f"initiatives[{index}] standards_domain_id '{standards_id}' is not an active standards provider",
                        path=initiatives_path)
            if "pattern_index_ref" in init and not standards_id and not active_default_providers:
                err("ERR_PATTERN_INDEX_MISSING",
                    f"initiatives[{index}] pattern_index_ref has no selected provider or enterprise default",
                    path=initiatives_path)

    # -------------------------
    # 2. SOLUTION LAYER
    # -------------------------
    print("\n[ SA Layer ]")

    solution_index_path = root / paths["solution_index"]
    workstreams_path = root / paths["workstreams"]
    platform_workstreams_path = root / paths["platform_workstreams"]

    if not solution_index_path.exists():
        if "solution_index" in explicit_paths:
            err("ERR_ENTRYPOINT_MISSING", f"{paths['solution_index']} not found")
        else:
            note("solution-index.yml absent — SA layer not present in this repo")
    else:
        catalog_count += 1
        si_raw = load_yaml(solution_index_path)
        validate_schema(si_raw, schema_dir / "solution-index.schema.json", solution_index_path)
        si_data = as_mapping(si_raw, solution_index_path)
        si_domains = si_data.get("domains", [])
        if si_domains and not isinstance(si_domains, list):
            err("ERR_INVALID_YAML", "expected a list for 'domains'", path=solution_index_path)
        for di, domain in enumerate(as_list(si_domains)):
            if not isinstance(domain, dict):
                err("ERR_INVALID_YAML", f"'domains' entry {di} is not a mapping", path=solution_index_path)
                continue
            for vfield in ("oda_component", "tmf_apis"):
                if vfield in domain:
                    warn(f"domains[{di}] contains vertical-specific field '{vfield}' — move to metadata: for industry annotations",
                         path=solution_index_path)
        si_platforms = si_data.get("platforms", [])
        if si_platforms and not isinstance(si_platforms, list):
            err("ERR_INVALID_YAML", "expected a list for 'platforms'", path=solution_index_path)
        for pi, platform in enumerate(as_list(si_platforms)):
            if not isinstance(platform, dict):
                err("ERR_INVALID_YAML", f"'platforms' entry {pi} is not a mapping", path=solution_index_path)
                continue
            platform_id = platform.get("platform_id")
            if platform_id and has_platform_registry and platform_id not in platform_ids:
                err(
                    "ERR_PLATFORM_NOT_FOUND",
                    f"platforms[{pi}] platform_id '{platform_id}' not in platform-registry",
                    path=solution_index_path,
                )
        print(f"  solution-index: ok")

    workstream_ids: set[str] = set()
    if not workstreams_path.exists():
        if "workstreams" in explicit_paths:
            err("ERR_ENTRYPOINT_MISSING", f"{paths['workstreams']} not found")
        else:
            note("domain-workstreams.yml absent — SA workstream catalog not present in this repo")
    else:
        catalog_count += 1
        ws_raw = load_yaml(workstreams_path)
        validate_schema(ws_raw, schema_dir / "domain-workstreams.schema.json", workstreams_path)
        ws_data = as_mapping(ws_raw, workstreams_path)

        ws_file_init_id = ws_data.get("initiative_id", "")
        if ws_file_init_id and has_initiatives and ws_file_init_id not in initiative_ids:
            err("ERR_INITIATIVE_NOT_FOUND",
                f"workstreams file initiative_id '{ws_file_init_id}' not in initiatives",
                path=workstreams_path)

        workstreams_list = ws_data.get("workstreams", [])
        workstream_ids = ensure_unique_ids(workstreams_list, "workstream_id", workstreams_path)
        routable_ws = 0
        for index, ws in enumerate(as_list(workstreams_list)):
            if not isinstance(ws, dict):
                continue  # non-mapping entry already reported by ensure_unique_ids
            ws_init_id = ws.get("initiative_id", "")
            if has_initiatives and not ws_init_id:
                err("ERR_SELECTOR_MISSING",
                    f"workstreams[{index}] requires initiative_id when initiatives.yml is present",
                    path=workstreams_path)
            if ws_init_id and has_initiatives and ws_init_id not in initiative_ids:
                err("ERR_INITIATIVE_NOT_FOUND",
                    f"workstreams[{index}] initiative_id '{ws_init_id}' not in initiatives",
                    path=workstreams_path)

            ws_dom_id = ws.get("domain_id", "")
            if ws_dom_id and has_domain_registry and ws_dom_id not in domain_ids:
                err("ERR_DOMAIN_NOT_FOUND",
                    f"workstreams[{index}] domain_id '{ws_dom_id}' not in domain-registry",
                    path=workstreams_path)
            elif ws_dom_id and has_domain_registry and domain_entry_types_by_id.get(ws_dom_id) == "standards_provider":
                err("ERR_WORKSTREAM_TARGET_NOT_DOMAIN",
                    f"workstreams[{index}] targets standards-only registry entry '{ws_dom_id}'",
                    path=workstreams_path)

            status = ws.get("status")
            entrypoint = ws.get("workstream_entrypoint")
            domain_repo_url = ws.get("domain_repo_url")
            ws_url = domain_repo_url if isinstance(domain_repo_url, str) else ""
            normalized_ws_url = normalize_repo_url(domain_repo_url)
            registry_ws_url = domain_repo_urls_by_id.get(ws_dom_id)
            effective_ws_url = normalized_ws_url or registry_ws_url

            if "workstream_repo_url" in ws:
                warn(f"workstreams[{index}] uses legacy field 'workstream_repo_url' - rename to 'domain_repo_url'",
                     path=workstreams_path)

            if normalized_ws_url and registry_ws_url and normalized_ws_url != registry_ws_url:
                err("ERR_CONFLICT",
                    f"workstreams[{index}] domain_repo_url '{domain_repo_url}' does not match authoritative domain-registry.yml value '{registry_ws_url}' for domain_id '{ws_dom_id}'",
                    path=workstreams_path)

            if "workstream_entrypoint" not in ws:
                err("ERR_ENTRYPOINT_MISSING",
                    f"workstreams[{index}] must include workstream_entrypoint; use null before materialization",
                    path=workstreams_path)

            # Routable workstreams must have an entrypoint
            if status in routable_statuses and not isinstance(entrypoint, str):
                err("ERR_ENTRYPOINT_MISSING",
                    f"workstreams[{index}] routable status '{status}' requires a non-null workstream_entrypoint",
                    path=workstreams_path)

            # Without a domain registry, workstreams need their own repo URL
            if not has_domain_registry and not normalized_ws_url:
                err("ERR_TARGET_UNREACHABLE",
                    f"workstreams[{index}] requires domain_repo_url when no domain-registry.yml is provided",
                    path=workstreams_path)

            if entrypoint and is_local_path(effective_ws_url, this_repo_url):
                if not file_exists_local(root, entrypoint):
                    err("ERR_ENTRYPOINT_MISSING",
                        f"workstreams[{index}] workstream_entrypoint '{entrypoint}' not found",
                        path=workstreams_path)

            if "change_handoff_ref" in ws:
                if is_local_path(effective_ws_url, this_repo_url):
                    validate_change_handoff(
                        root=root,
                        schema_dir=schema_dir,
                        workstreams_path=workstreams_path,
                        workstream_index=index,
                        workstream=ws,
                    )
                else:
                    warn(
                        f"workstreams[{index}] change_handoff_ref is structurally valid but its remote Git artifact was not available for cross-artifact verification",
                        path=workstreams_path,
                    )

            for vfield in ("oda_component_name", "tmfc_component_id"):
                if vfield in ws:
                    warn(f"workstreams[{index}] contains vertical-specific field '{vfield}' — move to metadata: for industry annotations",
                         path=workstreams_path)

            if status == "inactive":
                warn(f"workstream '{ws.get('workstream_id', '')}' is inactive — not routable",
                     path=workstreams_path)
            elif status in routable_statuses:
                routable_ws += 1

        print(f"  workstreams: {len(workstream_ids)} total, {routable_ws} routable")

    platform_workstream_ids: set[str] = set()
    if not platform_workstreams_path.exists():
        if "platform_workstreams" in explicit_paths:
            err("ERR_ENTRYPOINT_MISSING", f"{paths['platform_workstreams']} not found")
        else:
            note("platform-workstreams.yml absent — SA Platform workstream catalog not present in this repo")
    else:
        catalog_count += 1
        platform_ws_raw = load_yaml(platform_workstreams_path)
        validate_schema(
            platform_ws_raw,
            schema_dir / "platform-workstreams.schema.json",
            platform_workstreams_path,
        )
        platform_ws_data = as_mapping(platform_ws_raw, platform_workstreams_path)
        validate_supported_version(platform_ws_data, platform_workstreams_path)

        platform_ws_file_init_id = platform_ws_data.get("initiative_id", "")
        if platform_ws_file_init_id and has_initiatives and platform_ws_file_init_id not in initiative_ids:
            err(
                "ERR_INITIATIVE_NOT_FOUND",
                f"platform workstreams file initiative_id '{platform_ws_file_init_id}' not in initiatives",
                path=platform_workstreams_path,
            )

        platform_workstreams_list = platform_ws_data.get("workstreams", [])
        platform_workstream_ids = ensure_unique_ids(
            platform_workstreams_list, "workstream_id", platform_workstreams_path
        )
        duplicate_cross_target_ids = workstream_ids & platform_workstream_ids
        for duplicate_id in sorted(duplicate_cross_target_ids):
            err(
                "ERR_SELECTOR_AMBIGUOUS",
                f"workstream_id '{duplicate_id}' appears in both Domain and Platform workstream catalogs",
                path=platform_workstreams_path,
            )

        routable_platform_ws = 0
        for index, workstream in enumerate(as_list(platform_workstreams_list)):
            if not isinstance(workstream, dict):
                continue
            initiative_id = workstream.get("initiative_id", "")
            if has_initiatives and not initiative_id:
                err(
                    "ERR_SELECTOR_MISSING",
                    f"workstreams[{index}] requires initiative_id when initiatives.yml is present",
                    path=platform_workstreams_path,
                )
            if initiative_id and has_initiatives and initiative_id not in initiative_ids:
                err(
                    "ERR_INITIATIVE_NOT_FOUND",
                    f"workstreams[{index}] initiative_id '{initiative_id}' not in initiatives",
                    path=platform_workstreams_path,
                )

            platform_id = workstream.get("platform_id", "")
            if platform_id and has_platform_registry and platform_id not in platform_ids:
                err(
                    "ERR_PLATFORM_NOT_FOUND",
                    f"workstreams[{index}] platform_id '{platform_id}' not in platform-registry",
                    path=platform_workstreams_path,
                )

            status = workstream.get("status")
            entrypoint = workstream.get("workstream_entrypoint")
            platform_repo_url = workstream.get("platform_repo_url")
            normalized_workstream_url = normalize_repo_url(platform_repo_url)
            registry_url = platform_repo_urls_by_id.get(platform_id)
            effective_url = normalized_workstream_url or registry_url

            if normalized_workstream_url and registry_url and normalized_workstream_url != registry_url:
                err(
                    "ERR_CONFLICT",
                    f"workstreams[{index}] platform_repo_url '{platform_repo_url}' does not match authoritative platform-registry.yml value '{registry_url}' for platform_id '{platform_id}'",
                    path=platform_workstreams_path,
                )
            if "workstream_entrypoint" not in workstream:
                err(
                    "ERR_ENTRYPOINT_MISSING",
                    f"workstreams[{index}] must include workstream_entrypoint; use null before materialization",
                    path=platform_workstreams_path,
                )
            if status in routable_statuses and not isinstance(entrypoint, str):
                err(
                    "ERR_ENTRYPOINT_MISSING",
                    f"workstreams[{index}] routable status '{status}' requires a non-null workstream_entrypoint",
                    path=platform_workstreams_path,
                )
            if not has_platform_registry and not normalized_workstream_url:
                err(
                    "ERR_TARGET_UNREACHABLE",
                    f"workstreams[{index}] requires platform_repo_url when no platform-registry.yml is provided",
                    path=platform_workstreams_path,
                )
            if entrypoint and is_local_path(effective_url, this_repo_url):
                if not file_exists_local(root, entrypoint):
                    err(
                        "ERR_ENTRYPOINT_MISSING",
                        f"workstreams[{index}] workstream_entrypoint '{entrypoint}' not found",
                        path=platform_workstreams_path,
                    )
            if "change_handoff_ref" in workstream:
                if is_local_path(effective_url, this_repo_url):
                    validate_change_handoff(
                        root=root,
                        schema_dir=schema_dir,
                        workstreams_path=platform_workstreams_path,
                        workstream_index=index,
                        workstream=workstream,
                        schema_basename="platform-change-handoff.schema.json",
                        target_id_field="platform_id",
                    )
                else:
                    warn(
                        f"workstreams[{index}] change_handoff_ref is structurally valid but its remote Git artifact was not available for cross-artifact verification",
                        path=platform_workstreams_path,
                    )
            if status == "inactive":
                warn(
                    f"Platform workstream '{workstream.get('workstream_id', '')}' is inactive — not routable",
                    path=platform_workstreams_path,
                )
            elif status in routable_statuses:
                routable_platform_ws += 1

        print(
            f"  platform workstreams: {len(platform_workstream_ids)} total, "
            f"{routable_platform_ws} routable"
        )

    # -------------------------
    # 3. DOMAIN LAYER
    # -------------------------
    print("\n[ DA Layer ]")

    da_root = root / paths["da_root"]
    if not da_root.exists():
        if "da_root" in explicit_paths:
            err("ERR_ENTRYPOINT_MISSING", f"{paths['da_root']}/ not found")
        else:
            note("da/ directory absent — DA layer not present in this repo")
    else:
        flat_impl_path = da_root / "domain-implementations.yml"
        flat_roadmap_path = da_root / "domain-roadmap.yml"
        domain_dirs = [d for d in da_root.iterdir() if d.is_dir()]

        if flat_impl_path.exists():
            domain_targets = [("flat-root", da_root, flat_impl_path, flat_roadmap_path)]
        else:
            domain_targets = [
                (domain_dir.name, domain_dir, domain_dir / "domain-implementations.yml", domain_dir / "domain-roadmap.yml")
                for domain_dir in sorted(domain_dirs)
            ]
            if not domain_targets:
                if "da_root" in explicit_paths:
                    warn(
                        f"'{paths['da_root']}' has no domain subdirectories and no flat domain-implementations.yml — "
                        "DA validation was skipped."
                    )
                else:
                    note("da/ exists but contains no domain subdirectories")

        for domain_id, domain_dir, impl_path, roadmap_path in domain_targets:

            impl_ids: set[str] = set()
            if not impl_path.exists():
                warn(f"domain '{domain_id}' has no domain-implementations.yml")
            else:
                catalog_count += 1
                impl_raw = load_yaml(impl_path)
                validate_schema(impl_raw, schema_dir / "domain-implementations.schema.json", impl_path)
                impl_data = as_mapping(impl_raw, impl_path)
                implementations_raw = impl_data.get("implementations", [])
                impl_ids = ensure_unique_ids(implementations_raw, "implementation_id", impl_path)
                implementations = as_list(implementations_raw)
                succession_allowances = validate_shared_path_successions(
                    implementations, impl_path
                )

                # --- replaced_by validation ---
                for index, impl in enumerate(implementations):
                    if not isinstance(impl, dict):
                        continue  # non-mapping entry already reported by ensure_unique_ids
                    replaced_by = impl.get("replaced_by", [])
                    if isinstance(replaced_by, list):
                        for target in replaced_by:
                            if isinstance(target, str) and target not in impl_ids:
                                err("ERR_SELECTOR_MISSING",
                                    f"implementations[{index}].replaced_by references missing implementation_id '{target}'",
                                    path=impl_path)

                # --- path binding uniqueness (ERR_OVERLAPPING_PATHS) ---
                bindings: dict[str, list[tuple[str, int]]] = defaultdict(list)
                routable_impl = 0
                for index, impl in enumerate(implementations):
                    if not isinstance(impl, dict):
                        continue  # non-mapping entry already reported by ensure_unique_ids
                    if impl.get("status") in routable_statuses:
                        routable_impl += 1

                    repo = impl.get("repo") or {}
                    if not isinstance(repo, dict):
                        continue
                    repo_paths = repo.get("paths") or ["*"]
                    if not isinstance(repo_paths, list):
                        continue
                    repo_ids = implementation_repo_ids(impl_path, impl)

                    for repo_id in repo_ids:
                        for repo_path in repo_paths:
                            if not isinstance(repo_path, str):
                                continue
                            for prior_path, prior_index in bindings[repo_id]:
                                if glob_paths_overlap(repo_path, prior_path):
                                    normalized_repo_path = normalize_repo_path(repo_path)
                                    normalized_prior_path = normalize_repo_path(prior_path)
                                    succession_allowed = (
                                        (
                                            (index, prior_index, repo_id, normalized_repo_path)
                                            in succession_allowances
                                            and is_literal_repo_path(normalized_repo_path)
                                            and repo_binding_contains_literal(
                                                normalized_prior_path, normalized_repo_path
                                            )
                                        )
                                        or (
                                            (prior_index, index, repo_id, normalized_prior_path)
                                            in succession_allowances
                                            and is_literal_repo_path(normalized_prior_path)
                                            and repo_binding_contains_literal(
                                                normalized_repo_path, normalized_prior_path
                                            )
                                        )
                                    )
                                    if succession_allowed:
                                        continue
                                    err("ERR_OVERLAPPING_PATHS",
                                        f"implementations[{index}] repo binding ({repo_id}, {repo_path}) overlaps implementations[{prior_index}] path '{prior_path}'",
                                        path=impl_path)
                            bindings[repo_id].append((repo_path, index))

                        path_values = [path_value for path_value, _ in bindings[repo_id]]
                        if "*" in path_values and len(path_values) > 1:
                            err("ERR_OVERLAPPING_PATHS",
                                f"repo binding set for {repo_id} mixes '*' with scoped paths, violating the uniqueness invariant",
                                path=impl_path)

                    for vfield in ("oda_component_name", "tmfc_component_id"):
                        if vfield in impl:
                            warn(f"implementations[{index}] contains vertical-specific field '{vfield}' — move to metadata: for industry annotations",
                                 path=impl_path)

                    # Entrypoint check for routable implementations
                    if impl.get("status") in routable_statuses:
                        repo_url = repo.get("url", "")
                        repo_ep = repo.get("entrypoint", "")
                        if repo_ep and is_local_path(repo_url, this_repo_url):
                            if not file_exists_local(root, repo_ep):
                                err("ERR_ENTRYPOINT_MISSING",
                                    f"implementations[{index}] repo.entrypoint '{repo_ep}' not found",
                                    path=impl_path)

                # --- domain-roadmap.yml (proposed extension) ---
                roadmap_count = 0
                if roadmap_path.exists():
                    catalog_count += 1
                    roadmap_raw = load_yaml(roadmap_path)
                    validate_schema(roadmap_raw, schema_dir / "domain-roadmap.schema.json", roadmap_path)
                    roadmap_data = as_mapping(roadmap_raw, roadmap_path)
                    roadmap_items = roadmap_data.get("items", [])
                    if roadmap_items and not isinstance(roadmap_items, list):
                        err("ERR_INVALID_YAML", "expected a list for 'items'", path=roadmap_path)
                    for ri, item in enumerate(as_list(roadmap_items)):
                        if not isinstance(item, dict):
                            err("ERR_INVALID_YAML", f"'items' entry {ri} is not a mapping", path=roadmap_path)
                            continue
                        roadmap_count += 1
                        riid = item.get("roadmap_item_id", "")
                        for wsid in as_list(item.get("workstream_ids", [])):
                            if wsid not in workstream_ids:
                                err("ERR_WORKSTREAM_NOT_FOUND",
                                    f"roadmap item '{riid}' references unknown workstream_id '{wsid}'",
                                    path=roadmap_path)
                        for iid in as_list(item.get("implementation_ids", [])):
                            if iid not in impl_ids:
                                err("ERR_IMPLEMENTATION_NOT_FOUND",
                                    f"roadmap item '{riid}' references unknown implementation_id '{iid}'",
                                    path=roadmap_path)

                print(f"  {domain_id}: {len(impl_ids)} impl(s), {routable_impl} routable"
                      + (f", {roadmap_count} roadmap item(s) [proposed ext]" if roadmap_count else ""))

    # -------------------------
    # 4. PLATFORM LAYER
    # -------------------------
    print("\n[ Platform Layer ]")

    platform_root = root / paths["platform_root"]
    if not platform_root.exists():
        if "platform_root" in explicit_paths:
            err("ERR_ENTRYPOINT_MISSING", f"{paths['platform_root']}/ not found")
        else:
            note("platform/ directory absent — Platform layer not present in this repo")
    else:
        flat_platform_impl_path = platform_root / "platform-implementations.yml"
        platform_dirs = [directory for directory in platform_root.iterdir() if directory.is_dir()]
        if flat_platform_impl_path.exists():
            platform_targets = [("flat-root", platform_root, flat_platform_impl_path)]
        else:
            platform_targets = [
                (
                    directory.name,
                    directory,
                    directory / "platform-implementations.yml",
                )
                for directory in sorted(platform_dirs)
            ]
            if not platform_targets:
                if "platform_root" in explicit_paths:
                    warn(
                        f"'{paths['platform_root']}' has no Platform subdirectories and no flat platform-implementations.yml — Platform validation was skipped."
                    )
                else:
                    note("platform/ exists but contains no Platform subdirectories")

        for platform_id, platform_dir, implementation_path in platform_targets:
            if not implementation_path.exists():
                warn(f"Platform '{platform_id}' has no platform-implementations.yml")
                continue

            catalog_count += 1
            implementation_raw = load_yaml(implementation_path)
            validate_schema(
                implementation_raw,
                schema_dir / "platform-implementations.schema.json",
                implementation_path,
            )
            implementation_data = as_mapping(implementation_raw, implementation_path)
            validate_supported_version(implementation_data, implementation_path)
            implementations_raw = implementation_data.get("implementations", [])
            implementation_ids = ensure_unique_ids(
                implementations_raw, "implementation_id", implementation_path
            )
            implementations = as_list(implementations_raw)

            for index, implementation in enumerate(implementations):
                if not isinstance(implementation, dict):
                    continue
                for successor in as_list(implementation.get("replaced_by", [])):
                    if successor not in implementation_ids:
                        err(
                            "ERR_SELECTOR_MISSING",
                            f"implementations[{index}].replaced_by references missing implementation_id '{successor}'",
                            path=implementation_path,
                        )

            bindings: dict[str, list[tuple[str, int]]] = defaultdict(list)
            routable_implementations = 0
            for index, implementation in enumerate(implementations):
                if not isinstance(implementation, dict):
                    continue
                if implementation.get("status") in routable_statuses:
                    routable_implementations += 1
                repo = implementation.get("repo") or {}
                if not isinstance(repo, dict):
                    continue
                repo_paths = repo.get("paths") or ["*"]
                if not isinstance(repo_paths, list):
                    continue
                repo_ids = [canonical_repo_id(implementation_path, repo.get("url"))]
                aliases = repo.get("aliases") or []
                if isinstance(aliases, list):
                    repo_ids.extend(
                        alias.rstrip("/").lower()
                        for alias in aliases
                        if isinstance(alias, str) and alias
                    )
                for repo_id in dict.fromkeys(repo_ids):
                    for repo_path in repo_paths:
                        if not isinstance(repo_path, str):
                            continue
                        for prior_path, prior_index in bindings[repo_id]:
                            if glob_paths_overlap(repo_path, prior_path):
                                err(
                                    "ERR_OVERLAPPING_PATHS",
                                    f"implementations[{index}] repo binding ({repo_id}, {repo_path}) overlaps implementations[{prior_index}] path '{prior_path}'",
                                    path=implementation_path,
                                )
                        bindings[repo_id].append((repo_path, index))
                    path_values = [path_value for path_value, _ in bindings[repo_id]]
                    if "*" in path_values and len(path_values) > 1:
                        err(
                            "ERR_OVERLAPPING_PATHS",
                            f"repo binding set for {repo_id} mixes '*' with scoped paths, violating the uniqueness invariant",
                            path=implementation_path,
                        )

                if implementation.get("status") in routable_statuses:
                    repo_url = repo.get("url", "")
                    repo_entrypoint = repo.get("entrypoint", "")
                    if repo_entrypoint and is_local_path(repo_url, this_repo_url):
                        if not file_exists_local(root, repo_entrypoint):
                            err(
                                "ERR_ENTRYPOINT_MISSING",
                                f"implementations[{index}] repo.entrypoint '{repo_entrypoint}' not found",
                                path=implementation_path,
                            )

            print(
                f"  {platform_id}: {len(implementation_ids)} impl(s), "
                f"{routable_implementations} routable"
            )

    # -------------------------
    # 5. RESULTS
    # -------------------------
    print()
    if catalog_count == 0 and not allow_empty:
        err("ERR_NO_CONTEXT",
            "no convention catalog artifacts were found; pass explicit paths or --allow-empty for Layer A-only validation")

    if warnings:
        print(f"Warnings ({len(warnings)}):")
        for w in warnings:
            print(w)
        print()

    if errors:
        print(f"Errors ({len(errors)}):")
        for e in errors:
            print(e)
        print(f"\nResult: FAIL — {len(errors)} error(s)")
        return 1
    else:
        print("Result: CLEAN — no errors")
        return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Enterprise Convention Validator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Partial-adoption topology:
  Missing layer catalogs are treated as 'layer not present' (skipped) unless
  you pass the path explicitly on the CLI, in which case the file is expected.
  If no catalog artifacts are found at all, validation fails unless
  --allow-empty is supplied.

DA layout:
  The validator supports either a flat single-domain DA repo with
  domain-implementations.yml directly at --da-root, or a nested layout with one
  subdirectory per domain under --da-root. Custom layouts may need manual review.

Platform layout follows the same flat-or-nested rule at --platform-root.

Default paths (reference layout):
  --initiatives     ea/architecture/portfolio/initiatives.yml
  --domain-registry ea/architecture/enterprise/domain-registry.yml
  --platform-registry ea/architecture/enterprise/platform-registry.yml
  --solution-index  sa/solution-index.yml
  --workstreams     sa/architecture/solution/domain-workstreams.yml
  --platform-workstreams sa/architecture/solution/platform-workstreams.yml
  --da-root         da
  --platform-root   platform
        """
    )
    parser.add_argument("--root", default=".",
                        help="Repo root directory (default: current directory)")
    parser.add_argument("--schema-dir",
                        help="Directory containing schema files (default: auto-detect)")
    parser.add_argument("--repo-url",
                        help="Canonical URL of this repo (used to distinguish local vs remote entrypoints). "
                             "If omitted, remote entrypoint checks are skipped.")
    parser.add_argument("--initiatives", default=None,
                        help=f"Path to initiatives.yml (default: {DEFAULTS['initiatives']})")
    parser.add_argument("--domain-registry", default=None, dest="domain_registry",
                        help=f"Path to domain-registry.yml (default: {DEFAULTS['domain_registry']})")
    parser.add_argument("--platform-registry", default=None, dest="platform_registry",
                        help=f"Path to platform-registry.yml (default: {DEFAULTS['platform_registry']})")
    parser.add_argument("--solution-index", default=None, dest="solution_index",
                        help=f"Path to solution-index.yml (default: {DEFAULTS['solution_index']})")
    parser.add_argument("--workstreams", default=None,
                        help=f"Path to domain-workstreams.yml (default: {DEFAULTS['workstreams']})")
    parser.add_argument("--platform-workstreams", default=None, dest="platform_workstreams",
                        help=f"Path to platform-workstreams.yml (default: {DEFAULTS['platform_workstreams']})")
    parser.add_argument("--da-root", default=None, dest="da_root",
                        help=f"Path to DA domain root directory (default: {DEFAULTS['da_root']})")
    parser.add_argument("--platform-root", default=None, dest="platform_root",
                        help=f"Path to Platform root directory (default: {DEFAULTS['platform_root']})")
    parser.add_argument("--active-only", action="store_true",
                        help="Treat only status=active as routable (default: active + in_progress)")
    parser.add_argument("--allow-empty", action="store_true",
                        help="Return clean when no catalog artifacts are found, for Layer A-only validation")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    schema_dir = resolve_schema_dir(root, args.schema_dir)

    if not root.exists():
        print(f"ERROR: root directory '{root}' does not exist", file=sys.stderr)
        sys.exit(2)

    # Track which paths were explicitly provided vs defaulted.
    # Only explicitly-provided paths trigger errors on absence.
    explicit_paths: set[str] = set()
    paths: dict[str, str] = {}
    for key, default in DEFAULTS.items():
        cli_val = getattr(args, key, None)
        if cli_val is not None:
            paths[key] = cli_val
            explicit_paths.add(key)
        else:
            paths[key] = default

    sys.exit(run(root, schema_dir, paths, explicit_paths, args.repo_url, args.active_only, args.allow_empty))


if __name__ == "__main__":
    main()
