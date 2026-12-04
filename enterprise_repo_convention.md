# Proposal: Multi-Level Repository Navigation and Routing Convention

Status: Draft
Audience: standards/community contributors, platform/tool builders, enterprise architecture teams
Scope: Multi-repository human and agent collaboration across enterprise,
solution, domain, platform, and implementation execution contexts

## 1. Problem

`AGENTS.md` is strong for repo-local behavior, but enterprise delivery spans multiple repositories and architecture levels.
At scale, teams need:

1. Level-aware entrypoints.
2. Deterministic cross-repository routing.
3. Explicit ownership, governance, and failure behavior.

This proposal addresses these needs with level entrypoints (Layer A) and optional routing catalogs for automation (Layer B).

## 2. Proposed Solution

This proposal is the solution to the problem in Section 1: it keeps repo-local guidance lightweight and human-friendly, while still enabling deterministic cross-repository routing for automation when needed.

### Guiding Principle: Progressive Disclosure Across Repositories

This proposal applies progressive disclosure at every scale instead of piling everything into one repository and one file:

1. **Repository level** (Layer B, when present): routing catalogs (`initiatives.yml`, Domain routing catalogs, and Platform routing catalogs) disclose the next stable target and, when needed, the exact workstream context to open. Resolution is deterministic -- you either resolve the selector or fail closed (see Section 5.5).
2. **File level** (Layer A): entrypoints disclose *what matters* in that repo. They are maps, not encyclopedias.
3. **Artifact level**: linked catalogs and design files disclose *the detail* -- only when you follow the link.

Each layer reveals only what is relevant at that layer. Where routing catalogs exist, they are simply the coarsest grain of disclosure.

To implement this principle, the proposal defines two independent layers (adoptable separately):

1. **Layer A: Entrypoint Convention**
   1. Purpose: human/agent navigation and context discovery.
   2. Tooling dependency: none.
2. **Layer B: Routing Catalog Specification (optional)**
   1. Purpose: deterministic machine routing between levels (for example Enterprise repo to Solution repo and then to Domain or Platform repos).
   2. Tooling dependency: a tool-capable consumer is required, such as an agent, script, IDE integration, or orchestration runtime.

An organization can adopt Layer A without Layer B, but conformance profiles start at routed adoption.

Catalogs at a glance:

```yaml
# initiatives.yml
spec_name: initiatives
spec_version: "1.0.0"
initiatives:
  - { initiative_id: init-example, solution_repo_url: https://github.com/example/solution-repo, solution_entrypoint: SOLUTION.md, solution_git_ref: main, status: active }
```

```yaml
# domain-workstreams.yml
spec_name: domain-workstreams
spec_version: "1.0.0"
workstreams:
  - { workstream_id: ws-init-example-order, initiative_id: init-example, domain_id: order, workstream_entrypoint: inputs/workstreams/ws-init-example-order/WORKSTREAM.md, workstream_git_ref: feature/ws-init-example-order, domain_repo_url: https://github.com/example/order-domain-repo, status: active }
```

```yaml
# domain-implementations.yml
spec_name: domain-implementations
spec_version: "1.0.0"
implementations:
  - { implementation_id: order-api, status: active, repo: { paths: ["src/order-api/*"] } }
```

```yaml
# platform-workstreams.yml
spec_name: platform-workstreams
spec_version: "1.0.0"
workstreams:
  - { workstream_id: ws-init-example-messaging, initiative_id: init-example, platform_id: integration-messaging, workstream_entrypoint: inputs/workstreams/ws-init-example-messaging/WORKSTREAM.md, workstream_git_ref: feature/ws-init-example-messaging, platform_repo_url: https://github.com/example/integration-platform-repo, status: active }
```

```mermaid
flowchart LR
    subgraph ER["Enterprise repo"]
        EEntry["ENTERPRISE.md"]:::entry
        ELocal["Other enterprise files
        (readmes, policies, strategy docs)"]:::artifact
        ERoute["initiatives.yml
        (select solution repo)"]:::routing

        EEntry -->|"links to"| ELocal
        EEntry -->|"need a solution?"| ERoute
    end

    subgraph SR["Solution repo"]
        SEntry["SOLUTION.md"]:::entry
        SLocal["Other solution files
        (architecture, ADRs, roadmaps)"]:::artifact
        SRoute["domain-workstreams.yml
        (select domain workstream)"]:::routing
        SPRoute["platform-workstreams.yml
        (select Platform workstream)"]:::routing

        SEntry -->|"links to"| SLocal
        SEntry -->|"need a domain?"| SRoute
        SEntry -->|"need a Platform?"| SPRoute
    end

    subgraph PR["Platform repo"]
        PEntry["PLATFORM.md"]:::entry
        PLocal["Platform baselines, connection definitions,
        guardrails, and runbook navigation"]:::artifact
        PEntry -->|"links to"| PLocal
    end

    subgraph DR["Domain repo"]
        DEntry["DOMAIN.md"]:::entry
        DLocal["Other domain files
        (ADRs, API specs, schemas)"]:::artifact

        DEntry -->|"links to"| DLocal
    end

    EEntry -->|"when available"| Assessment["Assessment repository or local assessment overview"]:::artifact
    ERoute -->|"open repo"| SEntry
    SRoute -->|"open workstream context"| DEntry
    SPRoute -->|"open workstream context"| PEntry

    classDef routing fill:#e8f4f8,stroke:#4a9aba;
    classDef entry fill:#f0f8e8,stroke:#6aaa4a;
    classDef artifact fill:#fdf5e8,stroke:#c8963a;
```

## 3. Layer A: Entrypoint Convention

### 3.1 Entrypoint Files

1. `AGENTS.md` (existing agents.md standard; unchanged).
2. `ENTERPRISE.md` (enterprise-level entrypoint).
3. `SOLUTION.md` (solution-level entrypoint).
4. `DOMAIN.md` (domain-level entrypoint).
5. `PLATFORM.md` (Platform-level entrypoint).

This convention defines Enterprise and Solution levels followed by two durable
downstream ownership views: Domain and Platform. Platform covers operational
integration architecture; Integration is not another level. `dev` remains an
implementation execution role and does not introduce `DEV.md`.

### 3.2 Entrypoint Rules

1. `AGENTS.md` remains the repo-local behavior contract.
2. The level entrypoint for a repository SHOULD exist when that level is present.
3. Entrypoints SHOULD stay concise and link to canonical machine artifacts instead of duplicating mutable data. This is especially important when catalogs are generated -- the entrypoint links to the artifact; it does not replicate it.
4. Upstream entrypoint links MUST be deterministic and level-explicit: `SOLUTION.md` MUST include an `ENTERPRISE.md` link when the enterprise level exists; `DOMAIN.md` and `PLATFORM.md` MUST include an `ENTERPRISE.md` link when the enterprise level exists. Neither downstream entrypoint requires `SOLUTION.md` as a parent because Initiative associations are many-to-many and belong in routing catalogs and handoffs.
5. When routing catalogs exist, downstream target information MUST be maintained in the canonical YAML catalogs. Entrypoints MAY include lightweight navigation links, but SHOULD avoid duplicating exhaustive downstream mappings to prevent drift.
6. If no upstream level exists, the Parent section MUST state `Not applicable`.
7. Agents MUST start with `AGENTS.md`. `AGENTS.md` MUST instruct agents to always read the repository's level entrypoint (`ENTERPRISE.md`, `SOLUTION.md`, `DOMAIN.md`, or `PLATFORM.md`) for architectural context and navigation. The canonical instruction form is: `Always read <LEVEL>.md`.
8. When an enterprise assessment exists, `ENTERPRISE.md` SHOULD link to its overview from Read First. Use the overview in the assessment repository when it is maintained separately, or a relative link when it is maintained locally. The assessment provides evidence for decisions about enterprise structure, domain boundaries, and candidate initiatives.
9. An enterprise MAY maintain a view of applications with unresolved architecture ownership. When this view exists, `ENTERPRISE.md` SHOULD link to it. Include an application while at least one responsibility lacks an accepted Domain or Platform owner. Remove it from the view once all responsibilities have accepted owners. An enterprise MAY provide this view by filtering an existing inventory. An inventory entry alone MUST NOT be used to select a delivery target or authorize work.

Implementation references:

1. AGENTS handoff templates: [AGENTS.ea.md.template](skills/ea-convention/templates/AGENTS.ea.md.template), [AGENTS.sa.md.template](skills/ea-convention/templates/AGENTS.sa.md.template), [AGENTS.da.md.template](skills/ea-convention/templates/AGENTS.da.md.template), [AGENTS.platform.md.template](skills/ea-convention/templates/AGENTS.platform.md.template)
2. Level entrypoint templates: [ENTERPRISE.md.template](skills/ea-convention/templates/ENTERPRISE.md.template), [SOLUTION.md.template](skills/ea-convention/templates/SOLUTION.md.template), [DOMAIN.md.template](skills/ea-convention/templates/DOMAIN.md.template), [PLATFORM.md.template](skills/ea-convention/templates/PLATFORM.md.template)
3. Core profile overview: [examples/core/README.md](examples/core/README.md)
4. Governed profile overview: [examples/governed/README.md](examples/governed/README.md)
5. Representative core artifacts: [examples/core/enterprise-repo/ENTERPRISE.md](examples/core/enterprise-repo/ENTERPRISE.md), [examples/core/enterprise-repo/initiatives.yml](examples/core/enterprise-repo/initiatives.yml), [examples/core/solution-repo/SOLUTION.md](examples/core/solution-repo/SOLUTION.md), [examples/core/solution-repo/domain-workstreams.yml](examples/core/solution-repo/domain-workstreams.yml), [examples/core/domain-repo/DOMAIN.md](examples/core/domain-repo/DOMAIN.md), [examples/core/domain-repo/domain-implementations.yml](examples/core/domain-repo/domain-implementations.yml)

