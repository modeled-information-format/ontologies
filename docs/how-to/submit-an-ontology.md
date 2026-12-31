---
id: eff55f6b-2664-54db-a34d-d6ba14b37ad8
type: procedural
created: '2026-06-30T12:00:00Z'
modified: '2026-12-31T00:00:00Z'
namespace: how-to/ontology-corpus
title: Submit an Ontology to the Corpus
tags:
  - how-to
  - contributing
  - ontology
temporal:
  '@type': TemporalMetadata
  validFrom: '2026-06-30T00:00:00Z'
  recordedAt: '2026-06-30T12:00:00Z'
  ttl: P1Y
relationships:
  - type: relates-to
    target: ./add-a-domain-ontology.md
  - type: relates-to
    target: ../reference/ontology-corpus.mdx
  - type: relates-to
    target: ../adr/ADR-006-base-type-namespaces-without-underscore.md
  - type: relates-to
    target: ../runbooks/release-the-corpus.md
ontology:
  '@type': OntologyReference
  id: mif-docs
  version: 1.0.0
  uri: https://mif-spec.dev/ontologies/mif-docs
entity:
  name: Submit an Ontology to the Corpus
  entity_type: how-to-guide
---

# Submit an Ontology to the Corpus

You have a domain ontology to add to the Modeled Information Format (MIF) corpus
at `modeled-information-format/ontologies`. This guide takes you from a branch to
a merged pull request to a tagged release. It assumes you have already written,
or are ready to write, the ontology itself. The authoring mechanics (namespaces,
trait composition, entity types, and how `extends` resolves) live in
[Add a domain ontology](https://modeled-information-format.github.io/ontologies/how-to/add-a-domain-ontology/); follow that recipe, then
return here to submit.

The deliverable is four files, directly under `ontologies/`, and a line in
`CHANGELOG.md`:

```text
ontologies/<your-domain>.ontology.yaml     # the source you author by hand
ontologies/<your-domain>.ontology.jsonld   # the projection a parser resolves
ontologies/<your-domain>.context.jsonld    # the context for concepts that use it
ontologies/index.json                      # the list of every ontology, regenerated
```

Ontologies are flat files. There is no per-ontology directory, no manifest
file, and no per-ontology README. The YAML is the source of record; the JSON-LD
is generated from it and committed beside it.

## Prerequisites

- A GitHub account and a fork of `modeled-information-format/ontologies`, or
  write access to a branch.
- A local checkout of the MIF spec repo (`modeled-information-format/MIF`) beside
  your corpus checkout, for the `yaml2jsonld.py` projector, which lives there. Use
  an up-to-date `main`: the projector of MIF 1.6.0 and before leaves out keys such as
  `extends`, and CI then rejects the file. Update it with
  `git -C /path/to/MIF pull`. The validators are in this repo's `scripts/` directory.
- The [GitHub CLI](https://cli.github.com/) `gh`, signed in with `gh auth login`. The
  push in step 6 builds the site first, and the build downloads the released corpus.
- Python 3.12 or later and Node.js.
- [`yq` version 4 by mikefarah](https://github.com/mikefarah/yq) and `jq`,
  for the index of the corpus.
- A finished `<your-domain>.ontology.yaml` with its `id`, `version`, `extends`,
  namespaces, traits, and entity types decided. If you do not have one yet, start
  with [Add a domain ontology](https://modeled-information-format.github.io/ontologies/how-to/add-a-domain-ontology/).

## Steps

### 1. Branch

```bash
git clone https://github.com/<you>/ontologies.git
cd ontologies
git checkout -b add-<your-domain>-ontology
pip install --require-hashes -r scripts/requirements.txt
npm ci
```

If you made your fork earlier, first bring its `main` up to date with
`gh repo sync <you>/ontologies`, and pull it into your clone.

### 2. Place the YAML source

Put your authored ontology directly under `ontologies/`, named for the domain.
If you wrote it there already, go on to the next step:

```bash
cp <your-domain>.ontology.yaml ontologies/
```

The file declares its `ontology` block first (`id`, `version`, `description`, and
`extends` naming the parent ontology ids it builds on), then `namespaces`,
`traits`, and `entity_types`. The corpus foundations are `mif-base` and
`shared-traits`; `extends` names whichever parents your entity types compose
from. Do not duplicate the authoring recipe here. Come back from
[Add a domain ontology](https://modeled-information-format.github.io/ontologies/how-to/add-a-domain-ontology/) with a finished YAML.

### 3. Generate the JSON-LD projection

The corpus commits each ontology twice, the `*.ontology.yaml` a person reads and
the `*.ontology.jsonld` a parser resolves, and a `*.context.jsonld` for the concepts
that use it. The first two are the same model, but the
JSON-LD leaves out a few keys: `abstract`, `disposition`, `prior_art`,
`source_class`, and `source_vocab` of an entity type, and `description` and
`strategies` of `discovery`. Generate the projection from your MIF checkout:

```bash
python3 /path/to/MIF/scripts/yaml2jsonld.py \
  ontologies/<your-domain>.ontology.yaml
python3 /path/to/MIF/scripts/yaml2jsonld.py --context \
  ontologies/<your-domain>.ontology.yaml
```

This writes `ontologies/<your-domain>.ontology.jsonld` beside the YAML, and
`ontologies/<your-domain>.context.jsonld`, the JSON-LD context that gives the
attributes and relationships of a concept their addresses in RDF. The context needs
MIF 1.7.0 or later. Then list
your ontology in `ontologies/index.json`:

```bash
bash scripts/gen-ontology-index.sh
```

You will commit all four files. Run all commands again after each change to the
YAML. If other ontologies extend the one that you change, their files can change too:
use `--all --path ontologies` in place of the file name, with and without `--context`.

### 4. Validate locally

Validate before you open the pull request. The corpus repo's CI runs the same
validators on every pull request (the `validate-ontologies` job in `ci.yml`, see
step 6), so a failure you do not catch here fails the pull request there.

The validators are in this repo's `scripts/` directory and check every
`ontologies/*.ontology.yaml`, so your new file validates against the real
`mif-base` and `shared-traits` parents. The schema is not kept in this repo:
fetch it from its `$id` first, as CI does. Run from the root of this repo:

```bash
curl -fsSL -o /tmp/ontology.schema.json \
  https://mif-spec.dev/schema/ontology/ontology.schema.json

ONTOLOGY_SCHEMA_PATH=/tmp/ontology.schema.json python3 scripts/validate-ontologies.py
python3 scripts/validate-namespaces.py
python3 scripts/check-jsonld.py
bash scripts/gen-ontology-index.sh --check
```

`validate-ontologies.py` checks each `*.ontology.yaml` against
`ontology.schema.json` (resolvable `$id`
`https://mif-spec.dev/schema/ontology/ontology.schema.json`), plus `subtype_of`
subsumption integrity across the whole corpus. It also checks that each ontology
in `extends` is in the corpus, that no `extends` chain is a circle, and that your
ontology, or one it `extends`, defines each trait that it uses and each entity type
that a relationship names in `from` or `to`, or a discovery pattern in
`suggest_entity`. A relationship needs a name in lowercase with hyphens, two traits of an
entity type must not define one field differently, two parents must not state one field of a
relationship differently, and a key that the schema does not define is an error.
If you replace an inherited entity type, the inherited subtypes must still require all the
fields that it requires. Entity types and traits must not lead back to themselves through
`subtype_of` or `extends`.
`validate-namespaces.py` checks
the namespace trees: no duplicate namespace key within an ontology, the same
`type_hint` wherever the ontologies of one `extends` chain state one for a namespace
path (one that is left out is inherited), and no `replaces` reference to an undeclared path.
`check-jsonld.py` checks that each `.ontology.jsonld` and each `.context.jsonld` says
what its YAML says, and
`gen-ontology-index.sh --check` that `ontologies/index.json` is up to date. Each
validator prints a success line and exits `0` when clean. Fix anything they
report before you open the pull request;
[CI or release gate failure](https://modeled-information-format.github.io/ontologies/runbooks/ci-gate-failure/)
explains each error.

(`scripts/tests/test_ontology_validation.py` holds the regression tests for the
three scripts. It runs them against its own broken fixtures; it does not check
your submission.)

### 5. Commit the files together

Add a line for your ontology to `CHANGELOG.md` under `[Unreleased]`. Then commit
everything in one change:

```bash
git add ontologies/<your-domain>.ontology.yaml \
        ontologies/<your-domain>.ontology.jsonld \
        ontologies/<your-domain>.context.jsonld \
        ontologies/index.json \
        CHANGELOG.md
git commit -m "feat(ontologies): add the <your-domain> ontology"
```

The YAML and the JSON-LD are the same model read two ways, and the index lists them;
CI rejects a pull request where one of the generated files is missing or out of date.

### 6. Open a pull request

```bash
git push origin add-<your-domain>-ontology
```

A Git hook builds the site before the push, which takes a few minutes.

Open a pull request against `main`, with the commit message as its title. Describe the domain, the `id` and `version`,
and which parent ontologies it extends.

The corpus pipeline is the org's attested release architecture. On a pull
request to `main` it validates the ontologies, builds the site and runs the
supply-chain security gates:

| Gate (job) | Workflow | What it checks |
| --- | --- | --- |
| `pin-check` | `ci.yml` | Every `uses:` is pinned to a full 40-character commit SHA |
| `lint` | `ci.yml` | Repository hygiene (TODO/FIXME marker scan) |
| `validate-workflows` | `ci.yml` | Workflow YAML is well-formed (`actionlint`) |
| `validate-ontologies` | `ci.yml` | The regression tests of the scripts and of the site, then `validate-ontologies.py`, `validate-namespaces.py` and `check-jsonld.py` from step 4, against every `ontologies/*.ontology.yaml`, and the check of `ontologies/index.json` |
| `build` | `ci.yml` | The documentation site builds |
| `style-gate` | `style-gate.yml` | The organization's style guide |
| `sast` | `quality-gates.yml` | Static analysis (CodeQL) |
| `sca` | `quality-gates.yml` | Dependency vulnerabilities (OSV) |
| `trivy` | `quality-gates.yml` | IaC and license scan (Trivy) |

The `posture` gate (Scorecard, in `quality-gates.yml`) runs on push to `main` and
weekly, not on the pull request. Every action these workflows call is SHA-pinned,
and `pin-check` fails the build if any reference is a tag or branch instead of a
commit SHA. Of these gates, `validate-ontologies` is the one that inspects your
ontology. It runs the validators from step 4, so run them locally first.

### 7. Review and merge

A maintainer reviews the pull request and merges it to `main`. Your ontology is
now in the corpus source tree, but not yet released.

### 8. Release the corpus

The corpus publishes when a maintainer pushes a `vX.Y.Z` tag, which triggers the
attested release pipeline (`release.yml`): build, attest provenance and SBOM,
fail-closed verification, then a tag-gated publish. Follow
[Release the corpus](https://modeled-information-format.github.io/ontologies/runbooks/release-the-corpus/) for the procedure.

Your ontology is submitted: authored, generated, validated, committed with its
projection, reviewed, merged, and released.

## Submission checklist

- [ ] `ontologies/<your-domain>.ontology.yaml` is present, with `extends`
      declared (the parents your entity types compose from).
- [ ] No namespace begins its base type with an underscore: write `semantic`,
      `episodic`, and `procedural`, as the folders are named. A test in
      `scripts/tests/test_ontology_validation.py` fails otherwise. See
      [Base-type namespaces without the underscore](https://modeled-information-format.github.io/ontologies/adr/adr-006-base-type-namespaces-without-underscore/).
- [ ] `ontologies/<your-domain>.ontology.jsonld` and `<your-domain>.context.jsonld` are
      regenerated and committed beside the YAML.
- [ ] `ontologies/index.json` is regenerated and committed too.
- [ ] `CHANGELOG.md` has a line for your ontology under `[Unreleased]`.
- [ ] No `pack.json`, no per-ontology directory, and no per-ontology README; the
      submission is the three flat files, the index, and the changelog line only.
- [ ] `validate-ontologies.py`, `validate-namespaces.py`, `check-jsonld.py` and
      `gen-ontology-index.sh --check` pass.
- [ ] Pull request gates are green.

## Related

- [Add a domain ontology](https://modeled-information-format.github.io/ontologies/how-to/add-a-domain-ontology/): the authoring recipe for
  the ontology you submit here.
- [Ontology corpus](https://modeled-information-format.github.io/ontologies/reference/ontology-corpus/): what the corpus contains and
  how its ontologies are organized.
- [Base-type namespaces without the underscore](https://modeled-information-format.github.io/ontologies/adr/adr-006-base-type-namespaces-without-underscore/):
  the decision behind the names of the base-type namespaces.
- [Release the corpus](https://modeled-information-format.github.io/ontologies/runbooks/release-the-corpus/): cutting the `vX.Y.Z`
  tag that publishes a merged submission.
