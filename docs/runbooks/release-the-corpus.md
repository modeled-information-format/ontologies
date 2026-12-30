---
id: 8c1b06e5-0b7d-54e3-b6ea-4979ec8592fd
type: procedural
created: '2026-06-30T12:00:00Z'
modified: '2026-12-30T00:00:00Z'
namespace: runbook/ontology-corpus
title: Release the Ontology Corpus
tags:
  - runbook
  - release
  - ops
temporal:
  '@type': TemporalMetadata
  validFrom: '2026-06-30T00:00:00Z'
  recordedAt: '2026-06-30T12:00:00Z'
  ttl: P1Y
relationships:
  - type: relates-to
    target: ../reference/ontology-corpus.mdx
  - type: relates-to
    target: ./ci-gate-failure.md
ontology:
  '@type': OntologyReference
  id: mif-docs
  version: 1.0.0
  uri: https://mif-spec.dev/ontologies/mif-docs
entity:
  name: Release the Ontology Corpus
  entity_type: runbook
---

# Release the ontology corpus

Cut a versioned release of the Modeled Information Format (MIF) ontology corpus
through the attested pipeline. Only a pushed `vX.Y.Z` tag publishes: it
builds a tarball, attests provenance and an SBOM, runs the security gates, and
publishes a GitHub Release **only** if a fail-closed verify step passes first.

This is a maintainer procedure. Work top to bottom; do not skip the pre-flight.

---

## When to release

Cut a release when the corpus has changed in a way consumers depend on:

- a new domain ontology, or a new entity type, trait, or namespace in an existing ontology;
- a changed `extends:` chain, schema, or relationship that alters how a memory resolves;
- a corrected `.ontology.jsonld` projection.

Do not release for docs-only or CI-only changes.

### Pre-conditions

- You can push tags to `modeled-information-format/ontologies`.
- `gh` is authenticated as an org member (not a work account that lacks org access).
- Python 3.12 or later and Node.js, with this repo's dependencies installed:
  `pip install --require-hashes -r scripts/requirements.txt` and `npm ci`.