Repository-local bounded-context guidance note:

1. In a Domain repository, `AGENTS.md` SHOULD reinforce that the repository is a bounded context. A concise pattern is: `You are operating strictly inside the <Domain Name> bounded context. Never modify or reference artifacts owned by another domain without escalation through the authoritative routing or governance artifacts.`

Example traversal:

1. Read `AGENTS.md`.
2. Open the level entrypoint named by that repo's startup instruction.
3. Use the canonical selector catalog for the next boundary instead of searching by repo name.
4. Open the resolved target repository and entrypoint.
5. Re-anchor on the target repository's local `AGENTS.md` before continuing.

### 3.3 Parent Link Format

Accepted parent link forms:

1. Absolute HTTPS URL to parent entrypoint file.
2. Repository-relative path when parent is in the same repository.
3. Stable repository identifier plus path (when URL is resolved at runtime).
4. The Parent section SHOULD label upstream links by level (for example `ENTERPRISE`).

Identifier note:

1. A stable repository identifier SHOULD be provider-qualified and durable (for example `github:example-org/ea-repo`).
2. Example parent reference: `github:example-org/ea-repo#/ENTERPRISE.md`.

### 3.4 Role Semantics

The repository model implies four common working roles:

1. `ea`: enterprise architecture. Owns cross-solution portfolio navigation, enterprise-level routing semantics, and enterprise governance artifacts.
2. `sa`: solution architecture. Owns solution-level decomposition, workstream routing, and solution-scoped coordination across domains.
3. `da`: domain architecture. Owns domain boundaries, domain design baselines, and the authoritative mapping from `implementation_id` to implementation targets.
4. `dev`: implementation execution role operating within the scope defined by
   the owning Domain or Platform authority. It consumes the corresponding
   architecture context and implementation target but does not define a new
   architecture level.
5. `platform`: Platform Architecture, Platform Engineering, Integration Platform Engineering, or SRE authority. Owns durable technical Platform baselines, operated runtime connections, operational guardrails, and Platform-to-implementation routing.

Integration ownership rule:

1. Solution Architecture designs the end-to-end interaction under the Initiative.
2. The providing Domain or component owns the semantic API, event, or schema contract identified by `interface_id`.
3. Platform owns the deployed and operated realization identified by `connection_id`, including brokers, gateways, endpoints, queues/topics, network paths, security, capacity, resilience, observability, and support procedures.
4. A repository operated by Integration Platform Engineering is a Platform repository. This convention does not define `INTEGRATION.md` or a separate Integration routing hierarchy.

Bounded-context contract:

1. `DOMAIN.md` plus `domain-implementations.yml` define the canonical bounded-context contract for a domain.
2. This contract SHOULD make the domain's ubiquitous language, invariants, authoritative interfaces, and implementation targets explicit.
3. Domain-to-domain relationships MUST be expressed through domain-owned artifacts such as entrypoints, schemas, APIs, or other authoritative references. They MUST NOT be inferred from repository adjacency, naming similarity, or incidental code references.
4. `da` owns this contract. `dev` executes within it.

Normative `dev` semantics:

1. `dev` is subordinate to the architecture authority that selected its
   implementation target. The upstream contract is `DOMAIN.md` plus
   `domain-implementations.yml`, or `PLATFORM.md` plus
   `platform-implementations.yml`, and the artifacts linked from that context.
2. The ownership boundary is defined by artifacts, not by the specific human,
   agent, or tool performing the work. Domain or Platform owns the architecture
   baseline and implementation specification; `dev` owns implementation-local
   code, configuration, tests, build/deployment files, service documentation,
   and repo-local `AGENTS.md` behavior.
3. The owning architecture artifacts remain authoritative. Implementation-local
   documentation MUST NOT override Domain or Platform baselines.
4. `dev` traversal is read-down, execute-locally. It MAY consume upstream
   architecture context but MUST escalate gaps or defects to the owning layer
   rather than silently patch architecture-owned artifacts.
5. `dev` adds no mandatory catalog. The applicable Domain-to-implementation or
   Platform-to-implementation catalog is the architecture/execution boundary.
6. `dev` does not consume `sa` artifacts directly by default. Direct use is
   allowed only when the owning Domain or Platform artifact explicitly links or
   delegates to the SA artifact.
7. Delegation MUST be an authoritative reference in an owner-controlled
   artifact, such as `DOMAIN.md`, `PLATFORM.md`, or an associated canonical YAML
   artifact. Chat history and tool-specific workspace state are insufficient.
8. These `dev` rules are tool-agnostic. Any coding agent or implementation actor operating at this layer, including tools such as Codex, Cursor, Copilot, or equivalent systems, is subject to the same traversal and ownership constraints.
9. If one team performs both architecture ownership and implementation, the
   repository MAY collapse roles operationally, but the boundary between
   architecture-level and implementation-local artifacts SHOULD remain explicit.

### 3.5 Minimal Entrypoint Examples

#### ENTERPRISE.md (minimal)

```markdown
# ENTERPRISE

Purpose: Enterprise portfolio entrypoint.

## Read First
1. This file — enterprise context and navigation
2. [Enterprise assessment](https://example.org/enterprise-assessment) — current state, gaps, and recommendations
3. [Applications with unresolved ownership](architecture/enterprise/application-inventory.md) — include when available

## Parent
Not applicable

## Canonical Artifacts
- initiatives.yml
- domain-registry.yml
```

#### SOLUTION.md (minimal)

```markdown
# SOLUTION

Purpose: Solution architecture entrypoint.

## Read First
1. This file — solution context and navigation

## Parent
- [ENTERPRISE](https://github.com/example/ea-repo/blob/main/ENTERPRISE.md)

## Canonical Artifacts
- domain-workstreams.yml
- solution-index.yml
```

#### DOMAIN.md (minimal)

```markdown
# DOMAIN

Purpose: Domain architecture entrypoint.

## Read First
1. This file — domain context and navigation

## Parent
- [ENTERPRISE](https://github.com/example/ea-repo/blob/main/ENTERPRISE.md)

## Canonical Artifacts
- domain-implementations.yml
```

#### PLATFORM.md (minimal)

```markdown
# PLATFORM

Purpose: Durable Platform and operational integration architecture entrypoint.

## Read First
1. This file — Platform context and navigation

## Parent
- [ENTERPRISE](https://github.com/example/ea-repo/blob/main/ENTERPRISE.md)

## Canonical Artifacts
- platform-implementations.yml
- architecture/platforms/<platform_id>/platform-design.yml
- architecture/platforms/<platform_id>/connection-catalog.yml
```

## 4. Bootstrap Discovery (Core for Routed Profiles)

For routed profiles (Core/Governed), implementations MUST provide at least one deterministic bootstrap mechanism that resolves the topmost level present in the organization:

1. Explicit startup parameter.
2. Environment variable.
3. Well-known discovery endpoint.

The bootstrap target is the highest-level repository in the routing chain (enterprise repo for three-level organizations, solution repo for two-level organizations). Implementations MUST document which mechanism is authoritative.

## 5. Layer B: Routing Catalog Specification

Path placement is intentionally implementation-defined.
This standard defines file names and semantics, not fixed directories.

### 5.1 Canonical Catalog Set

| Catalog | Level | Selector | Resolves |
|---|---|---|---|
| `initiatives.yml` | Enterprise | `initiative_id` | `solution_repo_url` + `solution_entrypoint` + `solution_git_ref` |
| `domain-workstreams.yml` | Solution | `workstream_id` | workstream context (see Section 5.3) |
| `domain-implementations.yml` | Domain | `implementation_id` | repo location + optional entrypoint/ref |
| `platform-workstreams.yml` | Solution | `workstream_id` | Platform workstream context (see Section 5.3) |
| `platform-implementations.yml` | Platform | `implementation_id` | repo location + optional entrypoint/ref |

`domain-change-handoff.yml` is an optional canonical companion artifact rather
than a routing catalog. It carries the portable, immutable requested-change
contract for one Solution-to-Domain Workstream when a catalog row declares a
typed `change_handoff_ref`.

`platform-change-handoff.yml` is the corresponding optional companion for one
Solution-to-Platform Workstream. `platform-registry.yml` is the governed
Enterprise catalog for stable `platform_id` resolution.

Catalog resolution is defined per boundary. This specification does not guarantee automatic selector propagation across boundaries; the caller must possess or obtain the selector for the next boundary independently. Implementations MAY define handoff mechanisms that carry selectors across boundaries, but such mechanisms are implementation-specific.

Format rules:

1. YAML is the canonical format for all catalogs in this proposal.
2. Canonical routing catalogs MUST NOT embed mutable orchestration or execution
   progress. In particular, Domain and Platform workstream catalogs MUST NOT contain a
   top-level `execution` field. Runtimes MUST record progress, processed or
   skipped workstreams, and similar operational state in separate runtime-owned
   state artifacts or receipts.

Catalog intent at a glance:

```yaml
# enterprise to solution
spec_name: initiatives
spec_version: "1.0.0"
initiatives:
  - initiative_id: init-bss-modernization
    solution_repo_url: https://github.com/acme/solution-bss
    solution_entrypoint: SOLUTION.md
    solution_git_ref: main
    status: active
```

