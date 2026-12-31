<p align="center">
  <img src=".github/social-preview.png" width="860"
       alt="MIF Ontology Corpus: a shared, growing set of ontologies. A machine-cyan typed base (mif-base's knowledge triad and the shared-traits mixins) that domain ontologies extend, fanning out as human-amber nodes for software-security, scientific, regenerative-agriculture, and more, with a dashed plus-new node showing the corpus is still growing.">
</p>

# MIF Ontology Corpus

[![CI](https://github.com/modeled-information-format/ontologies/actions/workflows/ci.yml/badge.svg)](https://github.com/modeled-information-format/ontologies/actions/workflows/ci.yml)
[![Quality gates](https://github.com/modeled-information-format/ontologies/actions/workflows/quality-gates.yml/badge.svg)](https://github.com/modeled-information-format/ontologies/actions/workflows/quality-gates.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Docs](https://img.shields.io/badge/docs-ontology%20corpus-blue.svg)](https://modeled-information-format.github.io/ontologies/)

The central, growing corpus of ontologies for the **Modeled Information Format
(MIF)**. An ontology here is one model read two ways: the `*.ontology.yaml` a
person reads and the `*.ontology.jsonld` a parser resolves. It types MIF
concepts so a fact recorded in one domain means the same thing everywhere it
travels.

A domain does not invent its own vocabulary. It `extends` a shared base and adds
only what is its own.

**New here?** Start with [the ontology model](docs/explanation/ontology-model.md)
for the why, then [author your first ontology](docs/tutorials/author-your-first-ontology.md)
for the how.

## What's in the corpus

Every ontology is three flat files under `ontologies/`: the `<name>.ontology.yaml` a
person reads, the generated `<name>.ontology.jsonld` a parser resolves, and the generated
`<name>.context.jsonld`, the JSON-LD context for concepts that use the ontology.

| Layer | Files | What it is |
| --- | --- | --- |
| Base | [`mif-base.ontology.yaml`](ontologies/mif-base.ontology.yaml) | The knowledge triad (`semantic`, `episodic`, `procedural`) and the core traits `timestamped`, `confidence`, `provenance` |
| Shared traits | [`shared-traits.ontology.yaml`](ontologies/shared-traits.ontology.yaml) | Cross-domain trait mixins (`located`, `measured`, `auditable`, `lifecycle`, and more) every domain can compose |
| Intermediate bases | [`mif-generic`](ontologies/mif-generic.ontology.yaml), [`engineering-base`](ontologies/engineering-base.ontology.yaml), [`research`](ontologies/research.ontology.yaml), [`agriculture`](ontologies/agriculture.ontology.yaml), [`clinical-health-base`](ontologies/clinical-health-base.ontology.yaml), [`physical-science-base`](ontologies/physical-science-base.ontology.yaml) | Supertypes that several domains share. `mif-generic` adds generic entity types, and `engineering-base` builds on it |
| Domain ontologies | [`ontologies/*.ontology.yaml`](ontologies/) | The domain ontologies, including `software-security`, `scientific`, `regenerative-agriculture`, `regulatory-legal`, and `trend-analysis` |

The full catalog, with the version and parents of every ontology, is in the
[corpus reference](docs/reference/ontology-corpus.mdx), which also lists the base
namespaces and the shared traits.

Each release is published as files at `https://mif-spec.dev/ontologies/`:
`index.json`, every `<name>.ontology.yaml`, `<name>.ontology.jsonld` and
`<name>.context.jsonld`, and one folder per release. This repository's site publishes the same files; the
[published addresses](docs/reference/ontology-corpus.mdx#published-addresses)
are listed in the corpus reference.

## How the model fits together

A domain ontology declares what it builds on, then defines its own entity types
by composing inherited traits:

```yaml
ontology:
  id: my-farm
  version: "0.1.0"
  extends:
    - mif-base        # the namespace triad + core traits
    - shared-traits   # the cross-domain mixins

entity_types:
  - name: field
    base: semantic
    traits: [bounded, measured, seasonal]   # inherited from shared-traits
    schema:
      required: [name, acres, farm_id]
      properties:
        acres: { type: number }
```

Namespaces, entity types, traits, relationships, and discovery patterns are
inherited through `extends` (MIF specification, §10.8.7): an ontology can use an
entity type its parents declare. See
[the ontology model](docs/explanation/ontology-model.md) for the reasoning, and
[ADR-006](docs/adr/ADR-006-base-type-namespaces-without-underscore.md) for why
base-type namespaces are written without an underscore. The older form,
`_semantic/entities`, is still read and means the same.

A MIF concept then names the ontology it conforms to:

```yaml
ontology:
  id: my-farm
  version: "0.1.0"
namespace: semantic/entities
```

## Documentation

Organized by [Diátaxis](https://diataxis.fr/): learning, tasks, reference, and
understanding.

| Mode | Document |
| --- | --- |
| Tutorial | [Author your first ontology](docs/tutorials/author-your-first-ontology.md) |
| How-to | [Add a domain ontology](docs/how-to/add-a-domain-ontology.md) · [Submit an ontology](docs/how-to/submit-an-ontology.md) |
| Reference | [Ontology corpus reference](docs/reference/ontology-corpus.mdx) |
| Explanation | [The ontology model](docs/explanation/ontology-model.md) |
| Runbooks | [Release the corpus](docs/runbooks/release-the-corpus.md) · [Diagnose a CI gate failure](docs/runbooks/ci-gate-failure.md) |
| Decisions | [ADR-006: base-type namespaces without the underscore](docs/adr/ADR-006-base-type-namespaces-without-underscore.md) · [ADR-005: the ontologies site publishes the corpus](docs/adr/ADR-005-ontologies-site-publishes-the-corpus.md) · [all decisions](docs/adr) |

## Contributing

New ontologies and improvements are welcome. The
[submission guide](docs/how-to/submit-an-ontology.md) walks the full path: author,
validate, open a PR, pass the gates, and release.
[CONTRIBUTING.md](CONTRIBUTING.md) lists what to change where and the checks to
run before you open a pull request.

## CI backbone

Releases ride the org's **attested release pipeline**: every published artifact
carries SLSA provenance and an SBOM, every security gate verdict is signed, and
publication is fail-closed on verification. The mechanics live in
[the attested pipeline](docs/explanation/attested-pipeline.md) and the
[gates reference](docs/reference/gates.md); the operational steps are the
[release runbook](docs/runbooks/release-the-corpus.md).

## License

[MIT](LICENSE).
