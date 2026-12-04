# Proposal: Enterprise application inventory

**Status** — Applied to the draft convention

**Scope** — Layer A enterprise discovery

**Decision** — Adopt an optional, EA-maintained application inventory discoverable from `ENTERPRISE.md`. The [canonical rule is in §3.2](../enterprise_repo_convention.md#32-entrypoint-rules).

## Why it belongs at Enterprise level

An assessment can identify a live application, its operator, and its consumers before anyone has agreed which Domains own its responsibilities. A legacy application can also span several future Domains. Teams need a stable place to find that application while ownership decisions are open.

EA maintains the enterprise view and links to the assessment or system of record. An application operator can confirm who runs the system today. The people accountable for Domain decisions confirm which responsibilities a Domain has accepted. These are distinct facts and may become known at different times.

## Proposed specification changes

1. [§3.2 Entrypoint Rules](../enterprise_repo_convention.md#32-entrypoint-rules) defines when to link the view, which applications belong in it, and how its use differs from delivery routing.

2. Add an inventory row to [§8 Ownership Model](../enterprise_repo_convention.md#8-ownership-model). The recommended owner is EA. The purpose is tracking outstanding ownership decisions, including partial assignments.

3. Add an optional navigation example to [§3.5 Minimal Entrypoint Examples](../enterprise_repo_convention.md#35-minimal-entrypoint-examples) and the EA starter files. Use a filtered view of the authoritative inventory where available. For an enterprise starting from scratch, suggest `architecture/enterprise/application-inventory.md` as a reference path. The file name, format, and storage location are adopter choices.

The proposal applies to entrypoint-only adoption and both routed profiles. An enterprise can omit the inventory under every profile. Domain and Platform registration and implementation routing continue to use the existing Layer B contracts.

## Starter inventory and worked example

The following is a proposed Markdown starter with one illustrative row. An assessment, source repository, service catalog, or other authoritative record can supply the evidence link. Record unknowns explicitly so an owner can fill them in later.

| Application | What it does today | Current operator | Confirmed architecture ownership | Evidence and related decisions |
| --- | --- | --- | --- | --- |
| Legacy Profile Service | Serves profile lookups for live sessions and processes device provisioning requests. | Operator pending confirmation | Unresolved | Profile-service assessment, application responsibilities section. |

The assessment may propose moving live-session lookup into a runtime Domain and device provisioning into a resource-management Domain. Keep one application row during this transition. Link the Solution design for proposed allocations and cutover criteria. When an owner accepts one responsibility, record that responsibility, its Domain or Platform, and its decision reference. Other responsibilities can remain unresolved. Remove the application from the view once the final responsibility has an accepted owner. Record the cutover separately when it occurs. A Domain accepting a future responsibility and a team operating the legacy application today can both be true.

The starter can accommodate several confirmed owners by naming each owner's responsibility. A machine selector, Git repository, named operator, or approved transformation initiative is unnecessary for initial discovery.

## Adoption and acceptance

The [EA entrypoint template](../skills/ea-convention/templates/ENTERPRISE.md.template), [EA starter pack](../packs/ea/ENTERPRISE.md), and [brownfield adoption guide](../reference/brownfield-adoption.md) support the convention. The [inventory template](../skills/ea-convention/templates/application-inventory.md.template) is opt-in. Scaffolding emits a visible link only when an inventory target exists. An enterprise with an existing system inventory can link directly to its unresolved-ownership view.

Review the change against three cases:

- A single-level enterprise with no inventory can still adopt Layer A.
- An enterprise can navigate from its entrypoint to one legacy application with an unknown operator, an unresolved Domain, and no known source repository.
- A single legacy application can reference one accepted responsibility and one proposed responsibility. Neither entry produces a route. Delivery requires an explicit binding in the applicable routing catalog.

Publication follows the project's [governance process](../GOVERNANCE.md).