```yaml
# solution to domain handoff
spec_name: domain-workstreams
spec_version: "1.0.0"
workstreams:
  - workstream_id: ws-bss-order
    initiative_id: init-bss-modernization
    domain_id: order
    workstream_entrypoint: inputs/workstreams/ws-bss-order/WORKSTREAM.md
    workstream_git_ref: feature/ws-bss-order
    domain_repo_url: https://github.com/acme/domain-order
    status: active
```

```yaml
# domain to implementation target
spec_name: domain-implementations
spec_version: "1.0.0"
implementations:
  - implementation_id: order-api
    status: active
    repo:
      paths: ["src/order-api/*"]
```

```yaml
# solution to Platform handoff
spec_name: platform-workstreams
spec_version: "1.0.0"
workstreams:
  - workstream_id: ws-bss-integration-messaging
    initiative_id: init-bss-modernization
    platform_id: integration-messaging
    workstream_entrypoint: inputs/workstreams/ws-bss-integration-messaging/WORKSTREAM.md
    workstream_git_ref: feature/ws-bss-integration-messaging
    platform_repo_url: https://github.com/acme/platform-integration
    status: active
```

Authorship note: Routing catalogs are typically generated artifacts -- produced by an intake pipeline that filters a richer source (for example `initiative-pipeline.yml`) and writes the selector manifest. Because they are generated, they must remain separate from the human-authored entrypoint (`ENTERPRISE.md`). Inlining them into the entrypoint would either make the entrypoint a generated file (conflicting with its role as a stable navigation guide) or introduce a hand-maintained duplicate that drifts from the pipeline source.

### 5.2 Versioning Contract

Catalog headers MUST follow the canonical schema for that catalog type:

1. `initiatives.yml` MUST include `spec_name` and `spec_version`.
2. `domain-workstreams.yml` MUST include `spec_name` and `spec_version`.
3. `domain-implementations.yml` MUST include `spec_name` and `spec_version`.
4. `platform-workstreams.yml` and `platform-implementations.yml` MUST include
   `spec_name` and `spec_version` when those boundaries are present.
5. Governed companion artifacts with authoritative schemas in this repository follow the same header discipline:
   1. `domain-registry.yml` MUST include `spec_name` and `spec_version`.
   2. `solution-index.yml` MUST include `spec_name` and `spec_version`.
   3. `domain-change-handoff.yml`, when present, MUST include
      `spec_name: domain-change-handoff` and `spec_version`.
   4. `platform-registry.yml`, when present, MUST include
      `spec_name: platform-registry` and `spec_version`.
   5. `platform-change-handoff.yml`, when present, MUST include
      `spec_name: platform-change-handoff` and `spec_version`.

Version rules:

1. `MAJOR`: breaking change.
2. `MINOR`: backward-compatible additive change.
3. `PATCH`: backward-compatible clarification/fix.

Runtime behavior:

1. Consumers MUST fail closed on unknown `MAJOR` versions.
2. Producers MUST provide migration notes when incrementing `MAJOR`.

Authoritative machine-readable schemas for canonical catalog validation are maintained under `schemas/`. These schemas define structural validation for canonical catalogs and are versioned alongside the catalog header contract in this section. Topology-dependent conditions from Sections 5.3, 5.5, and 9 remain normative validator rules in addition to standalone schema validation because they depend on the surrounding artifact set.
Appendix A lists the schema file paths, schema identifiers, and intended purpose for each canonical schema without duplicating schema structure in Markdown.

### 5.3 Minimum Fields

#### Architecture-owner and implementation repository URLs

The convention distinguishes durable architecture governance homes from
implementation targets. They commonly resolve to different repositories.

| Field | Catalog | Layer | Points at | What lives there |
| --- | --- | --- | --- | --- |
| `domain_repo_url` | `domain-registry.yml` (governed profile); also `domain-workstreams.yml` for self-sufficient routing | Enterprise governance / solution-to-domain boundary | The domain's governance home | `DOMAIN.md`, `AGENTS.md`, the bounded-context contract and domain design baselines |
| `platform_repo_url` | `platform-registry.yml` (governed profile); also `platform-workstreams.yml` for self-sufficient routing | Enterprise governance / solution-to-Platform boundary | The Platform governance home | `PLATFORM.md`, `AGENTS.md`, Platform baselines, connection definitions, guardrails, and runbook navigation |
| `repo.url` | `domain-implementations.yml` | Domain to implementation | An implementation (code) target | agent/skill/service code, tests, build files |
| `repo.url` | `platform-implementations.yml` | Platform to implementation | A Platform implementation target | Platform code/configuration, tests, deployment assets, and implementation-local documentation |

`domain_repo_url` answers *"where is this domain governed?"* `repo.url` answers *"where is a given component of this domain implemented?"* A domain is governed in one place but MAY be implemented across several repositories, so the two URLs frequently diverge.

`domain_repo_url` is authoritative in `domain-registry.yml` but MAY also appear in `domain-workstreams.yml` to provide self-sufficient solution-to-domain routing when no authoritative registry is available (see Sections 5.3 item 4 and 5.7.2). When both are present, the registry value is authoritative and any `domain-workstreams.yml` copy MUST match it. The cardinalities below describe `domain_repo_url` in its authoritative registry role.

`platform_repo_url` follows the same precedence: `platform-registry.yml` is
authoritative when present; a copy in `platform-workstreams.yml` supplies
self-sufficient routing when the registry is unavailable and MUST agree when
both values exist.

Cardinalities:

