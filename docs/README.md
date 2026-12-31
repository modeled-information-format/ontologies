---
id: a17da02e-b644-5417-bca3-bd1a0541d60f
type: semantic
created: '2026-06-30T12:00:00Z'
modified: '2026-12-31T00:00:00Z'
namespace: reference/ontology-corpus
title: Documentation Index
tags:
  - reference
  - index
  - documentation
temporal:
  '@type': TemporalMetadata
  validFrom: '2026-06-30T00:00:00Z'
  recordedAt: '2026-06-30T12:00:00Z'
  ttl: P1Y
relationships:
  - type: relates-to
    target: reference/ontology-corpus.mdx
  - type: relates-to
    target: explanation/ontology-model.md
ontology:
  '@type': OntologyReference
  id: mif-docs
  version: 1.0.0
  uri: https://mif-spec.dev/ontologies/mif-docs
entity:
  name: Documentation Index
  entity_type: reference-document
---

# MIF ontology corpus, documentation

Documentation for the `modeled-information-format/ontologies` corpus, organized by
[Diátaxis](https://diataxis.fr/) type. It covers the ontologies themselves and the
attested release pipeline that ships them.

---

## Tutorial

Learning-oriented. Start here if you are new to authoring ontologies.

| Tutorial | Summary |
|---|---|
| [Author your first ontology](https://modeled-information-format.github.io/ontologies/tutorials/author-your-first-ontology/) | Write a small domain ontology by hand that extends `mif-base` and `shared-traits`, declares a namespace, and composes inherited traits into one entity type |

## How-to guides

Task-oriented. Follow these to accomplish a specific goal.

| Guide | Summary |
|---|---|
| [Add a domain ontology](https://modeled-information-format.github.io/ontologies/how-to/add-a-domain-ontology/) | Add a new flat `ontologies/<name>.ontology.yaml`, generate its JSON-LD projection, and validate it |
| [Submit an ontology](https://modeled-information-format.github.io/ontologies/how-to/submit-an-ontology/) | The end-to-end contribution path: branch, author, validate, open a PR, pass the gates, and release |
| [Instantiate with Copier](https://modeled-information-format.github.io/ontologies/how-to/instantiate-with-copier/) | Stand up a new project from the underlying template and pull future improvements with `copier update` |

## Reference

Information-oriented. Consult these for exact facts.

| Reference | Summary |
|---|---|
| [Ontology corpus reference](https://modeled-information-format.github.io/ontologies/reference/ontology-corpus/) | The full catalog of ontologies, the namespace triad, the trait catalog, the ontology file schema, and conformance rules |
| [Quality gates and workflows](https://modeled-information-format.github.io/ontologies/reference/gates/) | The workflows that check and release (`ci.yml`, `style-gate.yml`, `quality-gates.yml`, `release.yml`, `dast.yml`): jobs, triggers, predicate types, and verification commands |

## Explanation

Understanding-oriented. Read these for the reasoning behind the design.

| Explanation | Summary |
|---|---|
| [The ontology model](https://modeled-information-format.github.io/ontologies/explanation/ontology-model/) | Why the corpus is shared and central, how one model is read by a person and a parser, and the reasoning behind the triad, trait composition, and the names of the base namespaces |
| [The attested pipeline model](https://modeled-information-format.github.io/ontologies/explanation/attested-pipeline/) | The build, attest, verify, publish invariant and why publication is fail-closed |

## Runbooks

Operational procedures for maintainers.

| Runbook | Summary |
|---|---|
| [Release the corpus](https://modeled-information-format.github.io/ontologies/runbooks/release-the-corpus/) | Cut a versioned, attested release by pushing a SemVer tag through the pipeline |
| [CI or release gate failure](https://modeled-information-format.github.io/ontologies/runbooks/ci-gate-failure/) | Diagnose and clear a red check on a pull request or release tag, ontology validation included |

## Decisions

| ADR | Summary |
|---|---|
| [ADR-001: underscore-prefixed base namespaces](https://modeled-information-format.github.io/ontologies/adr/adr-001-underscore-prefixed-base-namespaces/) | Replaced by ADR-006. Why the base namespaces had a leading underscore until 2026-12-31 |
| [ADR-002: the hash-pinned index](https://modeled-information-format.github.io/ontologies/adr/adr-002-object-keyed-hash-pinned-vendoring-index/) | Why `index.json` is keyed by ontology and holds a hash of each file |
| [ADR-003: research and agriculture layers](https://modeled-information-format.github.io/ontologies/adr/adr-003-research-and-agriculture-base-layers/) | Why domains share the `research` and `agriculture` base ontologies |
| [ADR-004: attested vendoring](https://modeled-information-format.github.io/ontologies/adr/adr-004-build-time-attested-ontology-vendoring/) | Why the released files are downloaded and verified when the site is built |
| [ADR-006: base-type namespaces without the underscore](https://modeled-information-format.github.io/ontologies/adr/adr-006-base-type-namespaces-without-underscore/) | Why the corpus writes `semantic`, `episodic`, and `procedural`, and still reads the older form |
| [ADR-005: the ontologies site publishes the corpus](https://modeled-information-format.github.io/ontologies/adr/adr-005-ontologies-site-publishes-the-corpus/) | Why this repository's site, not MIF, publishes the corpus files at `/ontologies/…`; amends ADR-004 |

---

For consumer-facing verification instructions see [`SECURITY.md`](https://github.com/modeled-information-format/ontologies/blob/main/SECURITY.md).
For the org-wide attestation architecture and ecosystem concepts see the
[modeled-information-format docs](https://modeled-information-format.github.io/docs/).
