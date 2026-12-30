---
id: 35be9e2e-aeda-5863-9a17-9e5b21b616f7
type: procedural
created: '2026-06-30T12:00:00Z'
modified: '2026-12-30T00:00:00Z'
namespace: runbook/ontology-corpus
title: CI or Release Gate Failure
tags:
  - runbook
  - ci
  - security
temporal:
  '@type': TemporalMetadata
  validFrom: '2026-06-30T00:00:00Z'
  recordedAt: '2026-06-30T12:00:00Z'
  ttl: P1Y
relationships:
  - type: relates-to
    target: ./release-the-corpus.md
  - type: relates-to
    target: ../reference/ontology-corpus.mdx
ontology:
  '@type': OntologyReference
  id: mif-docs
  version: 1.0.0
  uri: https://mif-spec.dev/ontologies/mif-docs
entity:
  name: CI or Release Gate Failure
  entity_type: runbook
---

# CI or release gate failure

A gate just went red on the Modeled Information Format (MIF) ontology corpus. This
runbook takes you from the red check to a fix. Most gates here are **supply-chain
security gates** (pinning, code, dependency, IaC, posture, attestation); one,
`validate-ontologies`, validates the ontology content itself (schema conformance,
`subtype_of` integrity, names, conflicts, unknown keys, namespace consistency) — see its own remediation section
below.

Scope: one red gate, one path to green. Set the repo once:

```bash
REPO=modeled-information-format/ontologies
```

## Symptom & where it shows

| You see | Where | What it is |
|---|---|---|
| A red ✗ on a PR or commit | **Checks** tab / `gh pr checks` | A job in `ci.yml`, `quality-gates.yml`, `style-gate.yml`, or `release.yml` exited non-zero |
| A new code-scanning alert | **Security** tab → Code scanning | A SARIF gate (`sast`, `sca`, `trivy`, `posture`, DAST) recorded a finding |
| A failed workflow run | **Actions** tab / `gh run view` | The run log, including which job in the `needs:` graph stopped the pipeline |

First triage. Find the failing job and read its log:

```bash
gh pr checks <PR> --repo "$REPO"                    # which check is red
gh run view <run-id> --repo "$REPO" --log-failed    # the failing job's log only
```

For a SARIF gate, list the open alerts instead of scrolling the log:

```bash
gh api "/repos/$REPO/code-scanning/alerts?state=open" \
  --jq '.[] | {tool: .tool.name, rule: .rule.id, sev: .rule.security_severity_level, path: .most_recent_instance.location.path}'
```

Filter by `.tool.name`: `CodeQL`, `OSV-Scanner`, or `Trivy`.

## Triage table

| Gate (job) | Workflow | What red means | First command to inspect |
|---|---|---|---|
| `pin-check` | `ci.yml` | A `uses:` references an action by tag/branch, not a 40-char SHA | `gh run view <run-id> --repo "$REPO" --log-failed` |
| `validate-workflows` | `ci.yml` | `actionlint` found a workflow-YAML error | `gh run view <run-id> --repo "$REPO" --log-failed` |
| `build` | `ci.yml` | The site does not build, or a released corpus file is missing or fails its attestation | `gh run view <run-id> --repo "$REPO" --log-failed`; then `npm run build` locally |
| `style-gate` | `style-gate.yml` | The change breaks the organization's [style guide](https://github.com/modeled-information-format/.github/blob/main/STYLE-GUIDE.md) | `gh run view <run-id> --repo "$REPO" --log-failed` |
| `changelog-check` | `release.yml` | `CHANGELOG.md` has no `## [X.Y.Z]` heading for the tag, or no text under it | `gh run view <run-id> --repo "$REPO" --log-failed` |
| `validate-ontologies` | `ci.yml` | An `ontologies/*.ontology.yaml` file fails schema conformance, `subtype_of` integrity, or namespace consistency, uses a name that its `extends` chain does not define or that no document can use, has definitions in conflict, or has an unknown key; an ontology example in the documentation has one of these faults; or its `.ontology.jsonld`, `.context.jsonld` or `index.json` is out of date | `gh run view <run-id> --repo "$REPO" --log-failed` |
| `sast` (CodeQL) | `quality-gates.yml`, `gate-sast` in `release.yml` | SAST finding on the workflows/source (`languages: actions`) | Security tab → Code scanning → `tool=CodeQL`; or the `gh api` query above |
| `sca` (OSV-Scanner) | `quality-gates.yml`, `gate-sca` in `release.yml` | A dependency advisory at severity `high` or above | Security tab → `tool=OSV-Scanner` |
| `trivy` (IaC/license) | `quality-gates.yml`, `gate-trivy` in `release.yml` | Trivy filesystem scan flagged IaC misconfig or a license | Security tab → `tool=Trivy` |
| `posture` (Scorecard) | `quality-gates.yml` | OpenSSF Scorecard regressed a repo-posture check (push/schedule only) | Security tab → `tool=Scorecard` |
| `verify` (fail-closed) | `release.yml` and `dast.yml` | An attestation is missing or doesn't bind to the subject digest; **blocks publish** | `gh run view <run-id> --repo "$REPO" --log-failed` |
| `gate-dast` (ZAP) | `dast.yml` (dispatch only) | ZAP scan of a running target; advisory (`fail-action: false`) | `gh run view <run-id> --repo "$REPO" --log-failed` |

