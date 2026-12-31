---
id: 529c70a5-3c47-46f6-94ab-fe1a32270170
type: semantic
created: '2026-12-31T00:00:00Z'
modified: '2026-12-31T00:00:00Z'
namespace: decisions/ontology-corpus
title: Base-Type Namespaces Without the Underscore
tags:
  - adr
  - accepted
  - namespaces
  - conventions
temporal:
  '@type': TemporalMetadata
  validFrom: '2026-12-31T00:00:00Z'
  recordedAt: '2026-12-31T00:00:00Z'
relationships:
  - type: supersedes
    target: ADR-001-underscore-prefixed-base-namespaces.md
  - type: relates-to
    target: ../explanation/ontology-model.md
  - type: relates-to
    target: ../reference/ontology-corpus.mdx
ontology:
  '@type': OntologyReference
  id: mif-docs
  version: 1.0.0
  uri: https://mif-spec.dev/ontologies/mif-docs
entity:
  name: Base-Type Namespaces Without the Underscore
  entity_type: decision-record
---

# ADR-006: Base-Type Namespaces Without the Underscore

## Status

accepted

Author: project owner. Decided 2026-12-30, with two further points on 2026-12-31.

This record replaces
[ADR-001](https://modeled-information-format.github.io/ontologies/adr/adr-001-underscore-prefixed-base-namespaces/).

## Context

### Background and Problem Statement

The base ontology of the Modeled Information Format (MIF), `mif-base`, defines three
top-level namespaces for the knowledge triad: declarative knowledge, time-bound
records, and step-by-step processes. ADR-001 gave them a leading underscore:
`_semantic`, `_episodic`, and `_procedural`. A document then said where it belongs
with a path such as `_semantic/decisions`.

Three things have changed since ADR-001:

- **The folders never had the underscore.** A bundle keeps its documents under
  `semantic/`, `episodic/`, and `procedural/`. So a folder `semantic/` and a
  namespace `_semantic/` stood side by side in one bundle.
- **Both forms mean the same.** MIF ADR-030 decided that `semantic/x` and
  `_semantic/x` are one namespace, and that tools must treat them as equal
  (SPECIFICATION.md, section 10.2). The underscore therefore no longer tells a
  base namespace from a domain namespace: a domain that writes `semantic` writes
  the base namespace.
- **Most of the corpus already declared the other form.** Before this record,
  25 of the 30 ontologies here declared a root `semantic`, `episodic`, or
  `procedural` without the underscore, and suggested paths with it. Only
  `mif-base`, `observability`, and `platform-engineering` declared a root with
  the underscore.

The owner decided on 2026-12-30 that a namespace never begins its base type with
an underscore. The names follow the folders. The decision for the specification is
in [MIF issue 444](https://github.com/modeled-information-format/MIF/issues/444),
and for this repository in
[issue 175](https://github.com/modeled-information-format/ontologies/issues/175).

### Current Limitations

- An author reads `semantic/` in the folder tree and `_semantic/` in the
  ontology, and cannot tell which one to write.
- One ontology could hold both forms: a root `semantic` in `namespaces`, and
  `_semantic/…` in `suggest_namespace`.
- The messages of `scripts/validate-namespaces.py` showed the form with the
  underscore, also for an ontology that wrote the other one.

## Decision Drivers

### Primary Decision Drivers

- When an author writes a namespace, the path shall be the same as the folder
  that holds the document.
- When a document or an ontology uses the older form, it shall stay valid and
  mean the same as before.

### Secondary Decision Drivers

- The corpus shall write one form only, so that a reader sees one convention.
- A message of a check shall show the form that an author is to write.

## Considered Options

### Option 1: Keep the underscore (ADR-001 as written)

`mif-base` goes on declaring `_semantic`, `_episodic`, and `_procedural`.

- **Pro:** Nothing changes in this repository.
- **Con:** The namespace and the folder stay different. The underscore marks
  nothing since MIF ADR-030, because both forms are one namespace.

#### Risk Assessment

- *Technical:* Low. Tools read both forms.
- *Schedule:* None.
- *Ecosystem:* Medium. Authors go on meeting two forms, and the specification
  recommends one that the owner does not want.

### Option 2: Write the form without the underscore, and read both (chosen)

Every ontology here declares and suggests `semantic`, `episodic`, and
`procedural`. A path in the older form is still read, and means the same.

- **Pro:** One form in the corpus, the same as the folders. No published
  document or released ontology becomes invalid.
- **Con:** Each ontology that used the older form gets a new version. Tools must
  go on treating both forms as equal for as long as older documents exist.

#### Risk Assessment

- *Technical:* Low. The checks in this repository compared both forms as one
  already, and tests show both.
- *Schedule:* Low. The change is made once, by a script, in 27 files.
- *Ecosystem:* Low. A consumer that compares paths as plain text, against the
  specification, sees another spelling.

### Option 3: Write the form without the underscore, and refuse or warn of the other

As Option 2, but a check fails or warns when it meets `_semantic`.

- **Pro:** Older documents are found and changed sooner.
- **Con:** Published documents and released ontologies of other people begin to
  fail or to warn, without a change on their side.

#### Risk Assessment

- *Technical:* Low.
- *Schedule:* Medium. Every consumer has to change its documents.
- *Ecosystem:* High. A valid document becomes a failing or a noisy one.

## Decision

Adopt **Option 2**.

1. **The form to write has no underscore.** `mif-base` declares `semantic`,
   `episodic`, and `procedural`. Every ontology in the corpus declares and
   suggests namespaces in this form: in `namespaces`, in `replaces`, and in the
   `namespace`, `namespaces`, and `suggest_namespace` of its discovery patterns.
2. **The older form is only read.** `_semantic/x` means `semantic/x`. No check in
   this repository fails on it or warns of it (owner, 2026-12-31). An ontology of
   somebody else that extends `mif-base` and writes `_semantic` still passes
   `scripts/validate-namespaces.py`.
3. **The visibility prefixes keep their underscore** (owner, 2026-12-31).
   `_public`, `_shared`, `_local`, and `_system` are reserved names and no base
   types. This record does not change them.
4. **Messages show the form to write.** `scripts/validate-namespaces.py` names a
   path without the underscore, whichever form the ontology wrote.
5. **Each ontology that changes gets a new minor version.** What the ontology
   says is the same as before, because both forms are one namespace. Only its
   spelling changes.

## Consequences

### Positive

- A namespace is the same as the folder of the document.
- The corpus holds one form. Before, one ontology could hold both.
- Documents and ontologies in the older form stay valid.

### Negative

- 27 ontologies get a new version, with no change in meaning.
- In the JSON-LD files, the address of a base namespace changes with its name:
  `…/namespace/semantic` in place of `…/namespace/_semantic`. A consumer that
  compares these addresses as text has to read both.
- Tools must keep the rule that both forms are equal.

### Neutral

- A base namespace and a domain namespace are no longer told apart by the first
  character. MIF ADR-030 had already ended that: a domain cannot define a
  namespace `semantic` of its own, because that name is the base namespace.
- ADR-001 stays in the repository as the record of the earlier decision.

## Decision Outcome

The decision meets its drivers. An author writes the path of the folder (primary
driver one). The older form is read as before, and tests show both forms resolving
against `mif-base` (primary driver two). The corpus writes one form, and a test
fails if an ontology here declares or suggests the other (secondary driver one).
The messages of the namespace check show the form to write (secondary driver two).

## Related Decisions

- [ADR-001: Underscore-Prefixed Base-Type Namespaces](https://modeled-information-format.github.io/ontologies/adr/adr-001-underscore-prefixed-base-namespaces/):
  replaced by this record.
- MIF ADR-030, which made both forms one namespace, and MIF ADR-005, which chose
  the prefix for the specification. Their change is in
  [MIF issue 444](https://github.com/modeled-information-format/MIF/issues/444).

## Links

- [`mif-base.ontology.yaml`](https://mif-spec.dev/ontologies/mif-base.ontology.yaml): the
  `namespaces:` block that declares `semantic`, `episodic`, and `procedural`.
- [The MIF ontology model](https://modeled-information-format.github.io/ontologies/explanation/ontology-model/): how the triad and
  inheritance fit together.
- [Ontology corpus reference](https://modeled-information-format.github.io/ontologies/reference/ontology-corpus/): the namespace and
  trait catalog.

## More Information

Two things show whether the corpus follows this record:

- `python3 scripts/tests/test_ontology_validation.py` fails if an ontology under
  `ontologies/` declares or suggests a namespace that begins with `_semantic`,
  `_episodic`, or `_procedural`.
- `python3 scripts/validate-namespaces.py` passes, and its tests show that an
  ontology in the older form resolves against `mif-base`.

## Audit

- 2026-12-31: **Compliant.** `mif-base` 2.2.0 declares `semantic`, `episodic`,
  and `procedural`. No ontology in the corpus declares or suggests the older
  form. The published files change with the next release of the corpus.