- [`yq` version 4 by mikefarah](https://github.com/mikefarah/yq) and `jq`.
- The version follows [SemVer](https://semver.org/): breaking ontology change → major; additive → minor; fix → patch.

---

## Pre-flight checklist

Run every item before tagging. The release pipeline does **not** validate
ontologies: it ships security attestations, so a malformed ontology will release
cleanly. Validation is your job, here, first.

The ontology validators are in this repo's `scripts/` directory, and the
`validate-ontologies` job in `ci.yml` runs them on every push and pull request
to `main`. Run them from this repo. Two things are not kept here and come from
the sibling `modeled-information-format/MIF` spec repo: the `yaml2jsonld.py`
projector, which you run from a MIF checkout, and `ontology.schema.json`, which
you fetch from its `$id`. MIF authors no ontology content of its own (ADR-018)
and no longer keeps a committed mirror of this corpus (ADR-019 replaced that
with deploy-time vendoring), so its own CI does not check this corpus.

1. **Check that every changed ontology has a new version.** The pull request that
   changed it should have raised the `version:` under its `ontology:` block. This
   lists the ontologies that changed since the last release, with the version at that
   release and the version now:

   ```bash
   git checkout main && git pull --tags
   LAST=$(git describe --tags --abbrev=0 --exclude '*-*')   # leaves out pre-releases
   for f in $(git diff --name-only --diff-filter=d "$LAST" -- 'ontologies/*.yaml'); do
     echo "$f: $(git show "$LAST:$f" 2>/dev/null | yq '.ontology.version') -> $(yq '.ontology.version' "$f")"
   done
   ```

   Raise a version that is the same on both sides. Unchanged ontologies keep theirs.
   Do this first: the generated files hold the version.

2. **Regenerate JSON-LD projections for any changed YAML.** The
   `.ontology.jsonld` and `.context.jsonld` files are committed beside their
   `.ontology.yaml` source; they must match.

   `--all --path` regenerates every `*.ontology.jsonld` in the corpus in one
   pass, for release pre-flight. Authoring a single new ontology instead? See
   [Add a domain ontology](https://modeled-information-format.github.io/ontologies/how-to/add-a-domain-ontology/), which converts
   just that one file.

   Update the MIF checkout first. An older projector leaves out keys such as
   `extends`, and writes an older `@context`, which no check here finds:

   ```bash
   # from a modeled-information-format/MIF checkout
   git checkout main && git pull
   python3 scripts/yaml2jsonld.py --all --path /path/to/ontologies/ontologies
   python3 scripts/yaml2jsonld.py --all --context --path /path/to/ontologies/ontologies
   ```

   Then regenerate the index, from the root of this repo:

   ```bash
   bash scripts/gen-ontology-index.sh
   ```

   Commit any regenerated `.jsonld` and `ontologies/index.json`. A drifted
   projection is a release blocker, and `python3 scripts/check-jsonld.py` finds one,
   except in the `@context` of a projection. If the generator comes from a MIF commit that no MIF
   release contains yet, release MIF first: the changelog of that release explains
   the form of the files. This command, run in the MIF checkout,
   prints nothing in that case:

   ```bash
   git tag --contains "$(git log -1 --format=%H -- scripts/yaml2jsonld.py scripts/_ontology_addresses.py scripts/_ontology_context.py scripts/_ontology_files.py scripts/mif_convert.py schema/context.jsonld schema/ontology/ontology.context.jsonld)"
   ```

3. **Validate the corpus.** All must pass:

   ```bash
   # from the root of this repo
   curl -fsSL -o /tmp/ontology.schema.json \
     https://mif-spec.dev/schema/ontology/ontology.schema.json
   ONTOLOGY_SCHEMA_PATH=/tmp/ontology.schema.json python3 scripts/validate-ontologies.py   # schema conformance, subtype_of integrity, names, conflicts, unknown keys
   python3 scripts/validate-namespaces.py                                                  # namespace trees agree across extends
   python3 scripts/check-jsonld.py                                                         # each JSON-LD file says what its YAML says
   bash scripts/gen-ontology-index.sh --check                                              # index.json matches the files
   ```

   (`scripts/tests/test_ontology_validation.py` holds the regression tests for
   the three scripts. It runs them against its own broken fixtures, not this
   corpus.)

4. **Update `CHANGELOG.md`** at the repo root. Under `## [Unreleased]`, add the heading
   `## [X.Y.Z] - YYYY-MM-DD`, without a `v`, so that the entries below it belong to
   the release and `[Unreleased]` is empty. Update the links at the end of the file.
   The release stops if no heading has the version of the tag, or if its section has no
   line of text; a heading such as `### Added` does not count. A pre-release tag needs a
   section of its own. The final release after it needs one too, even if nothing has
   changed since: write, for example, `The same content as 1.0.0-rc.1.`

5. **Confirm `main` is green.** `ci.yml` and `quality-gates.yml` must be passing
   on the commit you are about to tag.

   ```bash
   gh run list --repo modeled-information-format/ontologies --branch main --limit 5
   ```

Merge all of the above to `main` before tagging. You tag a commit that is
already on `main` and already green.

---

## Cut the release

Tag the green `main` commit with a SemVer tag and push it. Only the tag
publishes a release.

```bash
git checkout main && git pull
git tag v1.0.0          # the version from your CHANGELOG entry, prefixed with v
git push origin v1.0.0
```

The tag must match `v*.*.*`. The pipeline strips the leading `v`, so tag `v1.0.0`
releases version `1.0.0` and produces artifact `ontologies-1.0.0.tar.gz`. A
pre-release tag (e.g. `v1.0.0-rc.1`, any tag containing `-`) is published as a
GitHub pre-release automatically.

> To rehearse without publishing, run `release.yml` via `workflow_dispatch` from
> any branch. It builds the tarball, generates the SBOM, and runs the gates. It never
> signs, attests, verifies, publishes, or republishes the site, on any ref, not even on
> a version tag: those jobs and steps need the push of a tag.
>
> **Do not start it on the tag `v0.6.0` or an older one.** GitHub takes the workflow file
> from the ref that a run is started on, and those tags hold an earlier version of
> `release.yml`, which can still sign and publish in a run started by hand.

---

## Watch the pipeline

The tag push starts `release.yml`. Watch it to its terminal state:

```bash
gh run watch --repo modeled-information-format/ontologies \
  "$(gh run list --repo modeled-information-format/ontologies \
       --workflow release.yml --limit 1 --json databaseId -q '.[0].databaseId')"
```

The job graph, in dependency order:

| Job | What it does |
|---|---|
| `changelog-check` | Fails if `CHANGELOG.md` has no entry for the version of the tag |
| `meta` | Resolves artifact name and version from the tag |
| `build` | Packs the source tarball into `dist/`; attests SLSA build provenance |
| `sbom` | Generates a CycloneDX SBOM and attests it to the artifact |
| `gate-sast` / `attest-sast` | CodeQL verdict, seam-signed onto the artifact digest |
| `gate-sca` / `attest-sca` | OSV dependency verdict, seam-signed |
| `gate-trivy` / `attest-iac-license` | Trivy IaC/license verdict, seam-signed |
| `vex` | OpenVEX disposition from `.vex/openvex.json`, self-signed |
| `verify` | **Fail-closed** `gh attestation verify` of all six predicates |
| `publish` | Creates the GitHub Release with checksums; **runs only when a tag is pushed, and after `verify` passes** |
| `republish-site` | Starts this repository's `deploy.yml` on `main` (`workflow_dispatch`, carrying the tag), so the site republishes the corpus files with the new release; runs only when a tag is pushed, skipped for a pre-release tag, runs only after `publish` succeeds |

`publish` declares `needs: [meta, verify]`, and its `if` needs the push of a tag. If
`verify` fails, `publish` never runs and nothing is released. A tag publishes nothing
unattested.

If a job fails and its cause was temporary, re-run the failed jobs of the run that the
tag started. Do not start `release.yml` by hand on the tag: such a run is a dry run and
publishes nothing.

```bash
gh run rerun <run-id> --failed --repo modeled-information-format/ontologies
```

`republish-site` carries a release to the addresses under `/ontologies/`. It
starts this repository's own `deploy.yml`. This repository's site publishes the
corpus files under its `/ontologies/` path (see
[Published addresses](https://mif-spec.dev/ontologies/reference/ontology-corpus/#published-addresses)),
and it is the site that answers at `https://mif-spec.dev/ontologies/` (ADR-005).
The job passes the tag, and the deploy fails unless that release is among those
it publishes. The job is skipped for a pre-release tag (`vX.Y.Z-…`): the site
publishes no pre-release.

If the job fails, the release itself has already published. Start the deploy by
hand; the next push to `main` also deploys it:

```bash
gh workflow run deploy.yml --repo modeled-information-format/ontologies --ref main
```

---

## Verify the published release

Once `publish` is green, confirm the Release exists and re-verify its
attestations from your workstation: the same check the pipeline runs, run
independently.

```bash
gh release view v1.0.0 --repo modeled-information-format/ontologies
```

You should see the tarball, the SBOM (`ontologies-1.0.0-sbom.cdx.json`), and a
checksums file attached.

Download the artifact and verify its build provenance:

```bash
gh release download v1.0.0 --repo modeled-information-format/ontologies \
  --pattern 'ontologies-1.0.0.tar.gz'

gh attestation verify ontologies-1.0.0.tar.gz \
  --repo modeled-information-format/ontologies
```

A `PASS` for build provenance confirms the bytes you downloaded are the bytes the
pipeline built and attested. For the SBOM and the seam-signed gate verdicts, see
the verification commands in `SECURITY.md` (the seam-signed predicates require
`--signer-workflow`, not `--repo`).

The release is done.

---

## If the release fails

A failed `verify` is the system working: it blocked an unattested artifact from
publishing. Nothing shipped, so there is nothing to roll back at the release.

1. Read the failing job's log to find which gate or verify check failed.
2. Fix the cause on `main` (re-run the [pre-flight](#pre-flight-checklist)).
3. Re-release. Reuse the tag only after deleting it locally and on the remote
   (`git push origin :refs/tags/v1.0.0`), or, preferred, cut the next patch tag
   so the version history stays append-only.

For diagnosing a specific failed gate or verify step, follow
[Recover from a CI gate failure](https://modeled-information-format.github.io/ontologies/runbooks/ci-gate-failure/).

If a bad release already published, do not edit it in place: cut a new patch
version that supersedes it, and note the superseded version in `CHANGELOG.md`.

---

## Related

- [The ontology corpus](https://modeled-information-format.github.io/ontologies/reference/ontology-corpus/): what ships in a release, every ontology, its version, and its contents.
- [Recover from a CI gate failure](https://modeled-information-format.github.io/ontologies/runbooks/ci-gate-failure/): diagnose and clear a failing gate or verify step.
