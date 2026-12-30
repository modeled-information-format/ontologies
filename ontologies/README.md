---
id: dd393c31-6c92-4ebf-8fef-9752e79274c3
type: semantic
created: '2026-06-30T12:00:00Z'
modified: '2026-12-30T00:00:00Z'
namespace: reference/ontology-corpus
title: MIF Ontologies
tags:
  - reference
  - ontology
  - corpus
temporal:
  '@type': TemporalMetadata
  validFrom: '2026-06-30T00:00:00Z'
  recordedAt: '2026-06-30T12:00:00Z'
  ttl: P1Y
relationships:
  - type: relates-to
    target: ../docs/reference/ontology-corpus.mdx
ontology:
  '@type': OntologyReference
  id: mif-docs
  version: 1.0.0
  uri: https://mif-spec.dev/ontologies/mif-docs
entity:
  name: MIF Ontologies
  entity_type: reference-document
---

# MIF Ontologies

This directory contains ontology definitions for the Modeled Information Format.

## Base Ontology

### mif-base.ontology.yaml

The base ontology defines the namespace hierarchy for the three base knowledge types (MIF §4.2).

**Important:** Namespace paths use an underscore prefix (`_semantic`, `_episodic`, `_procedural`) to distinguish base type namespaces from domain-specific namespaces. This convention ensures consistent namespace identification across implementations.

```text
_semantic/             # Facts, concepts, relationships
├── decisions/         # Architectural choices, rationale
├── knowledge/         # APIs, context, learnings, security
├── preferences/       # Settings and preferences
└── entities/          # Entity definitions

_episodic/             # Events, experiences, timelines
├── incidents/         # Production issues, postmortems
├── sessions/          # Debug sessions, work sessions
└── blockers/          # Impediments, issues

_procedural/           # Step-by-step processes
├── runbooks/          # Operational procedures
├── patterns/          # Code conventions, testing
└── migrations/        # Migration steps, upgrades
```

## Trait Inheritance

Ontologies can inherit traits from other ontologies using the `extends` field:

```yaml
ontology:
  id: my-domain
  version: "1.0.0"
  extends:
    - mif-base        # Core traits (timestamped, confidence, provenance)
    - shared-traits   # Cross-domain traits (lifecycle, auditable, located, etc.)
```

### Core Traits (mif-base)

The base ontology defines foundational traits:

| Trait | Description | Fields |
|-------|-------------|--------|
| `timestamped` | Creation/update timestamps | `created_at`, `updated_at` |
| `confidence` | Confidence score for freshness and validity tracking | `confidence` (0.0-1.0) |
| `provenance` | Source tracking | `source`, `author` |

### Shared Traits (shared-traits)

Cross-domain reusable traits for industry ontologies:

| Category | Traits |
|----------|--------|
| Lifecycle | `lifecycle`, `renewable` |
| Compliance | `auditable`, `certified`, `regulated` |
| Geographic | `located`, `bounded` |
| Stakeholder | `owned`, `contactable` |
| Financial | `budgeted`, `transactional` |
| Temporal | `scheduled`, `seasonal` |
| Measurement | `measured`, `scored` |
| Classification | `categorized`, `tagged` |
| Asset | `inventoried`, `maintainable` |
| Quality | `reviewed`, `quality_controlled` |
| Provenance | `cited`, `dated`, `versioned`, `documented`, `timeline`, `stakeholders`, `attributed` |

Domain ontologies compose these traits into entity types:

```yaml
entity_types:
  - name: soil-profile
    base: semantic
    traits:
      - measured      # From shared-traits
      - timestamped   # From mif-base
    schema:
      properties:
        organic_matter_percent: { type: number }
```

### Inheritance Semantics

When an ontology declares `extends`, the following inheritance rules apply. They are those of the MIF specification (§10.8.7), except where one is called a rule of this corpus.

1. **Traits**: All traits from parent ontologies become available to entity types in the child ontology. A trait the child declares under the same name replaces the inherited one as a whole, also for the inherited entity types that use it; their fields are not merged. To add a field and keep the others, declare a trait with a new name that `extends` the inherited one.

