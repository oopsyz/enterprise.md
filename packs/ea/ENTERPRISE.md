# ENTERPRISE

EA portfolio repo entrypoint. Routes initiatives to solution repos via the Git-first decomposition cascade.

## Read First

1. This file - enterprise context and navigation
<!-- When an enterprise assessment exists, add a visible link here to its
     overview in the assessment repository or to its local entrypoint. -->
<!-- When available, link here to applications with unresolved Domain or Platform ownership. -->

## Parent

Not applicable

## Critical File Contract

- Keep required section headings from this template.
- Do not rename or delete required sections.
- Keep this file concise: identity, routing semantics, and links.
- Put detailed/mutable operational values in canonical artifacts and link them here.
- If a required section has no content, keep it and write `Not applicable`.

## Knowledge Store Layout

```text
ENTERPRISE.md                             <- you are here
AGENTS.md                                 <- repo-specific agent instructions
VISION.md                                 <- (optional) EA direction and guardrails
ROADMAP.md                                <- (optional) cross-solution roadmap
architecture/
|-- portfolio/
|   |-- initiative-pipeline.yml           <- portfolio source of truth
|   `-- initiatives.yml                   <- selector catalog (INITIATIVE_ID routing)
`-- enterprise/
    |-- domain-registry.yml               <- domain governance registry
    |-- target-architecture.md            <- (optional)
    |-- capability-map.yml                <- (optional)
    |-- portfolio-assessment.yml          <- (optional)
    `-- governance.yml                    <- (optional)
```

## Canonical Artifacts

- `architecture/portfolio/initiatives.yml` (runtime routing selector)
- `architecture/enterprise/domain-registry.yml` (enterprise domain governance)

## Routing

`INITIATIVE_ID` -> `architecture/portfolio/initiatives.yml` -> `solution_repo_url` + `solution_entrypoint` + `solution_git_ref`

## Policy

- Default routing allows `active` and `in_progress`; use active-only routing only when explicitly configured.
- Resolve solution targets from `architecture/portfolio/initiatives.yml` (canonical routing source).
