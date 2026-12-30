---
id: e7e7dd86-9a7b-56d3-8e17-32dbd57e505c
type: semantic
created: '2026-06-30T12:00:00Z'
modified: '2026-12-30T00:00:00Z'
namespace: reference/attested-pipeline
title: Quality Gates and Workflows
tags:
  - reference
  - attested-delivery
  - ci
temporal:
  '@type': TemporalMetadata
  validFrom: '2026-06-30T00:00:00Z'
  recordedAt: '2026-06-30T12:00:00Z'
  ttl: P1Y
provenance:
  '@type': Provenance
  sourceType: external_import
  trustLevel: verified
  wasDerivedFrom:
    '@id': https://github.com/attested-delivery
    '@type': prov:Entity
citations:
  - '@type': Citation
    citationType: specification
    citationRole: source
    title: Attested Delivery — the attested release architecture
    url: https://github.com/attested-delivery
relationships:
  - type: relates-to
    target: ../explanation/attested-pipeline.md
  - type: relates-to
    target: ../runbooks/release-the-corpus.md
ontology:
  '@type': OntologyReference
  id: mif-docs
  version: 1.0.0
  uri: https://mif-spec.dev/ontologies/mif-docs
entity:
  name: Quality Gates and Workflows
  entity_type: reference-document
---

# Quality gates and workflows

This page describes the workflows that check, scan, and release this repository.
Three others in `.github/workflows/` are not gates: `deploy.yml` publishes the site,
`label-sync.yml` keeps the labels in step, and `dependabot-automerge.yml` merges
dependency updates. Predicate types, job names, and signing identities are normative.

---

## `ci.yml` — Continuous integration

Trigger: every push and pull request to `main`; `workflow_dispatch`.

| Job | Purpose |
|---|---|
| `pin-check` | Thin caller of `pin-check.yml`; fails closed if any `uses:` references an action by tag or branch instead of a full 40-char SHA |
| `lint` | Counts TODO/FIXME/HACK/XXX markers in YAML, shell, and Markdown (informational; never fails) |
| `validate-workflows` | Thin caller of `reusable-actionlint.yml`; validates workflow YAML syntax |
| `build` | Stages the released corpus files, builds the site, and checks that the site holds each file that the index names |
| `validate-ontologies` | Checks the ontologies and their generated files, as listed below |

`validate-ontologies` runs these scripts in order, and stops at the first that fails.
`test_corpus_site.py` also checks that the inputs of each workflow step have the form of a name:

| Script | What it checks |
|---|---|
| `scripts/tests/test_ontology_validation.py`, `scripts/tests/test_corpus_site.py` | The scripts themselves, against their own fixtures |
| `scripts/validate-ontologies.py` | Each `ontologies/*.ontology.yaml` conforms to `ontology.schema.json`, fetched fresh from its canonical, unversioned `$id`. Each `extends` parent is in the corpus, and no `extends` chain leads back to itself. Each `subtype_of` parent, trait, link end, and suggested type is defined by the ontology or one it `extends`. A document can use each relationship name. No traits and no parents contradict each other, and no key is unknown. Inherited subtypes still fit a type that is replaced, and no types or traits lead back to themselves. The ontology examples in the documentation pass the same checks |
| `scripts/validate-namespaces.py` | The namespace trees agree across the `extends` graph |
| `scripts/check-jsonld.py` | Each `.ontology.jsonld` and `.context.jsonld` says what its YAML says |
| `scripts/gen-ontology-index.sh --check` | `ontologies/index.json` matches the files |

`test_release_workflow.py` evaluates the conditions in `release.yml`: only the push of a version
tag may publish. `test_corpus_site.py` also checks that each page of the documentation has a UUID of its own as
its `id`.

---

## `style-gate.yml` — Organization style