2. **Relationships**: Relationship type definitions are inherited. When the child declares one again, each field is decided by itself: what the child states holds, and what it leaves out is inherited. An empty `from` or `to` is a statement and removes the inherited limit.

3. **Namespaces**: Parent namespace hierarchies are inherited. Child ontologies can:
   - Add sibling namespaces at any level
   - Add child namespaces to inherited parents
   - Declare an inherited namespace again to override its `description`; what it leaves out is inherited

   Child ontologies cannot remove or rename an inherited namespace, and must not change its `type_hint`: all ontologies of a chain that state a `type_hint` for a path must state the same. The `type_hint` rule is one of this corpus, which `scripts/validate-namespaces.py` checks; in MIF, the nearest ontology that states a `type_hint` decides.

4. **Discovery Patterns**: Parent discovery patterns are inherited, and the child's own patterns add to them. A child pattern with the same text, for the same purpose (content or file paths), replaces the inherited one with all that it suggests. `enabled` and `confidence_threshold` are not inherited: those of the ontology in use hold for all its patterns, and the defaults are `false` and 0.8. An ontology without `enabled: true` therefore suggests nothing.

5. **Entity Types**: Entity types are inherited. A child ontology can use an entity type that an ontology in its `extends` chain declares, without declaring it again. An entity type the child declares under the same name replaces the inherited one as a whole; their fields are not merged. A chain of `extends` may be any depth. In this corpus, give an incompatible type a name of its own instead: the JSON-LD projection gives every entity type the id `mif:entityType/<name>`, so two definitions of one name collide there (`health` names its type `fhir-observation` for this reason).

#### Inheritance Order

When multiple ontologies are listed in `extends`, they are processed in order:

```yaml
extends:
  - mif-base        # Processed first
  - shared-traits   # Processed second (its entity types and traits replace those of the same name)
```

The order decides between entity types of the same name, and between traits of the same
name: the later one applies. It does not decide where two parents that do not extend each
other state one field of a relationship differently. That is a conflict until the child
states the value itself. If they state different `type_hint` values for one namespace path,
this corpus requires a change in one of the parents. Two traits with different names that define one field
differently are an error in an entity type that uses both, unless the entity type defines
the field itself (MIF §10.8.6).

## Using Ontologies

### Namespace Paths

A concept classifies itself with a hierarchical `namespace` path in its
frontmatter. MIF §10.1 defines the general form as `{root}/{scope}+[/{session}]`,
where the root is an organization name or a reserved `_` prefix (§10.2). For
ontology-typed concepts the root is usually a base-type prefix (`_semantic`,
`_episodic`, `_procedural`) followed by a child namespace the declared ontology
defines or inherits.

Examples:

- `_semantic/decisions`
- `_procedural/patterns`

> **Namespace is not a storage path:** MIF §3.3 recommends (SHOULD) one directory
> per base type in a bundle (`semantic/`, `episodic/`, `procedural/`, optionally
> with nested subdirectories), and directory placement is independent of the
> frontmatter `namespace`. Where an implementation keeps its bundles is
> implementation-defined.

### Namespace Selection

Choose namespaces based on the kind of knowledge a concept records:

| Knowledge | Namespace | Description |
|-----------|-----------|-------------|
| Architectural choices | `_semantic/decisions` | Why we chose X over Y |
| API/technical facts | `_semantic/knowledge` | How X works |
| Component definitions | `_semantic/entities` | What X is |
| Production issues | `_episodic/incidents` | When X broke |
| Debug sessions | `_episodic/sessions` | Work session notes |
| Blockers/impediments | `_episodic/blockers` | What's blocking progress |
| Operational procedures | `_procedural/runbooks` | How to deploy X |
| Code conventions | `_procedural/patterns` | How we write X |
| Upgrade steps | `_procedural/migrations` | How to migrate to X |

## Declaring Ontology in Concepts

MIF concepts can explicitly declare which ontology they conform to using the `ontology` field (MIF §4.3):

### YAML Frontmatter (Markdown)

```yaml
---
id: 550e8400-e29b-41d4-a716-446655440000
type: semantic
created: 2026-01-26T10:00:00Z
ontology:
  id: regenerative-agriculture
  version: "0.4.0"
  uri: https://mif-spec.dev/ontologies/regenerative-agriculture.ontology.yaml
namespace: _semantic/entities
---
```