1. **Domain to `domain_repo_url` is 1:1.** `domain_repo_url` is optional (see the governed checklist in Section 9 and the registry schema). Each registry entry that declares `domain_repo_url` has exactly one governance home for that `domain_id`.
2. **Many domains MAY share one `domain_repo_url` (N:1).** Several `domain_id` entries MAY point at the same governance repository (a shared-governance-repo topology, where many domains' `DOMAIN.md`/`AGENTS.md` live in one repository). This is permitted; `domain_repo_url` is not subject to a uniqueness invariant. Each domain still resolves to its own `domain_entrypoint` within that repository.
3. **One domain MAY have many `repo.url` (1:N).** A single `domain-implementations.yml` lists N implementations, each with its own `repo` object, so one domain can target many implementation repositories. The §5.3 example below mixes monorepo and multi-repo implementations in one catalog.
4. **The same `repo.url` MAY repeat across implementations** when their `repo.paths` do not overlap (the monorepo case), or for the narrow exhausted-predecessor succession exception in Section 5.3 item 9. Outside that exception, every `(canonical(repo.url), matched path)` pair maps to exactly one `implementation_id`, where the set `{repo.url} ∪ repo.aliases` participates in the invariant. Distinct canonical URL/alias/path binding sets do not collide.

Note: the `domain-implementations.yml` uniqueness invariants are built from `implementation_id` and the `(canonical(repo.url) ∪ repo.aliases, matched repo.path)` binding. `domain_repo_url` participates in no uniqueness invariant, which is what makes the N:1 shared-governance topology valid.

Platform topology follows the same cardinality without sharing identity with
Domain: each `platform_id` has at most one declared governance home, multiple
Platform identities MAY share a repository through distinct entrypoints, and
one Platform MAY route to many implementation targets. Platform implementation
bindings obey the same non-overlap invariant.

Cross-repo target fields:

Rationale for implementation target metadata:

Some organizations keep a first-party Domain repo as the canonical architecture overlay while adopting third-party or open-source repositories as implementation targets. In that model, repo-only resolution is not sufficient for deterministic agent navigation because the external repository may not implement this convention and may expose multiple plausible entry files. Optional implementation target metadata therefore allows the Domain repo to declare both the exact file an agent should open and, when needed, the revision the architecture was validated against, without requiring any change to the external repository itself.

1. `initiatives.yml` entries MUST include `solution_entrypoint` (for example `SOLUTION.md`) and `solution_git_ref` alongside `solution_repo_url`.
2. When `domain-registry.yml` entries include `domain_repo_url`, they MUST include `domain_git_ref`. Entries with `entry_type: domain` or `both` MUST also include `domain_entrypoint` (for example `DOMAIN.md`). Standards-only entries instead MUST include `standards_provider.entrypoint` and MUST omit `domain_entrypoint`.
   `solution_git_ref` and `domain_git_ref` identify the concrete repository revision used for deterministic routing and entrypoint validation at those boundaries.
3. `domain-workstreams.yml` entries MUST include `domain_id`, `workstream_entrypoint`, and `workstream_git_ref`.
   When the enterprise level exists (i.e., `initiatives.yml` is present), entries MUST also include `initiative_id` to link the workstream to its originating initiative. When no enterprise level exists (two-level topology per Section 12.2), `initiative_id` MAY be omitted.
   `initiative_id`, when present, enables correlation between workstreams and initiatives but does not create a normative routing step; the canonical selector for `domain-workstreams.yml` remains `workstream_id`.
   `domain_id` is the stable target identity, the canonical DA runtime and session identity (see Section 5.7.3), and remains required even when `domain_repo_url` is sufficient for self-sufficient runtime resolution in topologies without an authoritative domain registry. Multiple workstreams from different initiatives MAY reference the same `domain_id`; this many-to-one relationship does not imply multiple DA runtime ownership boundaries.
4. `domain-workstreams.yml` entries MUST include `domain_repo_url` unless the runtime has access to an authoritative `domain-registry.yml` that can resolve `domain_id` to the stable domain repository. In topologies without an authoritative domain registry, `domain_repo_url` in `domain-workstreams.yml` is the self-sufficient repository target for the owning domain. When `domain_repo_url` is omitted under this rule, implementations MUST interpret `workstream_entrypoint` and `workstream_git_ref` relative to the authoritative `domain_repo_url` resolved from `domain-registry.yml`.
5. `workstream_entrypoint` MAY be `null` while the workstream context has not yet been materialized. For any routable workstream status, `workstream_entrypoint` MUST be non-null.
6. `domain-workstreams.yml` entries MAY include `workstream_path` to identify the repo-relative folder that contains the workstream artifacts.
   Entries MAY also include a typed `change_handoff_ref` containing
   `ref_version: v1`, a safe repository-relative `artifact_path`, a full
   commit SHA, and the exact `sha256:` content digest. The referenced
   repository is `domain_repo_url`, or the repository resolved for
   `domain_id` through the authoritative registry. The existing
   `handoff_ref` remains an opaque string/null compatibility field and MUST
   NOT be reinterpreted as this artifact path. The companion remains optional
   in the 1.x catalog line.
7. `domain-implementations.yml` entries MUST include:
   1. `implementation_id`: stable primary key. MUST be unique within the catalog. MUST NOT change even if the underlying repository is renamed, moved, or split.
   2. `status`: lifecycle state from the vocabulary defined in Section 5.4.
8. `domain-implementations.yml` entries MUST include a `repo` object with the following fields:
   1. `repo.url`: canonical VCS repository URL. Optional; when omitted, defaults to the repository that contains the catalog file (monorepo case). When present, MUST be a non-empty, canonicalized URL; null or empty string is a schema validation error (`ERR_INVALID_SCHEMA`).
   2. `repo.paths`: list of glob patterns scoping the implementation within the repository. Optional; when omitted, defaults to `["*"]` (whole repository). When present, MUST be a non-empty list of non-empty glob strings.
   3. `repo.aliases`: list of previous canonical URLs retained during a rename grace window. Optional. Aliases participate in the uniqueness invariant and in repo-first resolution. Implementations SHOULD enforce an alias sunset policy.
   4. `repo.entrypoint`: repo-relative file path to open after resolving the target repository. Optional. When present, MUST be a non-empty path string. Implementations SHOULD provide this field whenever deterministic file-level navigation into the target repository is required, especially for external or third-party repositories that do not follow this convention.
   5. `repo.git_ref`: branch, tag, or commit ref identifying the expected target revision. Optional. When present, MUST be a non-empty string. For external or third-party repositories with mutable default branches, implementations SHOULD prefer a release tag or commit SHA.
9. `domain-implementations.yml` uniqueness invariant: for each entry, every pair `(canonical(repo.url), matched repo.path)` MUST map to exactly one `implementation_id`. `paths: ["*"]` may appear at most once per `repo.url` and MUST NOT coexist with other entries for the same `repo.url`. The set `{repo.url} ∪ repo.aliases` participates in the invariant; no other entry may overlap on any member of that set, except for the following exhausted-predecessor succession case:
   1. The successor and `shared_paths` evidence MUST identify the same exact, normalized, repo-relative literal path. The predecessor binding MAY be that exact path or a terminal ancestor subtree pattern ending in `/**` that deterministically contains it. No other glob or partial-pattern overlap is eligible.
   2. The successor entry MUST directly identify the predecessor and every exact shared path under `metadata.shared_path_succession.predecessors[]`; transitive inference is insufficient for an overlapping pair.
   3. The successor and referenced predecessor catalog entries MUST each declare `metadata.development_authority: completed_and_exhausted` and `metadata.additional_development_authority: false`.
   4. The predecessor evidence MUST repeat those authority values, declare `disposition: immutable_accepted_baseline`, and identify an existing, distinct `implementation_id` in the same catalog and canonical repository identity.
   5. The succession object MUST declare `governing_predicate: no_concurrent_development_authority_overlap`, `no_concurrent_development_authority_overlap: true`, and `future_change_authority: false`.
   6. Succession predecessor references MUST be unique and acyclic. Every overlapping pair MUST have one direct successor-to-predecessor relationship satisfying all of these conditions; missing, contradictory, non-terminal-wildcard, dangling, self-referential, cyclic, or incomplete evidence fails closed.

   This exception records a historical, fully exhausted sequence of immutable accepted baselines. It does not grant present or future Development authority and does not permit concurrent mutation. An active future authority requires a new non-overlapping binding or a separately specified atomic authority-transfer contract; it cannot be inferred from this exception.
10. `domain-implementations.yml` lifecycle fields (optional):
    1. `valid_from`, `valid_to`: ISO 8601 dates bounding the active window.
    2. `replaced_by`: list of `implementation_id` values identifying successor entries (for split, merge, or replacement). Referenced entries MUST exist in the catalog.
11. `domain-implementations.yml` traceability fields (optional, not used for routing):
    1. `workstream_id`: the workstream currently handling changes to this implementation. Transient; MAY be null.
    2. `initiative_id`: originating initiative. When present, MUST be consistent with the corresponding `domain-workstreams.yml` and `initiatives.yml` entries.
    3. `owners`: list of team or individual owners.
    4. `metadata`: free-form extension map for industry- or organisation-specific annotations.

Platform minimum fields mirror the corresponding Domain boundary without
reusing Domain identity:

1. `platform-registry.yml` entries MUST include `platform_id`, `name`, `owner`,
   and `status`. When `platform_repo_url` is present, `platform_entrypoint` and
   `platform_git_ref` are required.
2. `platform-workstreams.yml` entries MUST include `workstream_id`,
   `platform_id`, `workstream_entrypoint`, `workstream_git_ref`, and `status`.
   `initiative_id` is required when `initiatives.yml` is present.
3. A Platform workstream MUST include `platform_repo_url` unless an
   authoritative `platform-registry.yml` is available. When both provide a URL,
   they MUST match.
4. `workstream_entrypoint` MAY be null before materialization but MUST be
   non-null for routable statuses. It identifies the Workstream-specific
   navigation artifact and is independent of `platform_entrypoint`.
5. Optional `change_handoff_ref` has the same immutable reference shape as the
   Domain companion but MUST resolve to `platform-change-handoff.yml` in the
   target Platform repository. Legacy `handoff_ref` remains opaque.
6. `platform-implementations.yml` uses the same `implementation_id`, lifecycle,
   `repo`, traceability, and non-overlapping repository-binding rules as
   `domain-implementations.yml`.
7. A `workstream_id` MUST be unique across the active Domain and Platform
   workstream catalogs in the same Solution context.

#### initiatives.yml

```yaml
spec_name: initiatives
spec_version: "1.0.0"
initiatives:
  - initiative_id: init-example
    solution_repo_url: https://github.com/example/solution-repo
    solution_entrypoint: SOLUTION.md
    solution_git_ref: main
    status: active
```

#### domain-workstreams.yml

```yaml
spec_name: domain-workstreams
spec_version: "1.0.0"
workstreams:
  - workstream_id: ws-init-example-order
    initiative_id: init-example
    domain_id: order
    workstream_entrypoint: inputs/workstreams/ws-init-example-order/WORKSTREAM.md
    workstream_git_ref: feature/ws-init-example-order
    domain_repo_url: https://github.com/example/order-domain-repo
    workstream_path: inputs/workstreams/ws-init-example-order/
    change_handoff_ref:
      ref_version: v1
      artifact_path: inputs/workstreams/ws-init-example-order/domain-change-handoff.yml
      commit_sha: 0123456789abcdef0123456789abcdef01234567
      digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
    status: active
```

#### domain-change-handoff.yml

The optional handoff is owned by Solution Architecture and consumed by the
target Domain Architecture context. It is requested-change content, not a new
change-request identity, OA work-item identity, execution record, gate, or
realization ledger. Its authoritative structure is
[`schemas/domain-change-handoff.schema.json`](schemas/domain-change-handoff.schema.json).

It MUST identify one `workstream_id`, its originating `initiative_id`, one
Domain target, a pinned V2 Solution design artifact, a requested delta using
stable requirement or architecture-element identifiers, and at least one
stable acceptance criterion. `baseline_state: existing` requires a pinned
baseline reference. `baseline_state: not_materialized` prohibits that
reference and requires a non-empty reason. A Platform target uses the separate
`platform-change-handoff` 1.x contract; consumers MUST NOT change
`domain-change-handoff.target.kind` to bypass the ownership boundary.

#### platform-registry.yml

```yaml
spec_name: platform-registry
spec_version: "1.0.0"
platforms:
  - platform_id: integration-messaging
    name: Integration Messaging
    owner: platform-engineering
    platform_repo_url: https://github.com/example/platform-integration
    platform_entrypoint: PLATFORM.md
    platform_git_ref: main
    status: active
```

#### platform-workstreams.yml

```yaml
spec_name: platform-workstreams
spec_version: "1.0.0"
workstreams:
  - workstream_id: ws-init-example-integration-messaging
    initiative_id: init-example
    platform_id: integration-messaging
    workstream_entrypoint: inputs/workstreams/ws-init-example-integration-messaging/WORKSTREAM.md
    workstream_git_ref: feature/ws-init-example-integration-messaging
    platform_repo_url: https://github.com/example/platform-integration
    change_handoff_ref:
      ref_version: v1
      artifact_path: inputs/workstreams/ws-init-example-integration-messaging/platform-change-handoff.yml
      commit_sha: 0123456789abcdef0123456789abcdef01234567
      digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
    status: active
```

#### platform-change-handoff.yml

The optional SA-owned handoff targets exactly one `platform_id` and binds a
pinned Solution design, target baseline state, requested delta, and stable
acceptance criteria. Architecture-element deltas MAY reference `interface_id`
and `connection_id`; doing so does not transfer semantic interface ownership
from the authoritative Domain or component. Runtime progress, deployment
state, gates, incidents, and operability evidence are excluded. Its
authoritative structure is
[`schemas/platform-change-handoff.schema.json`](schemas/platform-change-handoff.schema.json).

#### platform-implementations.yml

```yaml
spec_name: platform-implementations
spec_version: "1.0.0"
implementations:
  - implementation_id: jms-broker
    status: active
    repo:
      url: https://github.com/example/integration-platform
      paths: ["deploy/jms/*"]
      entrypoint: deploy/jms/README.md
      git_ref: main
```

#### domain-implementations.yml

```yaml
spec_name: domain-implementations
spec_version: "1.0.0"
implementations:
  # Monorepo — repo.url omitted (defaults to catalog repo), scoped paths
  - implementation_id: order-api
    status: active
    repo:
      paths: ["src/order-api/*"]

  # Multi-repo — explicit url, multiple paths
  - implementation_id: payments-risk-service
    status: active
    repo:
      url: https://github.com/example/payments-risk
      paths:
        - services/risk/*
        - batch/risk-jobs/*
      entrypoint: services/risk/README.md
      git_ref: main
    # traceability (optional)
    workstream_id: ws-init-example-payments
    owners: [payments-team]

  # Adopted upstream — external repo with deterministic file target
  - implementation_id: identity-keycloak-upstream
    status: active
    repo:
      url: https://github.com/keycloak/keycloak
      paths: ["*"]
      entrypoint: README.md
      git_ref: 26.1.0
    # traceability (optional)
    owners: [identity-architecture]

  # Deprecated — replaced by successors
  - implementation_id: payments-legacy
    status: deprecated
    valid_to: "2026-12-31"
    replaced_by: [payments-risk-service]
    repo:
      url: https://github.com/example/payments-legacy
      aliases:
        - https://github.com/example/old-payments
      paths: ["*"]
```

Monorepo path-scoping example:

```yaml
spec_name: domain-implementations
spec_version: "1.0.0"
implementations:
  - implementation_id: order-api
    status: active
    repo:
      paths: ["apps/order-api/*"]
      entrypoint: apps/order-api/README.md
  - implementation_id: order-worker
    status: active
    repo:
      paths: ["apps/order-worker/*"]
      entrypoint: apps/order-worker/README.md
```

In this pattern, `repo.url` is omitted because both implementations live in the same repository as the catalog. Deterministic routing is preserved by non-overlapping `repo.paths`.

### 5.4 Status Vocabulary (Normative)

Allowed values:

1. `active`
2. `approved`
3. `ready`
4. `in_progress`
5. `paused`
6. `completed`
7. `archived`
8. `deprecated`
9. `inactive`

Semantics:

1. `active`: routable.
2. `approved`: not routable by default; work has been authorized but not yet started.
3. `ready`: not routable by default; work is staged and ready to begin.
4. `in_progress`: routable; work is actively underway.
5. `paused`: non-routable by default; resumable by policy.
6. `completed`: read-only historical.
7. `archived`: historical, usually not in active selector views.
8. `deprecated`: read-only tombstone; never routable for write operations. Resolvers MAY resolve and emit a `deprecated_target` warning. Entries SHOULD include `replaced_by` when successors exist.
9. `inactive`: explicitly removed from routing. Non-routable; resolvers MUST fail closed with `ERR_SELECTOR_NOT_ROUTABLE`. Unlike `archived`, `inactive` entries MAY return to `active`.

Routable by default: `active`, `in_progress`.

Not all statuses apply equally to every catalog. For example, `in_progress` is typical for workstreams and initiatives; `domain-implementations.yml` entries typically use `active`, `deprecated`, and `inactive`.

Implementations MAY extend the routable set to include `approved` and/or `ready` by explicit configuration. Implementations that extend the routable set MUST declare the effective routable statuses in configuration or runtime metadata so that consumers can determine the active routing mask without implementation-specific knowledge.

### 5.5 Routing Policy

1. Fail closed on missing selector ID (`ERR_SELECTOR_MISSING`).
2. Fail closed on ambiguous selector ID (`ERR_SELECTOR_AMBIGUOUS`).
3. Fail closed on non-routable status by default (`ERR_SELECTOR_NOT_ROUTABLE`).
4. Cross-file references that participate in routing or entrypoint navigation MUST resolve against the authoritative artifact set for the current topology when that artifact set is available to the resolver or validator. An unresolved or dangling reference is an invalid convention state and MUST fail closed.
5. At minimum, the following references MUST resolve when the corresponding artifacts are present and available to the resolver or validator:
   1. `domain-workstreams.yml[].initiative_id` -> `initiatives.yml[].initiative_id`
   2. `domain-workstreams.yml[].domain_id` -> `domain-registry.yml[].domain_id`
   3. `platform-workstreams.yml[].initiative_id` -> `initiatives.yml[].initiative_id`
   4. `platform-workstreams.yml[].platform_id` -> `platform-registry.yml[].platform_id`
   5. `solution_entrypoint` / `domain_entrypoint` / `platform_entrypoint` / `workstream_entrypoint` / `repo.entrypoint` -> a real file in the referenced repository/revision when the corresponding entrypoint field is non-null. The applicable revision field is `solution_git_ref`, `domain_git_ref`, `platform_git_ref`, `workstream_git_ref`, or `repo.git_ref` as appropriate.
   6. When `change_handoff_ref` is present, the exact Git bytes at its full
      commit MUST match its digest and the target-specific Domain or Platform
      handoff schema. The handoff `workstream_id`, `initiative_id`, and target ID MUST
      equal the catalog row; acceptance `criterion_id` values MUST be unique.
      Requirement and architecture-element identifiers MUST resolve against
      the pinned Solution context before the handoff authorizes downstream
      work. A validator lacking the referenced repository MAY report the
      verification as unavailable, but a routing runtime MUST fail closed
      before dispatch rather than treat catalog structure as proof of bytes.
6. Implementations MUST NOT fall back to repo-name heuristics, keyword search, or other inferred context.
7. Deprecated targets are read-only discovery targets. A resolver MAY return a deprecated entry for traceability or migration context, but MUST NOT route write operations through it.
8. When a deprecated entry includes `replaced_by`, the resolver SHOULD surface those successor `implementation_id` values as migration hints. These hints do not override the fail-closed requirement for write routing.
9. Redirect behavior is explicit only. Implementations MUST NOT infer replacements unless they are declared in the authoritative catalog.

These error semantics are normative for all routing behavior, regardless of whether the optional machine access contract (Section 5.9) is implemented. How implementations surface these errors (structured error objects, exceptions, log entries) is implementation-defined; the behavioral requirement to fail closed is not.

### 5.6 Selector Uniqueness

1. Each selector field MUST be independently unique within a catalog.
2. When a catalog defines `implementation_id` in `domain-implementations.yml`, each value MUST be unique within that catalog.
3. `implementation_id` values in `platform-implementations.yml` MUST likewise
   be unique within that catalog.
4. `workstream_id` MUST be unique across Domain and Platform workstream
   catalogs in one Solution context so the selector identifies exactly one
   target kind.
5. Implementations MUST fail closed on duplicate selector values.

### 5.7 Durable-Owner Runtime Identity and Workstream Semantics

#### 5.7.1 Domain-Workstream Relationship

1. A workstream is a solution-scoped inbound demand unit against a domain. It carries handoff context for a specific initiative or change stream, but it does not define a distinct Domain Architecture ownership boundary.
2. `workstream_id` remains the canonical selector for `domain-workstreams.yml` and identifies the inbound Solution Architecture to Domain Architecture handoff.
3. `domain_id` identifies the stable owning domain target for the workstream and is required even when `domain_repo_url` is sufficient for self-sufficient runtime resolution in topologies without an authoritative domain registry.
4. Multiple `workstream_id` values from different initiatives MAY reference the same `domain_id`.
5. This many-to-one relationship does not imply multiple Domain Architecture runtime ownership boundaries. Workstreams are inbound demand units; domain ownership remains anchored on `domain_id`.

#### 5.7.2 `domain_repo_url` Semantics at the Solution-Domain Boundary

1. `domain_repo_url` identifies the repository location of the owning domain target for the workstream.
2. `domain_repo_url` in `domain-workstreams.yml` does not imply a unique Domain Architecture runtime or session per workstream; it identifies the shared domain-owned repository target.
3. When authoritative `domain-registry.yml` is absent, `domain_repo_url` in `domain-workstreams.yml` provides self-sufficient runtime resolution for the Solution to Domain boundary.
4. When authoritative `domain-registry.yml` is present, `domain_repo_url` in `domain-workstreams.yml` MAY be omitted. If it is present, it is redundant and MUST match the authoritative registry value for the same `domain_id`.

#### 5.7.3 DA Runtime Identity

1. Domain Architecture runtime ownership is domain-scoped.
2. The canonical runtime and session identity for a Domain Architecture owner is `domain_id`.
3. A runtime MAY accept a `workstream_id` handoff as input, but it MUST map that handoff to the owning `domain_id` before establishing or reusing long-lived Domain Architecture session continuity.
4. Implementations SHOULD preserve the originating `workstream_id` as inbound context associated with the domain-scoped session.

#### 5.7.4 Validation Stages

1. Implementations MAY perform an initial planning or discovery validation using handoff-visible catalogs or derived reports.
2. Planning or discovery validation is not authoritative for final Domain Architecture target resolution.
3. Final startup validation MUST resolve the authoritative domain target from `domain-registry.yml` when that registry is present in the operating model.
4. If planning validation and authoritative startup validation disagree, implementations MUST fail closed at startup.

#### 5.7.5 Runtime Metadata

1. Implementations SHOULD avoid overloaded generic runtime metadata fields such as `repo_url` on domain-scoped Domain Architecture rows unless their meaning is explicitly documented.
2. If runtime metadata is derived from `domain-workstreams.yml[].domain_repo_url`, it MUST be interpreted as the domain-owned repository target for that `domain_id`, not as a workstream-scoped runtime identity.
3. `domain_repo_url` remains the authoritative domain-owned runtime target when Domain Architecture runtime identity is domain-scoped.

#### 5.7.6 Platform Workstream and Ownership Semantics

1. Platform is a durable architecture ownership boundary parallel to Domain
   downstream of Solution Architecture; it is not an implementation role under
   Domain.
2. `platform_id` is the stable Platform authority identity. Repository URL,
   team name, branch, path, and runtime-session identity do not replace it.
3. A Platform workstream carries one Initiative's demand to exactly one
   `platform_id`. Multiple Initiatives MAY target the same Platform over time;
   workstreams do not create new Platform ownership boundaries or runtimes.
4. `platform_repo_url` identifies the governance home. The Enterprise registry
   is authoritative when present; the workstream copy supplies self-sufficient
   routing otherwise and MUST agree when both exist.
5. `workstream_entrypoint` identifies Workstream-specific navigation at
   `workstream_git_ref`; `platform_entrypoint` identifies `PLATFORM.md` at
   `platform_git_ref`. Consumers MUST NOT require their paths or refs to match.
6. Platform owns operational integration architecture and `connection_id`
   realization. The providing Domain or component retains semantic ownership
   of the referenced `interface_id` contract.
7. Platform-owned Git artifacts record the durable design baseline and
   navigation to operational evidence; routing catalogs MUST NOT become runtime
   deployment, telemetry, or incident state stores.

### 5.8 Governed Standards-Provider Routing

`domain-registry.yml` version 2.x MAY register governed standards providers
without treating standards-only repositories as DA bounded contexts.

#### 5.8.1 Registry subtype and provider contract

1. Every 2.x row MUST declare `entry_type: domain`,
   `standards_provider`, or `both`.
2. Workstreams MAY target only `domain` or `both` rows. Standards resolution
   MAY select only `standards_provider` or `both` rows whose status is
   `active`; `in_progress` is not routable for standards.
3. A provider MUST declare `domain_repo_url`, `domain_git_ref`, and a
   `standards_provider` object containing repository-relative `entrypoint` and
   `pattern_index_ref` paths. `enterprise_default` is optional and defaults to
   `false`. At most one active provider MAY be the enterprise default.
4. A standards-only row MUST omit `domain_entrypoint`. A `both` row MUST also
   satisfy the complete bounded-domain entrypoint contract.
5. Provider repositories MUST contain a root `AGENTS.md`. The standards
   entrypoint is a navigation document and MUST identify purpose, owner,
   default pattern index, publication policy, approved alternate-index
   behavior, resolution-receipt behavior, and escalation. `AGENTS.md` remains
   the repository instruction authority.

#### 5.8.2 Initiative selection and precedence

`initiatives` 1.1.x rows MAY declare `standards_domain_id` and an optional
repository-relative `pattern_index_ref`.

1. When governed work is initiative-bound, the caller MUST supply that
   initiative context and MUST NOT suppress or replace it.
2. Under initiative context, an explicit runtime provider or index override
   MUST be rejected. The initiative's provider wins; if absent, the single
   active enterprise default is used. The initiative's index wins; if absent,
   the selected provider's default index is used.
3. Without initiative context, an explicit provider MAY be selected. An
   explicit index is permitted only together with that explicit provider.
4. Without either initiative or explicit-provider context, the single active
   enterprise default is selected.
5. Missing, ambiguous, inactive, unsafe, or incompatible selections fail
   closed.

#### 5.8.3 Pattern index and resolution receipt

The selected pattern index MUST conform to `pattern-index` 1.x. It contains
`spec_name`, `spec_version`, and a `patterns` array whose entries have unique
`pattern_id`, repository-relative `path`, and non-empty `title`. Consumers MUST
reject unknown major versions, unsafe paths, missing referenced documents, and
invalid indexes with `ERR_PATTERN_INDEX_INVALID`.

A successful resolver MUST resolve `domain_git_ref` to an immutable commit and
return a `standards-resolution-receipt` 1.x value containing:
`initiative_context`, `selection_source`, `index_selection_source`, `standards_domain_id`,
`domain_repo_url`, `standards_entrypoint`, effective `pattern_index_ref`,
`resolved_commit_sha`, and `resolved_at`. It MUST also contain `initiative_id`
whenever `initiative_context` is `true`, including enterprise-default fallback,
and MUST omit it when `initiative_context` is `false`.
The resolver owns receipt construction; durable persistence and later content
attestation are consumer concerns.

#### 5.8.4 Generation and migration

When `initiatives.yml` is generated from a richer portfolio source, every
supported generator MUST preserve `standards_domain_id` and
`pattern_index_ref`. The reference generator is
[`generate_initiatives_selector.py`](skills/ea-convention/scripts/generate_initiatives_selector.py).

To migrate `domain-registry` 1.x to 2.0, change the header to `2.0.0`, add
`entry_type: domain` to every existing row, validate all workstream targets,
then add provider rows only after consumers support 2.x. A 1.x consumer MUST
fail closed on 2.x. A 2.x consumer MAY read 1.x as domain-only migration input,
but MUST NOT resolve standards from it.

Coordinated initial versions are `domain-registry` 2.0.0, `initiatives` 1.1.0,
`pattern-index` 1.0.0, and `standards-resolution-receipt` 1.0.0. Static
validators enforce catalog state; runtime resolvers enforce initiative
authority, Git resolution, and receipt generation. Unknown majors fail closed.

### 5.9 Optional Machine Access Contract

Implementations MAY expose machine access surfaces over canonical routing catalogs.

This section defines query semantics only. Transport, invocation syntax, authentication, programming language, and deployment model are implementation-defined.

Contract rules:

1. Required operations:
   1. `resolve`: return a single entry by canonical selector type and selector value.
   2. `list`: return entries for a catalog, optionally filtered by exact-match status.
   3. `validate`: report catalog integrity against the minimum checks in Section 7.
2. Input contract:
   1. `resolve` inputs MUST include a canonical selector type and selector value.
   2. `list` inputs MAY include a catalog identifier and exact-match status filter.
   3. Implementations MUST NOT require fuzzy search, keyword search, or inferred selector aliases for core resolution behavior.
3. Output contract:
   1. `resolve` responses MUST include the canonical fields required for that catalog type under Section 5.3.
   2. `list` responses MUST preserve canonical entry semantics for every returned entry.
   3. Implementations MAY add metadata or extension fields if canonical fields remain present and unmodified.
4. Error contract:
   1. Structured errors MUST include an `error_code`.
   2. Implementations MUST support at least `ERR_SELECTOR_MISSING`, `ERR_SELECTOR_AMBIGUOUS`, and `ERR_SELECTOR_NOT_ROUTABLE`.
   3. Implementations MAY also emit other error codes from Section 11 when applicable.
5. Conflict rule:
   1. Canonical YAML remains authoritative.
   2. Implementations MUST NOT return results whose canonical semantics contradict the authoritative YAML content.
6. Freshness rule:
   1. Implementations MUST either return results consistent with the current authoritative YAML revision or explicitly declare the revision or staleness boundary represented by the response.

Companion guidance and example realization patterns belong in `reference/machine-access-contract.md`.

## 6. Compatibility and Alias Policy

Canonical keys:

1. `workstreams[]` + `workstream_id`
2. `implementations[]` + `implementation_id`

Migration policy:

1. Writers MUST emit canonical keys.
2. Readers SHOULD enforce canonical keys for deterministic behavior.
3. Legacy aliases are out of scope for this draft baseline.

Header contract lineage:

1. The `spec_name` + `spec_version` header contract in Section 5.2 is the first published header contract for the canonical catalogs. `spec_version: "1.0.0"` is its initial version.
2. Draft artifacts that carried a bare `version` header predate this contract. They are pre-contract artifacts, not a supported form of the 1.x line, and MUST be migrated to `spec_name` + `spec_version`. Because no earlier `MAJOR` line ever accepted bare `version` as a published contract, this migration is not a `MAJOR` increment under the Section 5.2 version rules.
3. `spec_name: multi-scale-routing` remains a deprecated read-side alias for `domain-implementations` during the 1.x line. Writers MUST emit the canonical `spec_name`.

## 7. Validation Requirements

Validators for this convention MUST check:

1. structural schema and required-field conformance using the authoritative schemas under `schemas/`
2. topology-dependent conditional conformance from Sections 5.3 and 9 that depends on the surrounding artifact set (for example when `initiative_id`, `domain_repo_url`, or `platform_repo_url` is required)
3. selector uniqueness (see Section 5.6)
4. cross-file reference integrity for all normative references in Section 5.5
5. status-policy compliance
6. catalog version compatibility against Section 5.2
7. when an accessible `change_handoff_ref` is present, exact Git-byte digest,
   handoff schema, catalog agreement, and acceptance-criterion identity
8. every `metadata.shared_path_succession.predecessors[]` reference and its
   exact-path, repository-identity, exhausted-authority, immutability,
   no-concurrency, no-future-authority, uniqueness, and acyclicity evidence

When the referenced repository or revision is accessible to the validator, it SHOULD also check:

1. referenced repository URLs are reachable with validator identity (or provider API equivalent)
2. referenced entrypoint paths exist in the target repository/revision declared by `solution_git_ref`, `domain_git_ref`, `platform_git_ref`, `workstream_git_ref`, or `repo.git_ref` as applicable
3. referenced `change_handoff_ref` bytes exist at the declared immutable
   commit; a routing runtime MUST perform this check before dispatch even when
   an offline catalog validator could not access the remote repository

Companion operational guidance, including CI realization patterns and observability practices, is maintained in `reference/operational-guidance.md`.

## 8. Ownership Model

| Artifact | Recommended owner | Primary purpose |
|---|---|---|
| `AGENTS.md` | repository owners | repo-local agent behavior contract |
| `ENTERPRISE.md` | EA | enterprise context entrypoint |
| Application inventory (optional) | EA | Track applications until every responsibility has an accepted Domain or Platform owner. |
| `SOLUTION.md` | SA | solution context entrypoint |
| `DOMAIN.md` | DA | domain context entrypoint |
| `PLATFORM.md` | Platform Architecture / Platform Engineering / SRE | durable Platform and operational integration context entrypoint |
| `initiatives.yml` | EA/PMO | enterprise->solution routing |
| `domain-workstreams.yml` | SA | solution->domain routing |
| `domain-change-handoff.yml` | SA | portable requested-change contract for one Domain-targeted Workstream |
| `domain-implementations.yml` | DA | domain->implementation routing |
| `platform-registry.yml` | EA / Platform governance | stable `platform_id` to Platform governance-home routing |
| `platform-workstreams.yml` | SA | solution->Platform routing |
| `platform-change-handoff.yml` | SA | portable requested-change contract for one Platform-targeted Workstream |
| `platform-implementations.yml` | Platform Architecture / Platform Engineering / SRE | Platform->implementation routing |
| implementation repo local artifacts | Dev / implementation owner | implementation execution within Domain- or Platform-defined target scope |
| governance state artifact | governance + level owners | stage gates and progress |

Override rule:

1. If roles are collapsed in one team/repository, ownership MUST be explicitly declared in the relevant entrypoint.

## 9. Conformance Profiles

Routed adoption means deterministic selector-based resolution at each architecture boundary that exists in the operating model.

### Core Profile

Checklist:

1. `AGENTS.md` plus the applicable level entrypoints exist for the levels in scope.
2. A deterministic bootstrap discovery mechanism exists for the topmost level present in the organization.
3. `initiatives.yml` exists when both enterprise and solution levels exist.
4. `domain-workstreams.yml` exists when both solution and domain levels exist.
5. `domain-implementations.yml` exists when selector-driven domain-to-implementation routing is in scope.
6. `platform-workstreams.yml` exists when both Solution and Platform levels
   exist.
7. `platform-implementations.yml` exists when selector-driven
   Platform-to-implementation routing is in scope.

A two-level organization (for example Solution + Domain only) satisfies the Core profile with `domain-workstreams.yml` for solution->domain workstream routing. It requires `domain-implementations.yml` only when selector-driven domain->implementation routing is in scope. Catalogs for absent boundaries are not required.

Core profile resolution rule:

1. `domain-workstreams.yml` MUST be self-sufficient for runtime resolution when no authoritative `domain-registry.yml` is available.
2. In that case, each workstream entry MUST include `domain_repo_url`.
3. When an authoritative `domain-registry.yml` is available at runtime, `domain_repo_url` MAY be omitted and `domain_id` is resolved through the registry.
4. Platform routing follows the same rule using `platform-workstreams.yml`,
   `platform_repo_url`, `platform_id`, and `platform-registry.yml`.

### Governed Profile

Checklist:

1. Core profile requirements are satisfied.
2. A domain governance registry exists, for example `domain-registry.yml`.
3. When a domain registry entry includes `domain_repo_url`, it also includes `domain_entrypoint` and `domain_git_ref`.
4. When governed Platform routing is present, `platform-registry.yml` exists
   and each repository-backed row includes `platform_entrypoint` and
   `platform_git_ref`.
5. A solution scope or index manifest exists, for example `solution-index.yml`.
6. A governance state artifact exists with minimum fields `spec_name`, `spec_version`, and `layers`.

Governance layer status values are separate from the routing status vocabulary in Section 5.4. Allowed governance layer statuses: `not_started`, `in_progress`, `proposed`, `approved`, `blocked`, `rejected`.

Minimal example:

```yaml
spec_name: governance-state
spec_version: "1.0.0"
layers:
  requirements:
    status: approved
    approved_by: product-owner
    approved_at: "2026-02-28T10:00:00Z"
  solution_architecture:
    status: in_progress
  domain_architecture:
    status: not_started
  platform_architecture:
    status: not_started
```

## 10. Conflict Resolution and Precedence

Precedence by concern:

1. Agent behavior/security constraints: `AGENTS.md` wins.
2. Routing and target resolution: routing catalogs win.
3. Narrative/context descriptions: level entrypoint (`ENTERPRISE.md`/`SOLUTION.md`/`DOMAIN.md`/`PLATFORM.md`) wins.

If two artifacts conflict within the same concern domain:

1. Runtime MUST fail closed.
2. Runtime MUST emit a structured conflict error event.

## 11. Error Codes

Implementations that surface structured routing or validation failures MUST support the following error codes when applicable:

1. `ERR_SELECTOR_MISSING`
2. `ERR_SELECTOR_AMBIGUOUS`
3. `ERR_SELECTOR_NOT_ROUTABLE`
4. `ERR_TARGET_UNREACHABLE`
5. `ERR_ACCESS_DENIED`
6. `ERR_PARENT_LINK_MISSING`
7. `ERR_CONFLICT`
8. `ERR_INVALID_SCHEMA`: catalog entry has structural errors (for example null or empty `repo.url` when the key is present, empty `repo.paths` list).
9. `ERR_OVERLAPPING_PATHS`: two or more Domain or Platform implementation entries produce overlapping `(repo.url, repo.path)` bindings, violating the uniqueness invariant.
10. `ERR_NO_CONTEXT`: no catalogs are loaded in the resolver's active context (repo-first cold-start with no architecture-owner repo open).
11. `ERR_REFERENCE_UNRESOLVED`: a normative intra-repository or cross-repository reference does not resolve to an existing selector target or file.
12. `ERR_WORKSTREAM_TARGET_NOT_DOMAIN`: a workstream targets a standards-only registry entry.
13. `ERR_STANDARDS_DOMAIN_NOT_FOUND`: the selected provider ID has no registry row.
14. `ERR_STANDARDS_DOMAIN_NOT_ELIGIBLE`: the selected row is not an active standards provider.
15. `ERR_STANDARDS_DEFAULT_AMBIGUOUS`: more than one active enterprise default exists.
16. `ERR_STANDARDS_ENTRYPOINT_INVALID`: the standards entrypoint is missing, unsafe, or violates its navigation contract.
17. `ERR_STANDARDS_INSTRUCTIONS_MISSING`: the provider repository lacks root `AGENTS.md`.
18. `ERR_STANDARDS_OVERRIDE_NOT_AUTHORIZED`: a runtime override was supplied under initiative context.
19. `ERR_STANDARDS_INITIATIVE_CONTEXT_REQUIRED`: governed work is initiative-bound but the resolver invocation omitted or changed that context.
20. `ERR_PATTERN_INDEX_MISSING`: no effective pattern index resolves.
21. `ERR_PATTERN_INDEX_INVALID`: the effective index or a referenced document is unsafe, missing, unsupported, or malformed.
22. `ERR_VERSION_UNSUPPORTED`: a required artifact uses an unsupported major or an extension field before its defining minor version.
23. `ERR_PLATFORM_NOT_FOUND`: a Platform selector has no matching row in the authoritative `platform-registry.yml`.
24. `ERR_SUCCESSION_INVALID`: an exhausted-predecessor shared-path succession declaration is dangling, cyclic, self-referential, uses an ineligible wildcard, is path-inexact or repository-inconsistent, or lacks the required fail-closed authority evidence.

Companion observability guidance, including suggested failure record fields and logging patterns, is maintained in `reference/operational-guidance.md`.

## 12. Partial Adoption Patterns

### 12.1 Single-Level Repository

1. Use `AGENTS.md` plus one level entrypoint.
2. Routing catalogs are optional.

### 12.2 Two-Level (Solution + Domain)

1. Use `SOLUTION.md` and `DOMAIN.md`.
2. Use routing catalogs only for boundaries that exist.
3. `ENTERPRISE.md` and `initiatives.yml` are optional.
4. In this topology, `DOMAIN.md` does not need a `SOLUTION.md` parent link. Solution-to-domain relationships remain many-to-many and are discovered from `domain-workstreams.yml` or equivalent handoff artifacts.

### 12.3 Three-Level (Enterprise + Solution + Domain)

1. Use full Layer A + Layer B for deterministic per-boundary routing at all three level boundaries.
2. If the operating model also has Platform ownership, add the parallel
   `platform-registry.yml` and `platform-workstreams.yml` route rather than
   treating Platform as a Domain.

### 12.4 Two-Level (Solution + Platform)

1. Use `SOLUTION.md` and `PLATFORM.md`.
2. Use `platform-workstreams.yml` for Solution-to-Platform demand routing.
3. `ENTERPRISE.md`, `initiatives.yml`, and `platform-registry.yml` are optional.
4. Without the registry, each workstream must carry `platform_repo_url`.

## 13. Discovery and Traversal

Top-down per-boundary routing sequence (each step requires the caller to possess the selector for that boundary):

1. `initiative_id` -> `initiatives.yml` -> solution repository + `solution_entrypoint` + `solution_git_ref`
2. `workstream_id` -> `domain-workstreams.yml` -> `domain_id` + `workstream_entrypoint` + `workstream_git_ref`
3. Repository resolution for a workstream handoff and DA startup:
   1. self-sufficient target resolution: use `domain_repo_url` when present in `domain-workstreams.yml`
   2. authoritative target resolution fallback: when `domain_repo_url` is omitted and authoritative `domain-registry.yml` is present, resolve `domain_id` -> `domain_repo_url` and interpret `workstream_entrypoint` + `workstream_git_ref` there
   3. when both are available, `domain-registry.yml` remains authoritative and any duplicated `domain_repo_url` in `domain-workstreams.yml` MUST match it
4. `implementation_id` -> `domain-implementations.yml` -> repo location + optional `repo.entrypoint` + optional `repo.git_ref` (when selector-driven domain->implementation routing boundary exists)

Parallel Platform sequence:

1. `workstream_id` -> `platform-workstreams.yml` -> `platform_id` +
   `workstream_entrypoint` + `workstream_git_ref`.
2. Resolve `platform_repo_url` from the workstream or authoritative
   `platform-registry.yml`; if both exist they MUST match.
3. Open the Workstream navigation independently from `PLATFORM.md`, then
   re-anchor on the target repository's `AGENTS.md` and `PLATFORM.md`.
4. `implementation_id` -> `platform-implementations.yml` -> implementation
   repository, path, and optional entrypoint/ref.

Context mapping patterns:

1. Anti-corruption layer: when one domain consumes another through translation, the translating boundary SHOULD be declared in domain-owned artifacts rather than inferred from code structure.
2. Published language: when a domain exposes shared event, API, or schema vocabulary, agents SHOULD consume that published contract rather than reverse-engineer private implementation types.
3. Shared kernel: when two domains intentionally share a narrow model, the shared surface MUST be explicitly identified so agents do not widen the coupling implicitly.
4. Customer/supplier: when one domain depends on another's roadmap or contract, the dependency SHOULD be represented by authoritative upstream references and not by direct editing across repositories.

AI-first usage:

1. Tool-capable agents SHOULD start with `AGENTS.md`, then open the applicable level entrypoint, then use the canonical selector catalog for the next boundary.
2. For cross-level work, prompts and automation SHOULD name selectors and expected routing steps explicitly, for example: `Resolve initiative init-bss-modernization through initiatives.yml, then open the target SOLUTION.md.`
3. Domain-scoped execution SHOULD begin from `DOMAIN.md` and `domain-implementations.yml`, not from monorepo-wide search or guessed repository ownership.
4. Platform-scoped execution SHOULD begin from `PLATFORM.md` and
   `platform-implementations.yml`; SRE-facing navigation SHOULD use
   `platform_id` and `connection_id`, not Initiative or Domain names.
5. This pattern reduces context-window waste because the agent opens the smallest authoritative artifact set needed for the current boundary instead of searching across unrelated repositories.
6. After crossing into a target implementation repository, the agent MUST re-anchor on that repository's local `AGENTS.md` before taking implementation-local actions.

Developer traversal semantics:

1. `dev` startup is anchored at the selecting architecture authority:
   `AGENTS.md` -> `DOMAIN.md` -> `domain-implementations.yml`, or `AGENTS.md`
   -> `PLATFORM.md` -> `platform-implementations.yml`, then the target
   implementation repository and optional `repo.entrypoint`/`repo.git_ref`.
2. After the target implementation repository is opened, that repository's local `AGENTS.md` becomes the active repo-local behavior contract.
3. `dev` MAY read additional owner-linked design artifacts before or during
   implementation. SA artifacts are in scope only when explicitly linked or
   delegated through the authoritative Domain or Platform context.
4. If the implementation repository lacks sufficient architecture context, the
   resolver SHOULD return to the selecting `DOMAIN.md` or `PLATFORM.md` and its
   associated artifacts rather than infer intent from names or code structure.
5. Reverse traversal is for traceability, context recovery, and escalation; it
   does not grant write authority into upstream architecture artifacts.

Bottom-up discovery:

1. Domain agent reads `DOMAIN.md` upstream link to `ENTERPRISE.md` when the enterprise level exists.
2. If the enterprise level is absent, `DOMAIN.md` MAY have `Parent: Not applicable`; solution associations are still recovered from `domain-workstreams.yml` or equivalent handoff artifacts rather than Markdown parent links.
3. Solution agent reads `SOLUTION.md` parent link to `ENTERPRISE.md` when the enterprise level exists.
4. Agents MAY use shared IDs (`initiative_id`, `workstream_id`, `domain_id`) for partial lineage reconstruction when those IDs are present in catalog entries. End-to-end lineage from implementation artifact to business initiative is not guaranteed by the core catalog minimum fields (see Section 5.3).
5. Platform agents use the equivalent `platform_id`, `workstream_id`,
   `interface_id`, and `connection_id` references. Integration relationships do
   not create Markdown ancestry between Domain and Platform repositories.

## 14. Compatibility with agents.md

This proposal is additive:

1. `AGENTS.md` remains the base standard and is not replaced.
2. `ENTERPRISE.md`/`SOLUTION.md`/`DOMAIN.md` extend navigation for multi-scale repositories.
3. Routing catalogs are optional outside routed profiles.
4. Claude Code compatibility is achieved through `CLAUDE.md` bridging into this convention's repository flow; this proposal does not assume native Claude Code support for `AGENTS.md`.

Reference implementation layout, operational mapping patterns, agent context guidance, and adoption notes are maintained in companion documents under `reference/`.

## Appendix A. Canonical Schemas

| Schema file | `$id` | Purpose |
|---|---|---|
| [schemas/initiatives.schema.json](schemas/initiatives.schema.json) | `https://example.com/enterprise.md/schemas/initiatives.schema.json` | Structural validation for enterprise-to-solution routing catalogs |
| [schemas/domain-workstreams.schema.json](schemas/domain-workstreams.schema.json) | `https://example.com/enterprise.md/schemas/domain-workstreams.schema.json` | Structural validation for solution-to-domain workstream routing catalogs |
| [schemas/domain-change-handoff.schema.json](schemas/domain-change-handoff.schema.json) | `https://example.com/enterprise.md/schemas/domain-change-handoff.schema.json` | Portable immutable Solution-to-Domain requested-change contract |
| [schemas/domain-implementations.schema.json](schemas/domain-implementations.schema.json) | `https://example.com/enterprise.md/schemas/domain-implementations.schema.json` | Structural validation for domain-to-implementation routing catalogs |
| [schemas/domain-registry.schema.json](schemas/domain-registry.schema.json) | `https://example.com/enterprise.md/schemas/domain-registry.schema.json` | Structural validation for governed-profile domain registries |
| [schemas/platform-registry.schema.json](schemas/platform-registry.schema.json) | `https://example.com/enterprise.md/schemas/platform-registry.schema.json` | Structural validation for governed Platform registries |
| [schemas/platform-workstreams.schema.json](schemas/platform-workstreams.schema.json) | `https://example.com/enterprise.md/schemas/platform-workstreams.schema.json` | Structural validation for Solution-to-Platform workstream routing |
| [schemas/platform-change-handoff.schema.json](schemas/platform-change-handoff.schema.json) | `https://example.com/enterprise.md/schemas/platform-change-handoff.schema.json` | Portable immutable Solution-to-Platform requested-change contract |
| [schemas/platform-implementations.schema.json](schemas/platform-implementations.schema.json) | `https://example.com/enterprise.md/schemas/platform-implementations.schema.json` | Structural validation for Platform-to-implementation routing |
| [schemas/solution-index.schema.json](schemas/solution-index.schema.json) | `https://example.com/enterprise.md/schemas/solution-index.schema.json` | Structural validation for governed-profile solution manifests |
| [schemas/initiative-pipeline.schema.json](schemas/initiative-pipeline.schema.json) | `https://example.com/enterprise.md/schemas/initiative-pipeline.schema.json` | Portfolio source contract for generated initiative selectors |
| [schemas/pattern-index.schema.json](schemas/pattern-index.schema.json) | `https://example.com/enterprise.md/schemas/pattern-index.schema.json` | Minimum interoperable standards pattern index |
| [schemas/standards-resolution-receipt.schema.json](schemas/standards-resolution-receipt.schema.json) | `https://example.com/enterprise.md/schemas/standards-resolution-receipt.schema.json` | Standards resolution provenance receipt |

The repository also contains [schemas/domain-roadmap.schema.json](schemas/domain-roadmap.schema.json) with `$id` `https://example.com/enterprise.md/schemas/domain-roadmap.schema.json`. It is intentionally excluded from the canonical table above because `domain-roadmap.yml` is a proposed extension, not part of the normative catalog set in this specification draft.