Trigger: every pull request. Its one job, `style-gate`, is a thin caller of
`reusable-style-gate.yml`. It checks the pull request against the organization's
[style guide](https://github.com/modeled-information-format/.github/blob/main/STYLE-GUIDE.md).

---

## `quality-gates.yml` — Merge-time gates

Trigger: push and pull request to `main`; weekly schedule (`37 6 * * 1`); `workflow_dispatch`.

Each job is a thin caller of the corresponding central reusable, pinned by the `.github` repo's commit SHA. All gates normalize on SARIF and surface in the repository Security tab.

| Job | Central reusable | Gate type | SARIF upload |
|---|---|---|---|
| `sast` | `reusable-sast-codeql.yml` | SAST (CodeQL), `languages: actions` | yes |
| `sca` | `reusable-sca-osv.yml` | SCA (OSV-Scanner); fails on severity `high` or above | yes |
| `posture` | `reusable-scorecard.yml` | OpenSSF Scorecard posture; push/schedule only | yes |
| `trivy` | `reusable-trivy.yml` | IaC/license (Trivy filesystem scan) | yes |

`posture` is a repo-level signal; it does not produce an artifact-bound attestation.

---

## `release.yml` — Attested release pipeline

Trigger: tag push matching `v*.*.*`; `workflow_dispatch` for a dry run. A dry run builds, generates
the SBOM, and runs the gates. It never signs, attests, verifies, publishes, or republishes the
site, on any ref: those jobs and steps need the push of a tag. `test_release_workflow.py` checks this. To repeat a release that failed, re-run the run that the tag started:
`gh run rerun <run-id> --failed`.

The invariant: `build → attest-provenance → generate+attest-SBOM → fail-closed-verify → publish`, and from the first attestation on, only when a tag is pushed.

| Job | Depends on | Key permissions | What it produces |
|---|---|---|---|
| `changelog-check` | — | `contents: read` | Fails a tag that has no entry in `CHANGELOG.md` |
| `meta` | `changelog-check` | `contents: read` | Artifact name and version outputs |
| `build` | `meta` | `id-token: write`, `attestations: write` | Tarball in `dist/`; SLSA build provenance attestation (tag push only); subject digest output |
| `sbom` | `meta`, `build` | `id-token: write`, `attestations: write` | CycloneDX SBOM (Syft via `anchore/sbom-action`); SBOM attestation bound to `dist/*` (tag push only) |
| `gate-sast` | `meta` | `security-events: write` | CodeQL SARIF for `languages: actions` |
| `attest-sast` | `meta`, `build`, `gate-sast` | `attestations: write` | Seam-signed attestation, predicate `sast/v1`, bound to subject digest (tag push only) |
| `gate-sca` | `meta` | `security-events: write` | OSV-Scanner SARIF |
| `attest-sca` | `meta`, `build`, `gate-sca` | `attestations: write` | Seam-signed attestation, predicate `sca/v1`, bound to subject digest (tag push only) |
| `gate-trivy` | `meta` | `security-events: write` | Trivy IaC/license SARIF |
| `attest-iac-license` | `meta`, `build`, `gate-trivy` | `attestations: write` | Seam-signed attestation, predicate `iac-license/v1`, bound to subject digest (tag push only) |
| `vex` | `meta`, `build` | `id-token: write`, `attestations: write` | OpenVEX disposition, self-signed by `reusable-vex.yml`, predicate `openvex.dev/ns/v0.2.0`, bound to subject digest (tag push only) |
| `verify` | `meta`, `build`, `sbom`, `attest-sast`, `attest-sca`, `attest-iac-license`, `vex` | `attestations: read` | Fail-closed `gh attestation verify` for all six predicates; job failure blocks `publish` (tag push only) |
| `publish` | `meta`, `verify` | `contents: read`; the token of the `release` App creates the release | GitHub Release with checksums (tag push only) |
| `republish-site` | `publish` | `actions: write` | Starts `deploy.yml`, so that the site serves the new release; skipped for a pre-release tag (tag push only) |

### Predicate types produced by `release.yml`

| Predicate | Signing identity | URI |
|---|---|---|
| SLSA build provenance | This repo's `release.yml` | `https://slsa.dev/provenance/v1` |
| CycloneDX SBOM | This repo's `release.yml` | `https://cyclonedx.org/bom` |
| SAST verdict | `reusable-attest-scan.yml` (seam) | `https://modeled-information-format.github.io/attestations/sast/v1` |
| SCA verdict | `reusable-attest-scan.yml` (seam) | `https://modeled-information-format.github.io/attestations/sca/v1` |
| IaC/license verdict | `reusable-attest-scan.yml` (seam) | `https://modeled-information-format.github.io/attestations/iac-license/v1` |
| VEX disposition | `reusable-vex.yml` (self-signed) | `https://openvex.dev/ns/v0.2.0` |

`verify` checks all six predicates before `publish` is allowed to execute.

---

## `dast.yml` — Attested DAST

Trigger: `workflow_dispatch` only. Requires a running target URL (`target` input; defaults to `https://modeled-information-format.github.io`).

| Job | Depends on | What it produces |
|---|---|---|
| `meta` | — | Name and version outputs |
| `subject` | `meta` | Source snapshot tarball; SLSA build provenance attestation; subject digest output |
| `gate-dast` | `meta` | ZAP JSON report via `reusable-zap.yml` (`fail-action: false` — verdict signed regardless of findings) |
| `attest-dast` | `meta`, `subject`, `gate-dast` | Seam-signed attestation, predicate `dast/v1`, bound to subject digest |
| `verify` | `meta`, `subject`, `attest-dast` | Fail-closed verify of provenance + `dast/v1`; workflow halts on failure |

Predicate: `https://modeled-information-format.github.io/attestations/dast/v1` (seam-signed).

Requires `zaproxy/action-full-scan@*` (or its pinned SHA) on the org Actions allow-list.

---

## Verification commands

See `SECURITY.md` for the full consumer verification guide. The commands below apply to seam-signed predicates (SLSA L3 — signer is the central reusable, not the caller repo):

```bash
# Seam-signed gate verdicts of a release: sast, sca, or iac-license for <gate>
# (dast.yml signs its dast verdict for its own snapshot, not for a release)
gh attestation verify "$ARTIFACT" \
  --owner modeled-information-format \
  --signer-workflow modeled-information-format/.github/.github/workflows/reusable-attest-scan.yml \
  --predicate-type "https://modeled-information-format.github.io/attestations/<gate>/v1"

# VEX (self-signed by reusable-vex.yml)
gh attestation verify "$ARTIFACT" \
  --owner modeled-information-format \
  --signer-workflow modeled-information-format/.github/.github/workflows/reusable-vex.yml \
  --predicate-type "https://openvex.dev/ns/v0.2.0"

# Provenance and SBOM (signed by this repo's release.yml)
gh attestation verify "$ARTIFACT" \
  --repo modeled-information-format/ontologies \
  --predicate-type "https://slsa.dev/provenance/v1"

gh attestation verify "$ARTIFACT" \
  --repo modeled-information-format/ontologies \
  --predicate-type "https://cyclonedx.org/bom"
```