### JSON-LD

```json
{
  "@context": [
    "https://mif-spec.dev/schema/context.jsonld",
    "https://mif-spec.dev/ontologies/regenerative-agriculture.context.jsonld"
  ],
  "@type": "Concept",
  "@id": "urn:mif:550e8400-e29b-41d4-a716-446655440000",
  "conceptType": "semantic",
  "created": "2026-01-26T10:00:00Z",
  "timestamp": "2026-01-26T10:00:00Z",
  "ontology": {
    "@type": "OntologyReference",
    "id": "regenerative-agriculture",
    "version": "0.4.0",
    "uri": "https://mif-spec.dev/ontologies/regenerative-agriculture.ontology.yaml"
  },
  "namespace": "_semantic/entities",
  "content": "..."
}
```

The second context gives the attributes and relationships of the ontology their addresses in
RDF; without it, attributes that MIF does not know are lost (MIF §14.3).

The JSON-LD form is the derived projection of the Markdown concept (MIF §6.1):
`@type` is `Concept`, `@id` is `urn:mif:` followed by the full frontmatter `id`
UUID, the frontmatter `type` surfaces as `conceptType`, and `timestamp` mirrors
`modified` (or `created` when there is no `modified`). The v0.1 terms `Memory` and
`memoryType` remain defined for backward compatibility only; new documents use
`Concept` and `conceptType` (MIF §14).

### OntologyReference Fields

| Field | Required | Description |
|-------|----------|-------------|
| `id` | Yes | Ontology identifier (must match `ontology.id` in definition) |
| `version` | No | Semantic version (e.g., "1.0.0") |
| `uri` | No | URL to the ontology definition file |

## Domain ontologies

Domain ontologies are flat `ontologies/<name>.ontology.yaml` files beside the base
ontologies (`mif-base`, `shared-traits`, `engineering-base`, `mif-generic`), each
with a committed `.ontology.jsonld` projection and `.context.jsonld`. Some domains are parents too:
`research`, `agriculture`, `clinical-health-base`, `physical-science-base`, and
`regulatory-legal`. For the full catalog, see the
[ontology corpus reference](../docs/reference/ontology-corpus.mdx).

## Creating Custom Ontologies

1. Create a `<name>.ontology.yaml` file in your project's `.mif/ontologies/`
   directory (project ontologies; a per-user location such as
   `~/.mif/ontologies/` is also resolved, MIF §10.8.5):

   ```text
   .mif/ontologies/my-project.ontology.yaml
   ```

2. Define custom namespaces, entity types, and discovery patterns:

   ```yaml
   ontology:
     id: my-project
     version: "1.0.0"

   namespaces:
     features:
       description: "Product features"
       type_hint: semantic

   entity_types:
     - name: feature
       base: semantic
       schema:
         required: [name, status]
         properties:
           name: { type: string }
           status: { type: string, enum: [planned, active, deprecated] }
   ```

## JSON-LD Generation

Each `*.ontology.yaml` has a committed `*.ontology.jsonld` projection beside it for
semantic-web interoperability. The projections are generated from the YAML by the
`modeled-information-format/MIF` spec repo's generator, not by tooling in this
repository. Use an up-to-date `main` of MIF: the generator of MIF 1.6.0 and
before leaves out keys such as `extends`. From the root of this
repository:

```bash
python3 /path/to/MIF/scripts/yaml2jsonld.py ontologies/<name>.ontology.yaml
python3 /path/to/MIF/scripts/yaml2jsonld.py --context ontologies/<name>.ontology.yaml
```

The second command writes `<name>.context.jsonld`, the JSON-LD context for concepts that
use the ontology. It needs MIF 1.7.0 or later. An ontology passes its names on to those
that extend it, so after a change generate all files again: use `--all --path ontologies`
in place of the file name.

Then regenerate the index:

```bash
bash scripts/gen-ontology-index.sh
```

Commit the regenerated `.jsonld` files and `index.json` alongside any `.yaml` change. CI
rejects a pull request where one of them is out of date.
[Submit an ontology](https://modeled-information-format.github.io/ontologies/how-to/submit-an-ontology/)
has every step.
