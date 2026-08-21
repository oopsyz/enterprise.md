"""Regression tests for skills/ea-convention/scripts/validate_convention.py.

Each test class maps to a defect class found during review:
crashes on malformed YAML, empty-vs-absent catalog conflation, silent
degradation without jsonschema, schema-dir resolution, and header contract
enforcement.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path


def errs(validator) -> str:
    return "\n".join(validator.errors)


def warns(validator) -> str:
    return "\n".join(validator.warnings)


def commit_handoff(
    repo,
    handoff: dict,
    *,
    artifact_path: str = "inputs/workstreams/ws-init-a-order/domain-change-handoff.yml",
) -> tuple[str, str, str]:
    workstream_dir = str(Path(artifact_path).parent)
    repo.write(f"{workstream_dir}/WORKSTREAM.md", "# Workstream\n")
    repo.write(artifact_path, json.dumps(handoff, indent=2) + "\n")
    commands = (
        ["git", "init", "-q"],
        ["git", "config", "core.autocrlf", "false"],
        ["git", "config", "user.email", "tests@example.com"],
        ["git", "config", "user.name", "Convention Tests"],
        ["git", "add", "--", "inputs"],
        ["git", "commit", "-q", "-m", "Add workstream handoff"],
    )
    for command in commands:
        subprocess.run(command, cwd=repo.root, check=True, capture_output=True)
    commit_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo.root, check=True,
        capture_output=True, text=True,
    ).stdout.strip()
    blob = subprocess.run(
        ["git", "show", f"{commit_sha}:{artifact_path}"], cwd=repo.root,
        check=True, capture_output=True,
    ).stdout
    return artifact_path, commit_sha, "sha256:" + hashlib.sha256(blob).hexdigest()


def handoff_document(*, domain_id: str = "order", duplicate_criterion: bool = False) -> dict:
    criteria = [{
        "criterion_id": "ac-order-001",
        "statement": "The Order domain represents the requested capability.",
    }]
    if duplicate_criterion:
        criteria.append({
            "criterion_id": "ac-order-001",
            "statement": "A conflicting duplicate identifier is not portable.",
        })
    return {
        "spec_name": "domain-change-handoff",
        "spec_version": "1.0.0",
        "workstream_id": "ws-init-a-order",
        "initiative_id": "init-a",
        "solution_design_ref": {
            "ref_version": "v2",
            "artifact_id": "art-solution-design",
            "version": "1.0.0",
            "repository_url": "https://github.com/acme/solution-a",
            "repository_entrypoint": "SOLUTION.md",
            "artifact_path": "architecture/solution/design.yml",
            "commit_sha": "a" * 40,
            "digest": "sha256:" + "b" * 64,
        },
        "target": {
            "kind": "domain",
            "domain_id": domain_id,
            "baseline_state": "not_materialized",
            "baseline_absence_reason": "No accepted domain baseline exists yet.",
        },
        "requested_delta": {
            "requirements": {"add": ["req-family-plan-eligibility"]},
        },
        "acceptance_criteria": criteria,
    }


def workstream_catalog(artifact_path: str, commit_sha: str, digest: str, *, legacy=False) -> str:
    legacy_line = "    handoff_ref: opaque-legacy-key\n" if legacy else ""
    change_ref = "" if legacy else (
        "    change_handoff_ref:\n"
        "      ref_version: v1\n"
        f"      artifact_path: {artifact_path}\n"
        f"      commit_sha: {commit_sha}\n"
        f"      digest: {digest}\n"
    )
    return (
        'spec_name: domain-workstreams\nspec_version: "1.0.0"\n'
        "workstreams:\n"
        "  - workstream_id: ws-init-a-order\n"
        "    initiative_id: init-a\n"
        "    domain_id: order\n"
        "    workstream_entrypoint: inputs/workstreams/ws-init-a-order/WORKSTREAM.md\n"
        "    workstream_git_ref: feature/ws-init-a-order\n"
        "    domain_repo_url: https://github.com/acme/domain-order\n"
        f"{legacy_line}{change_ref}"
        "    status: active\n"
    )


def platform_handoff_document(*, platform_id: str = "integration-messaging") -> dict:
    value = handoff_document()
    value["spec_name"] = "platform-change-handoff"
    value["workstream_id"] = "ws-init-a-integration-messaging"
    value["target"] = {
        "kind": "platform",
        "platform_id": platform_id,
        "baseline_state": "not_materialized",
        "baseline_absence_reason": "No accepted Platform baseline exists yet.",
    }
    value["requested_delta"] = {
        "architecture_elements": {
            "use": ["ifc-order-submitted-v1"],
            "add": ["conn-order-jms-production"],
        }
    }
    return value


def platform_workstream_catalog(artifact_path: str, commit_sha: str, digest: str) -> str:
    return (
        'spec_name: platform-workstreams\nspec_version: "1.0.0"\n'
        "workstreams:\n"
        "  - workstream_id: ws-init-a-integration-messaging\n"
        "    initiative_id: init-a\n"
        "    platform_id: integration-messaging\n"
        "    workstream_entrypoint: inputs/workstreams/ws-init-a-integration-messaging/WORKSTREAM.md\n"
        "    workstream_git_ref: feature/ws-init-a-integration-messaging\n"
        "    platform_repo_url: https://github.com/acme/platform-integration\n"
        "    change_handoff_ref:\n"
        "      ref_version: v1\n"
        f"      artifact_path: {artifact_path}\n"
        f"      commit_sha: {commit_sha}\n"
        f"      digest: {digest}\n"
        "    status: active\n"
    )


def exhausted_implementation(
    implementation_id: str,
    repo_path: str,
    *,
    predecessor_id: str | None = None,
    shared_path: str | None = None,
) -> dict:
    metadata: dict = {
        "development_authority": "completed_and_exhausted",
        "additional_development_authority": False,
    }
    if predecessor_id is not None:
        metadata["shared_path_succession"] = {
            "governing_predicate": "no_concurrent_development_authority_overlap",
            "predecessors": [{
                "implementation_id": predecessor_id,
                "development_authority": "completed_and_exhausted",
                "additional_development_authority": False,
                "disposition": "immutable_accepted_baseline",
                "shared_paths": [shared_path or repo_path],
            }],
            "no_concurrent_development_authority_overlap": True,
            "future_change_authority": False,
        }
    return {
        "implementation_id": implementation_id,
        "status": "active",
        "repo": {
            "url": "https://github.com/acme/shared-implementation",
            "paths": [repo_path],
        },
        "metadata": metadata,
    }


def implementation_catalog(*entries: dict) -> str:
    return json.dumps({
        "spec_name": "domain-implementations",
        "spec_version": "1.0.0",
        "implementations": list(entries),
    }, indent=2) + "\n"


class TestHappyPath:
    def test_full_core_topology_is_clean(self, repo, validator,
                                         valid_initiatives, valid_workstreams,
                                         valid_implementations):
        repo.write(repo.paths["initiatives"], valid_initiatives)
        repo.write(repo.paths["workstreams"], valid_workstreams)
        repo.write("da/order/domain-implementations.yml", valid_implementations)
        assert repo.run() == 0, errs(validator)
        assert validator.errors == []

    def test_flat_da_layout_is_supported(self, repo, validator,
                                         valid_implementations):
        repo.write("da/domain-implementations.yml", valid_implementations)
        assert repo.run() == 0, errs(validator)

    def test_no_catalogs_without_allow_empty_fails(self, repo, validator):
        assert repo.run(allow_empty=False) == 1
        assert "ERR_NO_CONTEXT" in errs(validator)


class TestExhaustedPredecessorSuccession:
    def test_exact_exhausted_predecessor_succession_is_clean(self, repo, validator):
        shared_path = "src/shared/contract.py"
        predecessor = exhausted_implementation("impl-predecessor", shared_path)
        successor = exhausted_implementation(
            "impl-successor",
            shared_path,
            predecessor_id="impl-predecessor",
        )
        repo.write("da/domain-implementations.yml", implementation_catalog(
            predecessor, successor
        ))
        assert repo.run() == 0, errs(validator)

    def test_exact_successor_under_terminal_predecessor_subtree_is_clean(
        self, repo, validator
    ):
        shared_path = "src/shared/contract.py"
        predecessor = exhausted_implementation("impl-predecessor", "src/shared/**")
        successor = exhausted_implementation(
            "impl-successor",
            shared_path,
            predecessor_id="impl-predecessor",
            shared_path=shared_path,
        )
        repo.write("da/domain-implementations.yml", implementation_catalog(
            predecessor, successor
        ))
        assert repo.run() == 0, errs(validator)

    def test_ordinary_overlap_still_fails(self, repo, validator):
        shared_path = "src/shared/contract.py"
        repo.write("da/domain-implementations.yml", implementation_catalog(
            exhausted_implementation("impl-a", shared_path),
            exhausted_implementation("impl-b", shared_path),
        ))
        assert repo.run() == 1
        assert "ERR_OVERLAPPING_PATHS" in errs(validator)

    def test_missing_future_authority_evidence_fails_closed(
        self, repo, validator, monkeypatch
    ):
        monkeypatch.setattr(validator, "HAS_JSONSCHEMA", False)
        shared_path = "src/shared/contract.py"
        predecessor = exhausted_implementation("impl-predecessor", shared_path)
        successor = exhausted_implementation(
            "impl-successor", shared_path, predecessor_id="impl-predecessor"
        )
        del successor["metadata"]["shared_path_succession"]["future_change_authority"]
        repo.write("da/domain-implementations.yml", implementation_catalog(
            predecessor, successor
        ))
        assert repo.run() == 1
        assert "ERR_SUCCESSION_INVALID" in errs(validator)
        assert "ERR_OVERLAPPING_PATHS" in errs(validator)

    def test_wildcard_succession_is_not_an_exception(self, repo, validator):
        shared_path = "src/shared/**"
        predecessor = exhausted_implementation("impl-predecessor", shared_path)
        successor = exhausted_implementation(
            "impl-successor", shared_path, predecessor_id="impl-predecessor"
        )
        repo.write("da/domain-implementations.yml", implementation_catalog(
            predecessor, successor
        ))
        assert repo.run() == 1
        assert "ERR_SUCCESSION_INVALID" in errs(validator)
        assert "ERR_OVERLAPPING_PATHS" in errs(validator)

    def test_dangling_predecessor_fails_closed(self, repo, validator):
        successor = exhausted_implementation(
            "impl-successor",
            "src/shared/contract.py",
            predecessor_id="impl-missing",
        )
        repo.write("da/domain-implementations.yml", implementation_catalog(successor))
        assert repo.run() == 1
        assert "ERR_SELECTOR_MISSING" in errs(validator)

    def test_succession_cycle_fails_closed(self, repo, validator):
        shared_path = "src/shared/contract.py"
        first = exhausted_implementation(
            "impl-a", shared_path, predecessor_id="impl-b"
        )
        second = exhausted_implementation(
            "impl-b", shared_path, predecessor_id="impl-a"
        )
        repo.write("da/domain-implementations.yml", implementation_catalog(first, second))
        assert repo.run() == 1
        assert "ERR_SUCCESSION_INVALID" in errs(validator)


class TestMalformedYaml:
    """A malformed artifact must produce a controlled error, never a traceback."""

    def test_top_level_list_reports_invalid_yaml(self, repo, validator):
        repo.write(repo.paths["initiatives"], "- just\n- a\n- list\n")
        assert repo.run() == 1
        assert "ERR_INVALID_YAML" in errs(validator)

    def test_top_level_scalar_reports_invalid_yaml(self, repo, validator):
        repo.write(repo.paths["workstreams"], "just a string\n")
        assert repo.run() == 1
        assert "ERR_INVALID_YAML" in errs(validator)

    def test_scalar_entry_in_initiatives_does_not_crash(self, repo, validator):
        repo.write(repo.paths["initiatives"], (
            'spec_name: initiatives\nspec_version: "1.0.0"\n'
            "initiatives:\n  - just-a-string\n"
        ))
        assert repo.run() == 1
        assert "is not a mapping" in errs(validator)

    def test_scalar_entry_in_implementations_does_not_crash(self, repo, validator):
        repo.write("da/domain-implementations.yml", (
            'spec_name: domain-implementations\nspec_version: "1.0.0"\n'
            "implementations:\n  - scalar-impl\n"
        ))
        assert repo.run() == 1
        assert "is not a mapping" in errs(validator)

    def test_mapping_where_list_expected_does_not_crash(self, repo, validator):
        repo.write(repo.paths["initiatives"], (
            'spec_name: initiatives\nspec_version: "1.0.0"\n'
            "initiatives:\n  foo: bar\n"
        ))
        assert repo.run() == 1
        assert "ERR_INVALID_YAML" in errs(validator)


class TestEmptyVersusAbsent:
    """An empty authoritative catalog must still fail dangling references;
    an absent one must not."""

    def test_empty_initiatives_catches_ghost_reference(self, repo, validator,
                                                       valid_workstreams):
        repo.write(repo.paths["initiatives"],
                   'spec_name: initiatives\nspec_version: "1.0.0"\ninitiatives: []\n')
        repo.write(repo.paths["workstreams"], valid_workstreams)
        assert repo.run() == 1
        assert "ERR_INITIATIVE_NOT_FOUND" in errs(validator)

    def test_absent_initiatives_tolerates_workstream_reference(self, repo, validator,
                                                               valid_workstreams):
        repo.write(repo.paths["workstreams"], valid_workstreams)
        assert repo.run() == 0, errs(validator)
        assert "ERR_INITIATIVE_NOT_FOUND" not in errs(validator)

    def test_empty_registry_catches_ghost_domain(self, repo, validator,
                                                 valid_workstreams):
        repo.write(repo.paths["domain_registry"], (
            'spec_name: domain-registry\nspec_version: "1.0.0"\ndomains: []\n'
        ))
        repo.write(repo.paths["workstreams"], valid_workstreams)
        assert repo.run() == 1
        assert "ERR_DOMAIN_NOT_FOUND" in errs(validator)


class TestReferentialIntegrity:
    def test_duplicate_initiative_id_is_ambiguous(self, repo, validator,
                                                  valid_initiatives):
        doubled = valid_initiatives + (
            "  - initiative_id: init-a\n"
            "    solution_repo_url: https://github.com/acme/other\n"
            "    solution_entrypoint: SOLUTION.md\n"
            "    solution_git_ref: main\n"
            "    status: active\n"
        )
        repo.write(repo.paths["initiatives"], doubled)
        assert repo.run() == 1
        assert "ERR_SELECTOR_AMBIGUOUS" in errs(validator)

    def test_routable_workstream_requires_entrypoint(self, repo, validator):
        repo.write(repo.paths["workstreams"], (
            'spec_name: domain-workstreams\nspec_version: "1.0.0"\n'
            "workstreams:\n"
            "  - workstream_id: ws-x\n"
            "    domain_id: order\n"
            "    workstream_entrypoint: null\n"
            "    workstream_git_ref: main\n"
            "    domain_repo_url: https://github.com/acme/domain-order\n"
            "    status: active\n"
        ))
        assert repo.run() == 1
        assert "ERR_ENTRYPOINT_MISSING" in errs(validator)

    def test_explicitly_passed_missing_file_is_an_error(self, repo, validator):
        assert repo.run(explicit=("initiatives",)) == 1
        assert "ERR_ENTRYPOINT_MISSING" in errs(validator)

    def test_workstream_rejects_standards_only_target(self, repo, validator,
                                                      valid_workstreams):
        repo.write(repo.paths["domain_registry"], (
            'spec_name: domain-registry\nspec_version: "2.0.0"\n'
            "domains:\n"
            "  - domain_id: order\n"
            "    name: Standards\n"
            "    owner: ea\n"
            "    entry_type: standards_provider\n"
            "    domain_repo_url: https://github.com/acme/standards\n"
            "    domain_git_ref: main\n"
            "    status: active\n"
            "    standards_provider:\n"
            "      entrypoint: STANDARDS.md\n"
            "      pattern_index_ref: patterns.yml\n"
        ))
        repo.write(repo.paths["workstreams"], valid_workstreams)
        assert repo.run() == 1
        assert "ERR_WORKSTREAM_TARGET_NOT_DOMAIN" in errs(validator)

    def test_multiple_active_standards_defaults_fail(self, repo, validator):
        rows = ""
        for domain_id in ("standards-a", "standards-b"):
            rows += (
                f"  - domain_id: {domain_id}\n"
                "    name: Standards\n"
                "    owner: ea\n"
                "    entry_type: standards_provider\n"
                "    domain_repo_url: https://github.com/acme/standards\n"
                "    domain_git_ref: main\n"
                "    status: active\n"
                "    standards_provider:\n"
                "      enterprise_default: true\n"
                "      entrypoint: STANDARDS.md\n"
                "      pattern_index_ref: patterns.yml\n"
            )
        repo.write(repo.paths["domain_registry"],
                   'spec_name: domain-registry\nspec_version: "2.0.0"\ndomains:\n' + rows)
        assert repo.run() == 1
        assert "ERR_STANDARDS_DEFAULT_AMBIGUOUS" in errs(validator)

    def test_initiative_rejects_in_progress_provider(self, repo, validator):
        repo.write(repo.paths["initiatives"], (
            'spec_name: initiatives\nspec_version: "1.1.0"\n'
            "initiatives:\n"
            "  - initiative_id: init-a\n"
            "    solution_repo_url: https://github.com/acme/solution-a\n"
            "    solution_entrypoint: SOLUTION.md\n"
            "    solution_git_ref: main\n"
            "    status: active\n"
            "    standards_domain_id: standards\n"
        ))
        repo.write(repo.paths["domain_registry"], (
            'spec_name: domain-registry\nspec_version: "2.0.0"\n'
            "domains:\n"
            "  - domain_id: standards\n"
            "    name: Standards\n"
            "    owner: ea\n"
            "    entry_type: standards_provider\n"
            "    domain_repo_url: https://github.com/acme/standards\n"
            "    domain_git_ref: main\n"
            "    status: in_progress\n"
            "    standards_provider:\n"
            "      entrypoint: STANDARDS.md\n"
            "      pattern_index_ref: patterns.yml\n"
        ))
        assert repo.run() == 1
        assert "ERR_STANDARDS_DOMAIN_NOT_ELIGIBLE" in errs(validator)

    def test_local_provider_contract_and_pattern_documents_are_checked(
        self, repo, validator
    ):
        repo.write("AGENTS.md", "# AGENTS\n")
        repo.write("STANDARDS.md", (
            "# STANDARDS\n\n"
            "## Purpose\nStandards.\n\n"
            "## Ownership\nEA.\n\n"
            "## Pattern Index\n[patterns.yml](patterns.yml)\n"
            "Approved alternate indexes are recorded in the resolution receipt.\n\n"
            "## Publication Policy\nApproved content only.\n\n"
            "## Escalation\nContact EA.\n"
        ))
        repo.write("patterns.yml", (
            'spec_name: pattern-index\nspec_version: "1.0.0"\n'
            "patterns:\n"
            "  - pattern_id: missing\n"
            "    path: patterns/missing.md\n"
            "    title: Missing\n"
        ))
        repo.write(repo.paths["domain_registry"], (
            'spec_name: domain-registry\nspec_version: "2.0.0"\n'
            "domains:\n"
            "  - domain_id: standards\n"
            "    name: Standards\n"
            "    owner: ea\n"
            "    entry_type: standards_provider\n"
            "    domain_repo_url: https://github.com/acme/enterprise\n"
            "    domain_git_ref: main\n"
            "    status: active\n"
            "    standards_provider:\n"
            "      enterprise_default: true\n"
            "      entrypoint: STANDARDS.md\n"
            "      pattern_index_ref: patterns.yml\n"
        ))
        assert repo.run(repo_url="https://github.com/acme/enterprise") == 1
        assert "ERR_PATTERN_INDEX_INVALID" in errs(validator)

    def test_initiatives_1_1_selection_rejects_registry_1_x(self, repo, validator):
        repo.write(repo.paths["initiatives"], (
            'spec_name: initiatives\nspec_version: "1.1.0"\n'
            "initiatives:\n"
            "  - initiative_id: init-a\n"
            "    solution_repo_url: https://github.com/acme/solution-a\n"
            "    solution_entrypoint: SOLUTION.md\n"
            "    solution_git_ref: main\n"
            "    status: active\n"
            "    standards_domain_id: order\n"
        ))
        repo.write(repo.paths["domain_registry"], (
            'spec_name: domain-registry\nspec_version: "1.0.0"\n'
            "domains:\n"
            "  - domain_id: order\n"
            "    name: Order\n"
            "    owner: da\n"
            "    status: active\n"
        ))
        assert repo.run() == 1
        assert "standards selection requires domain-registry 2.x" in errs(validator)


class TestDomainChangeHandoff:
    def test_legacy_handoff_ref_remains_opaque(self, repo, validator):
        repo.write("inputs/workstreams/ws-init-a-order/WORKSTREAM.md", "# Workstream\n")
        repo.write(
            repo.paths["workstreams"],
            workstream_catalog("unused.yml", "a" * 40, "sha256:" + "b" * 64, legacy=True),
        )
        assert repo.run(repo_url="https://github.com/acme/domain-order") == 0, errs(validator)

    def test_local_change_handoff_is_read_from_its_commit_and_agrees(self, repo, validator):
        artifact_path, commit_sha, digest = commit_handoff(repo, handoff_document())
        repo.write(repo.paths["workstreams"], workstream_catalog(artifact_path, commit_sha, digest))
        assert repo.run(repo_url="https://github.com/acme/domain-order") == 0, errs(validator)

    def test_local_change_handoff_digest_mismatch_fails_closed(self, repo, validator):
        artifact_path, commit_sha, _ = commit_handoff(repo, handoff_document())
        repo.write(
            repo.paths["workstreams"],
            workstream_catalog(artifact_path, commit_sha, "sha256:" + "0" * 64),
        )
        assert repo.run(repo_url="https://github.com/acme/domain-order") == 1
        assert "ERR_CHANGE_HANDOFF_DIGEST_MISMATCH" in errs(validator)

    def test_local_change_handoff_catalog_disagreement_fails_closed(self, repo, validator):
        artifact_path, commit_sha, digest = commit_handoff(
            repo, handoff_document(domain_id="billing")
        )
        repo.write(repo.paths["workstreams"], workstream_catalog(artifact_path, commit_sha, digest))
        assert repo.run(repo_url="https://github.com/acme/domain-order") == 1
        assert "ERR_CHANGE_HANDOFF_CONFLICT" in errs(validator)

    def test_acceptance_criterion_identity_is_unique(self, repo, validator):
        artifact_path, commit_sha, digest = commit_handoff(
            repo, handoff_document(duplicate_criterion=True)
        )
        repo.write(repo.paths["workstreams"], workstream_catalog(artifact_path, commit_sha, digest))
        assert repo.run(repo_url="https://github.com/acme/domain-order") == 1
        assert "ERR_SELECTOR_AMBIGUOUS" in errs(validator)

    def test_remote_change_handoff_is_not_misreported_as_content_verified(self, repo, validator):
        repo.write(
            repo.paths["workstreams"],
            workstream_catalog(
                "inputs/workstreams/ws-init-a-order/domain-change-handoff.yml",
                "a" * 40,
                "sha256:" + "b" * 64,
            ),
        )
        assert repo.run(repo_url="https://github.com/acme/other") == 0, errs(validator)
        assert "remote Git artifact was not available" in warns(validator)


class TestPlatformConvention:
    def test_full_platform_route_is_clean(self, repo, validator, valid_initiatives):
        repo.write(repo.paths["initiatives"], valid_initiatives)
        repo.write(repo.paths["platform_registry"], (
            'spec_name: platform-registry\nspec_version: "1.0.0"\n'
            "platforms:\n"
            "  - platform_id: integration-messaging\n"
            "    name: Integration Messaging\n"
            "    owner: platform-engineering\n"
            "    platform_repo_url: https://github.com/acme/platform-integration\n"
            "    platform_entrypoint: PLATFORM.md\n"
            "    platform_git_ref: main\n"
            "    status: active\n"
        ))
        repo.write(repo.paths["platform_workstreams"], (
            'spec_name: platform-workstreams\nspec_version: "1.0.0"\n'
            "workstreams:\n"
            "  - workstream_id: ws-init-a-integration-messaging\n"
            "    initiative_id: init-a\n"
            "    platform_id: integration-messaging\n"
            "    workstream_entrypoint: inputs/workstreams/ws-init-a-integration-messaging/WORKSTREAM.md\n"
            "    workstream_git_ref: feature/ws-init-a-integration-messaging\n"
            "    status: active\n"
        ))
        repo.write("platform/integration-messaging/platform-implementations.yml", (
            'spec_name: platform-implementations\nspec_version: "1.0.0"\n'
            "implementations:\n"
            "  - implementation_id: jms-broker\n"
            "    status: active\n"
            "    repo:\n"
            "      url: https://github.com/acme/jms-platform\n"
            "      paths: ['**']\n"
        ))
        assert repo.run() == 0, errs(validator)

    def test_platform_registry_is_authoritative_for_repo_url(self, repo, validator):
        repo.write(repo.paths["platform_registry"], (
            'spec_name: platform-registry\nspec_version: "1.0.0"\n'
            "platforms:\n"
            "  - platform_id: integration-messaging\n"
            "    name: Integration Messaging\n"
            "    owner: platform-engineering\n"
            "    platform_repo_url: https://github.com/acme/platform-a\n"
            "    platform_entrypoint: PLATFORM.md\n"
            "    platform_git_ref: main\n"
            "    status: active\n"
        ))
        repo.write(repo.paths["platform_workstreams"], (
            'spec_name: platform-workstreams\nspec_version: "1.0.0"\n'
            "workstreams:\n"
            "  - workstream_id: ws-init-a-integration-messaging\n"
            "    platform_id: integration-messaging\n"
            "    workstream_entrypoint: WORKSTREAM.md\n"
            "    workstream_git_ref: main\n"
            "    platform_repo_url: https://github.com/acme/platform-b\n"
            "    status: active\n"
        ))
        assert repo.run() == 1
        assert "ERR_CONFLICT" in errs(validator)

    def test_workstream_id_is_unique_across_domain_and_platform_routes(
        self, repo, validator, valid_workstreams
    ):
        repo.write(repo.paths["workstreams"], valid_workstreams)
        repo.write(repo.paths["platform_workstreams"], (
            'spec_name: platform-workstreams\nspec_version: "1.0.0"\n'
            "workstreams:\n"
            "  - workstream_id: ws-init-a-order\n"
            "    platform_id: integration-messaging\n"
            "    workstream_entrypoint: WORKSTREAM.md\n"
            "    workstream_git_ref: main\n"
            "    platform_repo_url: https://github.com/acme/platform-integration\n"
            "    status: active\n"
        ))
        assert repo.run() == 1
        assert "appears in both Domain and Platform" in errs(validator)

    def test_local_platform_change_handoff_is_verified(self, repo, validator):
        artifact_path, commit_sha, digest = commit_handoff(
            repo,
            platform_handoff_document(),
            artifact_path="inputs/workstreams/ws-init-a-integration-messaging/platform-change-handoff.yml",
        )
        repo.write(
            repo.paths["platform_workstreams"],
            platform_workstream_catalog(artifact_path, commit_sha, digest),
        )
        assert repo.run(repo_url="https://github.com/acme/platform-integration") == 0, errs(validator)


class TestHeaderContract:
    def test_bare_version_header_fails_schema(self, repo, validator):
        repo.write(repo.paths["initiatives"], (
            'version: "1.0"\n'
            "initiatives:\n"
            "  - initiative_id: init-a\n"
            "    solution_repo_url: https://github.com/acme/solution-a\n"
            "    solution_entrypoint: SOLUTION.md\n"
            "    solution_git_ref: main\n"
            "    status: active\n"
        ))
        assert repo.run() == 1
        assert "spec_name" in errs(validator)

    def test_standards_fields_require_initiatives_1_1(self, repo, validator):
        repo.write(repo.paths["initiatives"], (
            'spec_name: initiatives\nspec_version: "1.0.0"\n'
            "initiatives:\n"
            "  - initiative_id: init-a\n"
            "    solution_repo_url: https://github.com/acme/solution-a\n"
            "    solution_entrypoint: SOLUTION.md\n"
            "    solution_git_ref: main\n"
            "    status: active\n"
            "    standards_domain_id: standards\n"
        ))
        assert repo.run() == 1
        assert "ERR_VERSION_UNSUPPORTED" in errs(validator)


class TestDegradedValidation:
    def test_missing_jsonschema_warns_instead_of_silence(self, repo, validator,
                                                         monkeypatch,
                                                         valid_initiatives):
        monkeypatch.setattr(validator, "HAS_JSONSCHEMA", False)
        repo.write(repo.paths["initiatives"], valid_initiatives)
        assert repo.run() == 0
        assert "jsonschema is not installed" in warns(validator)

    def test_lint_errors_still_fire_without_jsonschema(self, repo, validator,
                                                       monkeypatch):
        monkeypatch.setattr(validator, "HAS_JSONSCHEMA", False)
        repo.write("da/domain-implementations.yml", (
            'spec_name: domain-implementations\nspec_version: "1.0.0"\n'
            "implementations:\n  foo: bar\n"
        ))
        assert repo.run() == 1
        assert "ERR_INVALID_YAML" in errs(validator)

    def test_missing_schema_file_is_an_error(self, repo, validator, tmp_path,
                                             valid_initiatives):
        empty_schema_dir = tmp_path / "no-schemas-here"
        empty_schema_dir.mkdir()
        repo.write(repo.paths["initiatives"], valid_initiatives)
        assert repo.run(schema_dir=empty_schema_dir) == 1
        assert "ERR_SCHEMA_MISSING" in errs(validator)


class TestSchemaDirResolution:
    def test_explicit_dir_wins(self, validator, tmp_path, schema_dir):
        resolved = validator.resolve_schema_dir(tmp_path, str(schema_dir))
        assert resolved == schema_dir.resolve()

    def test_root_schemas_dir_is_preferred(self, validator, tmp_path):
        vendored = tmp_path / "schemas"
        vendored.mkdir()
        assert validator.resolve_schema_dir(tmp_path, None) == vendored.resolve()

    def test_falls_back_to_tool_schemas_for_adopter_repos(self, validator,
                                                          tmp_path, schema_dir):
        # tmp_path has no schemas/ of its own -> the tool's bundled top-level
        # schemas/ must be found so the default command works everywhere.
        resolved = validator.resolve_schema_dir(tmp_path, None)
        assert resolved == schema_dir.resolve()
        assert (resolved / "initiatives.schema.json").exists()
