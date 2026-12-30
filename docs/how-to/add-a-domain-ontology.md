---
id: a6334c9d-e908-5403-8cce-27450d0a6c17
type: procedural
created: '2026-06-30T12:00:00Z'
modified: '2026-12-30T00:00:00Z'
namespace: how-to/ontology-corpus
title: Add a Domain Ontology to the Corpus
tags:
  - how-to
  - ontology
  - mif
temporal:
  '@type': TemporalMetadata
  validFrom: '2026-06-30T00:00:00Z'
  recordedAt: '2026-06-30T12:00:00Z'
  ttl: P1Y
relationships:
  - type: relates-to
    target: ../reference/ontology-corpus.mdx
  - type: relates-to
    target: ../tutorials/author-your-first-ontology.md
  - type: relates-to
    target: ./submit-an-ontology.md
ontology:
  '@type': OntologyReference
  id: mif-docs
  version: 1.0.0
  uri: https://mif-spec.dev/ontologies/mif-docs
entity:
  name: Add a Domain Ontology to the Corpus
  entity_type: how-to-guide
---

# Add a domain ontology to the corpus

You have a domain the corpus does not yet cover and a set of entity types you
want to model. This guide adds one ontology to `ontologies/`. The corpus is
flat: each ontology is a single `<name>.ontology.yaml` source file with a
committed `<name>.ontology.jsonld` projection and `<name>.context.jsonld` beside it, all directly under
`ontologies/`. Your ontology declares `extends:`, so you define only what is
specific to your domain and inherit the rest from the foundations.

The running example is a `customer-support` ontology. Substitute your own
`<name>` (lowercase, hyphenated) throughout. MIF is the Modeled Information
Format.

## Prerequisites

- A working clone of `modeled-information-format/ontologies` (this repo).
- A clone of the sibling `modeled-information-format/MIF` spec repo, which holds
  the projector this repo does not vendor. Use an up-to-date `main`: the
  projector of MIF 1.6.0 and before leaves out keys such as `extends`, and CI then
  rejects the file.
  Update it with `git -C /path/to/MIF pull`. Its Python deps:
  `pip install pyyaml jsonschema`.
- Python 3.12 or later and Node.js, with this repo's dependencies installed, for the
  validators in this repo's `scripts/` directory:
  `pip install --require-hashes -r scripts/requirements.txt` and `npm ci`.