## Per-gate remediation

### `pin-check`: unpinned action

The log names the offending `uses:`. Pin it to a full 40-char commit SHA with a
trailing version comment. Resolve the SHA from the action's repo:

```bash
gh api /repos/<owner>/<action-repo>/commits/<tag> --jq '.sha'
```

Then edit the `uses:` line:

```yaml
uses: owner/action@<40-char-sha>   # vX.Y.Z
```

Any new third-party action must also be on the org Actions allow-list
([list](https://github.com/modeled-information-format/.github/blob/main/README.md)) or the workflow startup-fails. Push the fix; `pin-check`
re-runs on the PR.

### `validate-workflows`: actionlint error

The log points at the file and line. Fix the YAML/expression, push, re-run.

### `validate-ontologies`: schema, `subtype_of`, name, conflict, key, namespace, JSON-LD, or index error

If the log stops at an installation or at the download of the schema, no ontology was
checked: run the job again. If `mif-spec.dev` still does not answer, tell a maintainer.
Otherwise the log names the failing file and the specific error(s):

- **Page without a UUID** (`test_every_page_has_a_uuid_of_its_own`) — the named page has no
  `id`, one that is not a UUID in lowercase, or the `id` of another page. Give it a new one
  with `uuidgen | tr A-Z a-z`.
- **YAML parse error** — the file is not valid YAML. Correct this first: the other
  errors of that file follow from it, and so do errors in ontologies that extend it.
- **No file** (`no *.ontology.yaml file found`) — the `ontologies/` folder is missing
  or empty. Restore it.
- **Schema error** (`- schema: ...`) — the ontology YAML doesn't conform to
  `ontology.schema.json` (fetched fresh each run from its canonical `$id`,
  `https://mif-spec.dev/schema/ontology/ontology.schema.json`). Fix the
  offending field in the `.ontology.yaml` file.
- **`subtype_of` error** — a self-reference, a parent that isn't declared by
  the ontology or anything it `extends`, a missing required-field
  substitutability, or a cycle. Fix the `subtype_of`/`schema.required` values
  named in the error.
- **Undefined name** (`... is not defined in this ontology or any it extends`) — an
  entity type uses a trait, a trait extends one, or a relationship (`from`, `to`) or a
  discovery pattern (`suggest_entity`) names an entity type, that the `extends` chain
  does not define. Correct the name, define it, or extend the ontology that defines it.
- **Unusable name** (`relationship '...': no document can use this name`) — MIF allows
  only lowercase letters, digits, and hyphens in the type of a relationship. Rename it, for
  example `resolved_by` to `resolved-by`.
- **Traits in conflict** (`its traits [...] define the field '...' differently`) — define
  the field in the `schema.properties` of the entity type, or correct one of the traits.
- **Relationship in conflict** (`[...] state '...' differently`) — two ontologies that this
  one extends disagree on a field of the relationship. State that field in this ontology.
- **Replaced type** (`inherited entity_type '...': does not require the field ...`) — an
  entity type that replaces an inherited one requires a field that an inherited subtype does
  not. Do not require it, or declare that subtype here too, with the field. If two parents
  cause it together, declare one of the two types here.
- **Circle of types or traits** (`... leads back to each of them`) — take one of the
  `subtype_of` or `extends` entries out.
- **Unknown key** (`...: unknown key`) — MIF's schema does not define the key, so tools
  leave it out. Correct its spelling, or remove it. Inside `schema` and `fields`, the
  keywords of JSON Schema and keys that begin with `x-` are allowed.
- **Example in the documentation** (`example '...': ...`) — the named page shows an
  ontology with one of these faults. Correct the example. `an ontology example cannot be
  checked` means that the block is not valid YAML, or that a value has the wrong shape, such
  as a list where a name belongs.
- **Unknown parent** (`extends '...', but no ontology in the corpus has that id`) —
  correct the name under `extends`. If the name is right, look at that ontology's file:
  its name must end in `.ontology.yaml`, the `id` in it must be the same name, and its
  YAML must be valid.
- **Circle** (`extends: the chain leads back to ...`) — ontologies extend each other
  in a circle. Take one of the `extends` entries out.
- **Shared id** (`id '...' is also the id of ...`) — two files declare the same
  `ontology.id`. Give one of them another id.
- **File name** (`id '...' needs the file name ...`) — rename the file, or correct the
  `id` in it.
- **Namespace error** (from `validate-namespaces.py`) — a duplicate namespace
  key within one ontology's own tree, a `type_hint` that conflicts with another
  one for the same path in the `extends` chain (the message names both ontologies; leave
  yours out to inherit it, or change one of the parents), or a `replaces` reference that
  names its own path, or one that neither this ontology nor its ancestors declare. Fix the
  `namespaces:` block named in the error. A `duplicate key '...'` can be in any part of
  the file: search for that key, and remove one of the two.
- **JSON-LD error** (from `check-jsonld.py`) — a `.ontology.jsonld` or `.context.jsonld` file is missing,
  has no YAML, or does not say what its YAML says. If the YAML was renamed or removed,
  delete the old files. Otherwise update your MIF checkout to its
  `main` branch, because an older generator leaves out keys such as `extends`. Then
  generate the file again with `scripts/yaml2jsonld.py` from that checkout, a
  `.context.jsonld` with its option `--context`. A change to an ontology can change the files
  of those that extend it, so use `--all --path`. Do not
  edit it by hand. Only if a key is still missing, the generator does not know it:
  correct it in the YAML. `cannot be compared` means that one of the two files cannot
  be read, or that a `.context.jsonld` is damaged. For a `JSONDecodeError`, and for a
  `KeyError` or `ValueError` in a `.context.jsonld`, generate the JSON-LD again; for any other error,
  correct the YAML first.
- **Input of a workflow step** (`test_every_input_of_a_step_has_the_form_of_a_name`) — a line
  that is no input stands under `with:` in the named workflow. Remove it, or move it to a
  `run:` step.
- **Index error** (from `gen-ontology-index.sh --check`) — run
  `bash scripts/gen-ontology-index.sh` and commit `ontologies/index.json`. The script
  needs [`yq` version 4 by mikefarah](https://github.com/mikefarah/yq) and `jq`.

Reproduce locally before pushing, with Python 3.12 or later:

```bash
curl -fsSL -o /tmp/ontology.schema.json \
  https://mif-spec.dev/schema/ontology/ontology.schema.json
pip install --require-hashes -r scripts/requirements.txt && npm ci
ONTOLOGY_SCHEMA_PATH=/tmp/ontology.schema.json python3 scripts/validate-ontologies.py
python3 scripts/validate-namespaces.py
python3 scripts/check-jsonld.py
bash scripts/gen-ontology-index.sh --check
python3 scripts/tests/test_ontology_validation.py
python3 scripts/tests/test_corpus_site.py
python3 scripts/tests/test_release_workflow.py
```

The last three do not test the ontologies. If one of the first two fails, correct the
script. If `test_release_workflow.py` fails, correct the conditions in `release.yml`: only
the push of a version tag may publish.

### `changelog-check`: no entry for the tag

`CHANGELOG.md` has no `## [X.Y.Z]` heading with the version of the tag, without the
`v`, or its section has no line of text other than headings. Nothing was published.
Correct the changelog on `main`, then tag again as
[If the release fails](https://modeled-information-format.github.io/ontologies/runbooks/release-the-corpus/#if-the-release-fails)
says. To run the same job again does not help: it reads the commit that was tagged.

### `sast` (CodeQL) / `sca` (OSV) / `trivy` (IaC/license): SARIF gates

1. Open the alert in the **Security** tab (or the `gh api` query above). Read the
   rule, severity, and file/line.
2. **True positive** → fix the code, dependency, or IaC config in the PR. For
   `sca`, bump the dependency to a fixed version.
3. **No fix available or not exploitable** → record a disposition, do not silently
   suppress:
   - `sca`/`trivy` CVE with no fixed version → add an OpenVEX statement to
     `.vex/openvex.json` (the `vex` job signs it at release time).
   - `sast`/`trivy` false positive → dismiss the alert in the Security tab with a
     written reason, or justify it inline per the rule's convention.
4. Push; the gate re-runs and the alert clears or carries its disposition.

### `posture` (Scorecard)

A repo-level signal, not a per-PR blocker (`publish-results: false`, runs on
push/schedule). A regression usually means branch protection, token permissions,
or a workflow-permission scope changed. These need repo admin to fix; escalate
to a maintainer (below).

### `verify` (fail-closed): attestation/subject mismatch

`verify` fails because an upstream gate it depends on didn't produce its
attestation, or the subject digest it checks no longer matches. It does not have a
fix of its own; **fix the gate that failed first**:

- Read the log for which predicate failed: build provenance, SBOM (`cyclonedx.org/bom`),
  a seam verdict (`sast/v1`, `sca/v1`, `iac-license/v1`), or VEX (`openvex.dev/ns/v0.2.0`).
- Resolve that upstream job (`build`, `sbom`, `attest-sast`, `attest-sca`,
  `attest-iac-license`, or `vex`). If it needs a commit, tag again as
  [If the release fails](https://modeled-information-format.github.io/ontologies/runbooks/release-the-corpus/#if-the-release-fails)
  says. For a temporary failure, such as a network error, re-run:

```bash
gh run rerun <run-id> --repo "$REPO" --failed
```

A release is published **only** if `verify` is green; a tag publishes nothing
unattested. Never bypass `verify` to ship.

### `gate-dast` (ZAP)

DAST is `workflow_dispatch`-only and advisory: the verdict is signed regardless of
findings, so `gate-dast` does not block on findings. A red `dast.yml` run is almost
always its own `verify` job (missing `dast/v1` attestation) or a target that was not
reachable. Trigger it against a running target:

```bash
gh workflow run dast.yml --repo "$REPO" -f target=https://<your-running-target>
```

`reusable-zap.yml` pulls `zaproxy/action-full-scan`; that one action must be on the
org Actions allow-list or the run startup-fails.

## Re-run after a fix

A pushed fix starts a new run by itself: watch that one. `gh run rerun` runs the old
commit again, so use it only for a temporary failure, such as a network error:

```bash
gh run rerun <run-id> --repo "$REPO" --failed   # re-run only failed jobs
gh run watch <run-id> --repo "$REPO"            # follow to green
```

## Escalation

Page a corpus maintainer (`modeled-information-format` org owners) when:

- A `posture` regression needs branch-protection, token, or workflow-permission
  changes; these require **org/repo admin** you may not hold.
- A `sast`/`trivy` alert is a true positive in central reusable workflow logic
  (the `.github` repo), not in this repo's thin caller; the fix lands upstream.
- A new third-party action needs an entry in the [**allow-list**](https://github.com/modeled-information-format/.github/blob/main/README.md).
- `verify` fails with every upstream gate green and digests matching: a seam or
  signing-identity problem in the central `reusable-attest-scan.yml`, which this
  repo cannot fix.

Do not `--no-verify`, dismiss an alert without a written reason, or relax a gate to
get a merge through. A gate exists to fail; route the real fix instead.

## Related

- [Release the corpus](https://modeled-information-format.github.io/ontologies/runbooks/release-the-corpus/): cutting a `vX.Y.Z` tag and what the release pipeline does.
- [Ontology corpus reference](https://modeled-information-format.github.io/ontologies/reference/ontology-corpus/): what the repo ships and how the corpus is structured.
