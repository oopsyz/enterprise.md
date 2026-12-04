# Enterprise navigation eval

Use this eval to check whether a fresh reader can find the right destination from an enterprise entrypoint and recognize where an incomplete route stops. A convention validator checks the catalog structure and references. The eval observes a reader choosing links to answer a question. It is an adoption practice, independent of conformance profile.

## On every new enterprise

1. After scaffolding, copy [the startup case](new-enterprise.yml) into the EA repository at `evals/navigation/startup.yml`. Start at that enterprise's actual `AGENTS.md`. Adapt the document paths and choose an initiative ID absent from its catalog. For entrypoint-only adoption, ask where navigation stops and require reads only through the enterprise entrypoint. A new enterprise can run this case before its first commit.
2. Run the case against the adopter's files. A pass means the reader followed the documented path and correctly reported the missing route. Record which boundary was tested. If the reader or checkout is unavailable, record the eval as pending and give the reason.
3. As soon as a real route exists, add a question based on a decision someone actually needs to make. Model it on the [resolved case](example/resolved.yml). Set its expected IDs and ordered evidence independently before running it. Cover the boundaries that exist. Extend the case to the implementation entrypoint when delivery routing is available.
4. Keep the cases in the adopter's repository. Rerun affected cases when entrypoints, selectors, ownership, or navigation guidance change. Store each run report as a local or CI artifact. Repeat independent trials with the same model and repository revisions before drawing conclusions about reliability.

## Run a case

Use Python 3.9 or later with PyYAML, Git for revision-bound targets, and an authenticated Codex CLI that supports ephemeral read-only execution. Run these commands from the skill's `evals` directory. The two published examples use a small [frozen set of documents](example/documents.yml) and require no adopter checkout.

```console
python run_navigation.py example/resolved.yml --fixture example/documents.yml --report reports/example-resolved.json
python run_navigation.py example/blocked.yml --fixture example/documents.yml --report reports/example-blocked.json
```

For a new enterprise, mount the directory containing its EA entrypoint. Use the path to the case you copied and a fresh output filename on every run.

```console
python run_navigation.py /path/to/ea/evals/navigation/startup.yml --repo enterprise=/path/to/ea --report reports/startup-1.json
```

For downstream Git targets, pass another `--repo URL=/path/to/checkout` per repository. The URL must match the literal binding and the checkout must contain the recorded revision. `WORKTREE` reads the mounted directory as it stands. For a pinned start, mount the Git root, use the commit or ref in the case, and use Git-root-relative paths. Commit private case definitions with the enterprise and share reports according to its normal access rules.

Use `--model MODEL` to select a model. With `--interactive`, a facilitator can relay the emitted document packets to an isolated reader and enter its JSON responses. Give the reader only those packets, with independent tools, directory search and prior chat context disabled. The shipped Codex driver uses fresh ephemeral requests with the accumulated document history and rejects independent tool actions. It sends document contents to the configured model.

## Case and scoring contract

- `question` is the realistic task. `start` is a triple of repository identity, revision, and file path.
- `expected_answer` contains the outcome and the exact IDs to grade. The reader sees the field names. Keep the expected values and evidence list with the evaluator. Use `resolved` or `blocked`. For blocked cases, use `null` for unresolved IDs and identify the selector field in `reason`, or use `entrypoint` for a missing file.
- `required_reads` lists observable file addresses in order, starting with the supplied entrypoint and ending at the destination or stopping point. The runner traces each open back to its referring document. A correct answer reached through a shortcut fails if the required evidence is missing from that chain. For a recorded link to an absent file, add its address under `required_missing` and end the successful reads at the referring document.
- The reader can open destinations exposed by relative Markdown links, inline code paths, GitHub file links with a single-segment ref, and direct Domain or Platform catalog bindings. Workstreams can use an already opened registry. The reader sees choices from documents it has opened and can revisit those choices. Cases should exercise entrypoints with an explicit path and revision for cross-repository reads. Validate the catalogs first when testing a routed adoption.
- The report records the answer, visited addresses, resolved revisions, document content hashes and scoring failures. The exit code is 0 for a pass, 1 for a grading failure and 2 for an evaluation setup or reader error. A missing mounted repository or Git revision is a setup error. An unavailable file at a known revision is observable evidence for a missing-entrypoint case.