- [`yq` version 4 by mikefarah](https://github.com/mikefarah/yq) and `jq`,
  for the index of the corpus.
- Familiarity with the base model: the knowledge triad (`_semantic`,
  `_episodic`, `_procedural`), core traits, and trait inheritance via `extends`.
  See [the ontology model](https://modeled-information-format.github.io/ontologies/explanation/ontology-model/) if you need it.

## 1. Create the ontology file

Each ontology is one flat file under `ontologies/`, named for its `id`:

```bash
touch ontologies/customer-support.ontology.yaml
```

This YAML is the source of record. The matching `customer-support.ontology.jsonld`
and `customer-support.context.jsonld` are generated in step 3 and committed beside it.

## 2. Author the ontology

Declare the `ontology:` header first with `id`, `version`, and `extends`. The
corpus foundations are `mif-base` (the knowledge triad and core traits) and
`shared-traits` (cross-domain trait mixins). Add any domain `namespaces:` under
the inherited triad, then define `entity_types:` that compose inherited traits.

`ontologies/customer-support.ontology.yaml`:

```yaml
ontology:
  id: customer-support
  version: "0.1.0"
  description: "Customer-support domain ontology: tickets, known issues, and escalation procedures"
  schema_url: >-
    https://mif-spec.dev/schema/ontology/ontology.schema.json
  extends:
    - mif-base        # core traits: timestamped, confidence, provenance
    - shared-traits   # cross-domain mixins: lifecycle, owned, scored, tagged, reviewed, and more
# Domain namespaces (added under the inherited base-type triad).
namespaces:
  _semantic:
    type_hint: semantic
    children:
      known_issues:
        description: "Known product defects and workarounds"
        type_hint: semantic
  _episodic:
    type_hint: episodic
    children:
      tickets:
        description: "Support tickets and their handling history"
        type_hint: episodic
# Entity types: domain-specific. Each names its base type and composes
# inherited traits. Entity types of the parents are inherited too (MIF
# specification, section 10.8.7); define here the ones your domain adds. Give a type a name
# no ancestor uses: the JSON-LD projection ids are global (mif:entityType/<name>).
entity_types:
  - name: known-issue
    description: "A recurring product defect with a documented workaround"
    base: semantic
    traits:
      - tagged        # from shared-traits
      - provenance    # from mif-base
    schema:
      required:
        - title
        - workaround
      properties:
        title:
          type: string
        workaround:
          type: string
        affected_versions:
          type: array
          items:
            type: string
  - name: support-ticket
    description: "A single customer support request and its resolution"
    base: episodic
    traits:
      - lifecycle     # from shared-traits: status + status_history
      - owned         # from shared-traits: assignee/steward
      - timestamped   # from mif-base
    schema:
      required:
        - subject
        - channel
      properties:
        subject:
          type: string
        channel:
          type: string
          enum:
            - email
            - chat
            - phone
        resolution:
          type: string
  - name: escalation-runbook
    description: "Step-by-step procedure for escalating a ticket"
    base: procedural
    traits:
      - reviewed      # from shared-traits: review/approval workflow
    schema:
      required:
        - title
        - procedure
      properties:
        title:
          type: string
        procedure:
          type: array
          items:
            type: object
            properties:
              step:
                type: integer
              action:
                type: string
# Relationships and discovery patterns are optional; inherited ones still apply.
# Patterns, inherited ones too, suggest nothing without `discovery: {enabled: true}` here.
relationships:
  resolved-by:
    description: "A ticket is resolved by following a runbook"
    from:
      - support-ticket
    to:
      - escalation-runbook
    symmetric: false
```

The `base` of each entity type is unprefixed (`semantic`, `episodic`,
`procedural`); namespace paths keep the underscore prefix (`_semantic/...`).
Many ontologies in the corpus still declare them without it; do not copy that form.
Write the name of a relationship in lowercase with hyphens: MIF rejects a document
that uses a relationship type with an underscore.
Every name under `traits:` must resolve to a trait defined here or inherited
through the `extends` chain.

## 3. Generate the JSON-LD projection

Project the YAML to JSON-LD with the MIF spec repo's projector. This is the
parser's read of the same model: the same ontology a person reads in YAML and a
parser resolves in JSON-LD. The projector writes `<name>.ontology.jsonld` beside
the source file:

```bash
python3 /path/to/MIF/scripts/yaml2jsonld.py ontologies/customer-support.ontology.yaml
python3 /path/to/MIF/scripts/yaml2jsonld.py --context ontologies/customer-support.ontology.yaml
```

This writes `ontologies/customer-support.ontology.jsonld`, and with `--context` (MIF 1.7.0
or later) `ontologies/customer-support.context.jsonld`, the JSON-LD context for concepts
that use the ontology. Then list the ontology in
`ontologies/index.json`:

```bash
bash scripts/gen-ontology-index.sh
```

Commit the YAML, both JSON-LD files, and the index; every ontology in the corpus carries
its committed projection and context.

## 4. Validate against the ontology schema

The checks are in this repo's `scripts/` directory
(`validate-ontologies.py`, `validate-namespaces.py`, `check-jsonld.py`, and
`gen-ontology-index.sh --check`). They check every `ontologies/*.ontology.yaml`, so your new file validates against
the real `mif-base` and `shared-traits` parents. MIF owns
`ontology.schema.json`, and the schema is not kept in this repo: fetch it from
its `$id` first, as CI does. Run from the root of this repo:

```bash
curl -fsSL -o /tmp/ontology.schema.json \
  https://mif-spec.dev/schema/ontology/ontology.schema.json

ONTOLOGY_SCHEMA_PATH=/tmp/ontology.schema.json python3 scripts/validate-ontologies.py
python3 scripts/validate-namespaces.py
python3 scripts/check-jsonld.py
bash scripts/gen-ontology-index.sh --check
```

A clean exit from all four means the ontology is schema-conformant (`$id`
`https://mif-spec.dev/schema/ontology/ontology.schema.json`), its namespace
trees are consistent across the `extends` chain, its entity-type subsumption
(`subtype_of`) holds across that chain, the chain defines each trait and type
that it names, documents can use the names of its relationships, no definitions
contradict each other, no key is unknown, its JSON-LD says what its YAML says, and the index is up to date.
This repo's CI runs the same four checks on every pull request (the
`validate-ontologies` job in `ci.yml`).

Your ontology is complete. To propose it for inclusion in the published corpus,
follow [Submit an ontology](https://modeled-information-format.github.io/ontologies/how-to/submit-an-ontology/).

## Related

- [Ontology corpus reference](https://modeled-information-format.github.io/ontologies/reference/ontology-corpus/): the catalog of
  ontologies, foundations, and shared traits.
- [Author your first ontology](https://modeled-information-format.github.io/ontologies/tutorials/author-your-first-ontology/): the
  learning-oriented walkthrough.
- [Submit an ontology](https://modeled-information-format.github.io/ontologies/how-to/submit-an-ontology/): open an ontology for inclusion
  in the corpus.
