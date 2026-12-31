---
id: c2392ca7-de11-4d8d-826b-0f1a2cfd1481
type: episodic
created: '2026-06-30T12:00:00Z'
modified: '2026-12-30T00:00:00Z'
namespace: changelog/ontology-corpus
title: Changelog
tags:
  - changelog
  - release-notes
  - ontology-corpus
temporal:
  '@type': TemporalMetadata
  validFrom: '2026-06-30T00:00:00Z'
  recordedAt: '2026-06-30T12:00:00Z'
relationships:
  - type: relates-to
    target: docs/reference/ontology-corpus.mdx
ontology:
  '@type': OntologyReference
  id: mif-docs
  version: 1.0.0
  uri: https://mif-spec.dev/ontologies/mif-docs
entity:
  name: Ontology Corpus
  entity_type: changelog
---

# Changelog

All notable changes to the MIF ontology corpus are recorded here. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the corpus
versions on [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Individual ontologies carry their own `version` in their YAML `ontology:` block;
this file tracks the corpus as a whole.

## [Unreleased]

### Changed

- **`mif-docs` 1.3.0** lets a `design-spec` start a `realized-by` relationship. The route
  `kiro-traceability` goes from a design to its task plan that way, but the check refused such a
  relationship. Nothing else in it changes.
- `scripts/validate-namespaces.py` names a base-type namespace without the underscore in its
  messages: `semantic/x`, also where the ontology writes `_semantic/x`. Both forms are still
  read as one namespace, and neither fails or gives a warning.
- **Every ontology writes a base-type namespace without the underscore:** `semantic/decisions`,
  not `_semantic/decisions`. The names follow the folders of a bundle. `mif-base` 2.2.0 declares
  `semantic`, `episodic` and `procedural`, and 26 more ontologies suggest paths in this form.
  Each of the 27 has a new minor version. What they say is the same as before, because both
  forms are one namespace. In the JSON-LD files, the address of such a namespace changes with
  its name: `mif:namespace/semantic` in place of `mif:namespace/_semantic`. A document or an
  ontology that writes the older form stays valid. The visibility prefixes `_public`,
  `_shared`, `_local` and `_system` keep their underscore.
- ADR-006 records this decision and replaces ADR-001, which chose the underscore. The pages
  and the examples show the form without it.

## [0.7.0] - 2026-12-30

### Added

- Each ontology has a JSON-LD context, `ontologies/<name>.context.jsonld`. With it, the
  attributes and relationships of a concept keep their own address in RDF instead of being
  lost. The site serves it beside the ontology, and `scripts/check-jsonld.py` checks it.
- The `.ontology.jsonld` files list the attributes of the ontology under `attributes`, each
  with its address.
- `scripts/validate-ontologies.py` reports a trait, an entity type at an end of a
  relationship, or one that a discovery pattern suggests, that neither the ontology
  nor one it extends defines. It also reports a parent under `extends` that is not
  in the corpus, ontologies that extend each other in a circle, an id that two
  files share, and a file whose name is not `<id>.ontology.yaml`. A missing or empty `ontologies/`
  folder now fails too
  ([#155](https://github.com/modeled-information-format/ontologies/issues/155)).
- `scripts/validate-ontologies.py` also reports the name of a relationship that no document
  can use, two traits of an entity type that define one field differently, two parents that
  state one field of a relationship differently, and a key that MIF's schema does not
  define. The ontology examples in the documentation go through all of its checks
  ([#156](https://github.com/modeled-information-format/ontologies/issues/156)).
- `scripts/validate-ontologies.py` also reports an entity type that replaces an inherited
  one and requires a field that an inherited subtype does not, and entity types or traits
  that lead back to themselves, also across a chain of ontologies.
- `scripts/check-jsonld.py` reports a `.ontology.jsonld` file that is missing, has
  no YAML, or does not say what its YAML says. CI runs it, and now also checks
  that `ontologies/index.json` matches the ontology files.

### Changed

- The folder of a corpus release on the site never changes. Before, the folder of the newest
  release got `README.md` and `index.json` only when the next release came out. Now it has all
  its files from the beginning.
- **In every `.ontology.jsonld`, a relationship has another `@id`.** This is breaking for a
  tool that reads the RDF. `mif:relationship/<name>` is now
  `https://mif-spec.dev/ns/ontology/<id>/relationship/<name>`, with the id of the ontology
  that first defines it. The nine core relationships have their MIF terms, such as
  `mif:Uses`. Before, relationships of different ontologies with one name had one address.
  The YAML files, their versions and all valid documents stay the same. The files come from
  the generator of MIF 1.7.0.
- **`engineering-base` 0.4.0** extends `mif-generic`, which defines the
  `technology` type that its `depends-on-component` relationship names. The eight
  ontologies that build on `engineering-base` therefore inherit `concept`,
  `person`, `organization`, `technology`, and `file`. Three of them extended
  `mif-generic` already. If an ontology of your own extends `engineering-base` or one
  of the eight and declares a type with one of these names, its type replaces the
  inherited one. If it also inherits such a type from another parent, the definition
  that is read last applies: the parents are read in the order of `extends`, and one
  that is reached twice only at its first place (MIF section 10.8.7). If you keep your
  own copies of ontologies, `engineering-base` now also needs `mif-generic`.
- **34 relationships in 14 ontologies are renamed: hyphens replace the underscores.** This
  is breaking for a tool that reads the old names, such as `funded_by`, and there is no
  period in which both names exist. No valid MIF document uses an old name, because the
  specification (section 8.1.1) allows no underscore in the type of a relationship. Each ontology gets a new minor version:

  | Ontology | Version | Relationships |
  | --- | --- | --- |
  | `biology-research-lab` | 0.2.0 | `funded-by`, `uses-protocol`, `covered-by`, `collaborates-with`, `cites-grant`, `uses-sample`, `uses-equipment` |
  | `cardiology` | 0.2.0 | `occurs-within` |
  | `data-engineering` | 0.6.0 | `governed-by` |
  | `fitness` | 0.2.0 | `occurs-within` |
  | `heliophysics` | 0.2.0 | `measured-by` |
  | `non-ionizing-radiation` | 0.2.0 | `bounded-by` |
  | `platform-engineering` | 0.2.0 | `extends-portal`, `bound-to` |
  | `regenerative-agriculture` | 0.4.0 | `located-on`, `part-of`, `certified-by`, `supplies-to` |
  | `regenerative-agriculture-research` | 0.8.0 | `has-part` |
  | `regulatory-legal` | 0.4.0 | `applies-in`, `governed-by`, `has-jurisdiction-in` |
  | `scientific` | 0.5.0 | `uses-method`, `has-sample`, `measured-on`, `uses-instrument` |
  | `software-engineering` | 0.9.0 | `caused-by` |
  | `software-security` | 0.5.0 | `attributed-to`, `mitigates-threat` |
  | `trend-analysis` | 0.5.0 | `matures-into`, `placed-on`, `projected-as`, `shaped-by`, `incorporated-in` |

  One of the new names can make a valid document fail: `part-of` is also a core type of
  MIF. A document that uses `regenerative-agriculture` could use it between any two types.
  Now the ontology limits it: from `field` or `animal`, to `farm` or `herd`. Use
  `relates-to` for other ends
  ([#156](https://github.com/modeled-information-format/ontologies/issues/156)).
- **`clinical-health-base` 0.1.3** names `occurs-within` in a comment by its new name.
  Nothing else in it changes.
- `platform-engineering` 0.2.0 and `software-engineering` 0.9.0 also correct
  comments that said a relationship may name a type from outside the `extends`
  chain.
- **`observability` 0.4.2** corrects its opening comment on where its types are declared.
  Nothing else in it changes. `software-security` 0.5.0 corrects its own too.
- **`mif-docs` 1.2.0**, a version that was never released before, extends
  `shared-traits`, which defines the `versioned` and `documented` traits that its document types use. Documents of those types
  may now carry `version`, `changelog`, `documentation_url`, and `readme_path`. All
  four are optional, but one that is there must have the form that the trait gives.
  If you keep your own copies of ontologies, `mif-docs` now also needs
  `shared-traits`.
  It also sets `discovery.enabled: true`. By the MIF specification (section 10.8.7),
  the setting of the ontology in use decides for its inherited patterns too, and the
  default is `false`. A tool that follows this rule can now suggest namespaces
  for documents that use `mif-docs`, from the 19 patterns that it inherits from `mif-base`.
  It also has a new document type, `process-document`, for a business process document
  or a standard operating procedure.
- **`mif-docs` 1.2.0** also defines the 19 document types that templates of the `mif-docs`
  plugin already name, and that no ontology defined: `academic-paper`, `briefing-note`,
  `business-plan`, `clinical-study-report`, `competitive-quadrant-report`,
  `compliance-audit-report`, `computing-paper`, `engineering-report`, `executive-summary`,
  `humanities-essay`, `humanities-paper`, `legal-memorandum`, `market-research-report`,
  `pentest-report`, `regulatory-disclosure`, `special-publication`, `sustainability-report`,
  `systematic-review`, and `trend-analysis-report`. A document of one of these types
  passes a check against its ontology when that is `mif-docs` 1.2.0 or later.
- `scripts/validate-namespaces.py` accepts a namespace that an ontology declares again
  without a `type_hint`: it is inherited. Different ones in one `extends` chain still
  fail, which is stricter than MIF. That now includes two parents that do not extend each
  other, and paths that differ only in the underscore, such as `semantic/x` and
  `_semantic/x`. A namespace whose `replaces` names itself fails now too.
- The documentation states the settled MIF rules on `extends` (specification sections
  10.8.6 and 10.8.7, newer than MIF 1.6.0). A trait declared again replaces the inherited
  one as a whole; the corpus reference said that their fields combine. A relationship
  declared again changes only the fields that it states. Discovery patterns are
  inherited, `enabled` and `confidence_threshold` are not.
- **The RDF form of every ontology changes.** All 30 `.ontology.jsonld` files are
  generated again, with MIF 1.7.0. This is breaking for RDF queries:
  - The `schema` of an entity type and the `fields` of a trait are now one JSON value
    each, under `mif:entitySchema` and `mif:hasField`. An RDF query can no longer
    reach a single field in them. Read the field from that JSON value, or from the
    YAML.
  - The files name no XML Schema types, so the confidence threshold becomes a double
    instead of a decimal.
  - A discovery pattern's identifier now holds the ontology's id, as in
    `mif:pattern/agriculture/0`. Before, all ontologies shared the same ones.
  - The files now also carry `extends`, as an ordered list under `mif:extends`, and
    `mif-base` its `content_patterns` and `file_patterns`, as one JSON value each
    under `mif:contentPatterns` and `mif:filePatterns`.
  - `enterprise-architecture`, which strict JSON-LD processors rejected, is now valid
    for them too.

  This alone raises no ontology's `version`, because it changes no YAML file: the
  version of the corpus tells the two forms apart.

### Fixed

- A run of `release.yml` that is started by hand signs, attests, publishes, and
  republishes nothing, on any ref. Before this, one that was started on a version tag
  published a release. A dry run on a branch no longer attests or verifies either. To
  repeat a release that failed, re-run the run that the tag started.

## [0.6.0] - 2026-12-25

### Changed

- The documentation states the MIF 1.6.0 rule on `extends` (specification
  section 10.8.7): an ontology inherits the entity types of every ontology in
  its chain, as well as their traits and relationships; an entity type it
  declares under the same name replaces the inherited one as a whole; and a
  chain may be any depth. The corpus README, the repository README, the
  ontology model, the corpus reference, the how-to and the tutorial said that
  entity types are not inherited. The same pages now say that the
  `type_hint` of an inherited namespace path cannot be overridden, as
  `scripts/validate-namespaces.py` enforces, and that an incompatible entity
  type needs a name of its own
  ([#151](https://github.com/modeled-information-format/ontologies/issues/151)).
  No ontology changed.

### Added

- **`mif-base` 2.1.0** declares the relationship `conflicts-with`: symmetric,
  from and to any type. The MIF specification lists `ConflictsWith` among its
  core relationship types, and the base ontology did not declare it, so a
  bundle that used it had no declaration to validate against.
  An ontology that extends `mif-base` and declares a `conflicts-with` of its
  own now redeclares a base name: its declaration overrides the base one for
  its chain (specification section 10.8.5), which narrows the core type to its
  endpoints. Rename it, as `enterprise-architecture` did with
  `conflicts-with-constraint`. No ontology in this corpus is affected.
- The site publishes the released corpus files under its `/ontologies/` path,
  at the same paths and with the same bytes as `https://mif-spec.dev/ontologies/`:
  `index.json`, each `<name>.ontology.yaml` and `<name>.ontology.jsonld`, one
  folder per corpus release, the `latest/` and `v0/` aliases, and `README.md`.
  The files come from this repository's releases, each verified with
  `gh attestation verify` at build time (`scripts/vendor-corpus.py`). Drafts
  and pre-releases are not published. The build fails if a corpus file is
  missing or would replace a page of the site (`scripts/check-corpus-dist.py`,
  run in CI and before each deploy). No ontology changed. The decision is
  ADR-005, which replaces the single-publisher part of ADR-004.
- `release.yml` has a `republish-site` job: after a release is published it
  starts `deploy.yml` with the tag, so the site serves the new release.
- `npm run build` needs the `gh` command, signed in, and Python 3.12 or later.
- The home page links to the ontology registry: an "Ontology registry" action
  beside "MIF home" and "Specification", and a "Registry" section with links
  to the catalog and to `https://mif-spec.dev/ontologies/index.json`, and the
  address pattern of the ontology files.
- The catalog on the corpus reference page is generated at build time from the
  released `index.json`: the corpus releases and aliases, and one row per
  released ontology (30 at corpus release 0.5.1) with its version, what it
  extends, and links to its `.yaml` and `.jsonld` files at
  `https://mif-spec.dev/ontologies/`. It replaces a hand-written table that
  listed 18 ontologies. The build fails if the index is not staged.

### Changed

- **Release workflow**: the `notify-mif` job is removed. It sent the MIF
  repository an `ontology-corpus-released` event for a deploy that MIF no
  longer has (MIF #392). This repository's site publishes the corpus files at
  `https://mif-spec.dev/ontologies/`, through the `republish-site` job.

- `docs/reference/ontology-corpus.md` is now `ontology-corpus.mdx`, so that it
  can hold the generated catalog. Its page address is unchanged. Links and
  `relationships` targets that named the file now name the `.mdx` file. The
  hand-written `extends` table on that page is removed: the catalog has an
  `Extends` column.
- The repository follows the org
  [style guide](https://github.com/modeled-information-format/.github/blob/main/STYLE-GUIDE.md).
  Decision records moved from `docs/decisions/NNNN-*.md` to
  `docs/adr/ADR-NNN-*.md`: ADR-0001 to ADR-0004 are now ADR-001 to ADR-004, and
  each keeps its number. `docs/tutorial/` is now `docs/tutorials/`. The site
  redirects each old page address to the new one. Earlier entries below keep the
  four-digit numbers they were written with.
- The site is built with Astro 7.5.3 and Starlight 0.43.4, and its stylesheet
  is the org's canonical `mif-brand.css`, held as a locked copy. The home page
  mark follows the light and dark themes.
- `agriculture`, `cardiology`, `clinical-health-base`, `fitness`,
  `physical-science-base` and `research` 0.1.1 → 0.1.2: references to the
  moved decision record now read `docs/adr/ADR-003-research-and-agriculture-base-layers.md`
  and "ADR-003". The change is in header comments, in two `prior_art` notes
  (`cardiology`, `fitness`) and in one field description
  (`physical-science-base`, also in its JSON-LD). No type, trait, field or
  relationship changed: a record that was valid under 0.1.1 is valid under
  0.1.2. Regenerated the six JSON-LD files and `ontologies/index.json`.

### Fixed

- `docs/how-to/submit-an-ontology.md` and `docs/runbooks/release-the-corpus.md`
  said CI does not validate ontologies and that the validators are not in this
  repo. CI runs them (`validate-ontologies` in `ci.yml`), and they are in
  `scripts/`. Both pages now say what is run from where.
  `docs/how-to/add-a-domain-ontology.md`, `docs/explanation/ontology-model.md`
  and `docs/tutorials/author-your-first-ontology.md` repeated the claim and are
  corrected the same way. The explanation also said MIF mirrors this corpus; it
  vendors a released corpus at deploy time and keeps no committed mirror.

### Added

- `CONTRIBUTING.md`, `.editorconfig`, the org's canonical `.markdownlint.json`,
  the site favicon, and the `style-gate` check on pull requests.

## [0.5.1] - 2026-12-12

### Fixed

- `enterprise-architecture` 0.4.0 → 0.4.1: `ears_patterns` on `constraint` no
  longer carries `uniqueItems: true`. It holds the EARS pattern of each
  statement, in the order of `statements`, as `modalities` beside it holds each
  statement's modality, so a constraint with two statements of the same pattern
  repeats the value. Its description now says so. A record that was valid under
  0.4.0 is valid under 0.4.1. Regenerated `ontologies/index.json`.
  0.4.1 also carries the corrected header comment, which names the document
  `id` as the stable identifier of a record.

## [0.5.0] - 2026-12-02

Breaking: `mif-base` 2.0.0 changes the relationship keys `relates_to` and
`derived_from` (and their JSON-LD IRIs), and several domain ontologies rename or
remove relationships; see Changed.

### Added

- `enterprise-architecture` (0.4.0, `extends: [mif-base, shared-traits,
  engineering-base, regulatory-legal]`): five entity types for the business
  architecture and constraint domain — `business-capability` (level, parent, tier,
  strategic classification, status), `value-stream`, `value-stage`, `standard`
  (an external standard or specification that a constraint rests on), and
  `constraint` (EARS statements with their patterns, constraint type, hardness,
  status, capability scope, authority, exception path, and verification points).
  Relationships `constrains` / `constrained-by`, `nested-in` / `has-part`,
  `supports`, `realized-by-component` (to `engineering-base` components), `imposed-by` (to
  `regulatory-legal` acts, obligations, contracts, and authorities, to standards, and
  to `engineering-base` policies), and
  `implemented-by` (to policies, controls, and architectural decisions). A
  constraint links to an obligation rather than subtyping it, since architectural,
  temporal, and interoperability constraints have no legal bearer. The
  capability record also carries its boundary (`includes`, `excludes`),
  performance measures, supporting applications and their fit, information,
  performing organizations, investment, risks, and review; the constraint record
  carries its consequence, validity, review triggers, per-statement modality, rule
  kind, scope dimensions, and acceptance criteria. Nine further entity types give
  the model what it is read against: `stakeholder`, `goal`, `course-of-action`,
  `resource`, `role`, `organization-unit`, `business-process`,
  `information-concept`, and `data-object`, in the new namespaces `motivation`,
  `organization`, `information`, and `processes`. Relationships `performed-by`,
  `owned-by`, `confirmed-by`, `uses-information`, `represents`, `exercises`,
  `requires-resource`, `contributes-to`, `changes`, `delivers-value-to`,
  `concerns`, `conflicts-with-constraint`, `refines`, `bounded-by`, `flows-to`, and
  `flows-from` connect them to capabilities, value streams, and constraints. Every
  attribute beyond the core is optional. The content is the EA Practice Starter
  Kit's vendored 0.3.2 without its header paragraph on version history, and with
  two relationships renamed so they no longer narrow MIF core types
  (SPECIFICATION.md §8.2): `part-of` is now `nested-in`, and `conflicts-with` is
  now `conflicts-with-constraint`, each with the same `from` and `to`. A document
  that still writes `part-of` or `conflicts-with` stays valid under the core
  type, without the enterprise-architecture endpoint constraint. Generated the
  matching `.ontology.jsonld` projection and `ontologies/index.json` entry.

### Changed

- Each relationship name is now declared once across any `extends` chain, so an
  ontology that extends several others no longer has one declaration of a name
  hide another (SPECIFICATION.md §10.8.5 lets a later ontology override an earlier
  one). The general relationships live in `mif-base`; an extending ontology narrows
  an endpoint through `subtype_of` or declares a relationship under its own name.
- `mif-base` 1.0.0 → 2.0.0 (breaking: the relationship keys and their JSON-LD IRIs
  `mif:relationship/relates_to` and `mif:relationship/derived_from` change, so a
  tool, pin, or ontology outside this corpus keyed on them must update):
  `relates_to` is now `relates-to` and `derived_from` is now `derived-from`, the kebab-case tokens a document writes in
  `relationships[].type` (SPECIFICATION.md §8.1.1). The schema pattern for that
  field rejects underscores, so no valid document used the old spellings. These
  are the core types `RelatesTo` and `DerivedFrom` (SPECIFICATION.md §8.2).
- `engineering-base` 0.2.0 → 0.3.0: removes `derived_from` (artifact to artifact),
  which now resolves to `mif-base` `derived-from`. `depends_on` is now
  `depends-on-component`, with the same description, `from`, and `to`, so it no
  longer collides with `mif-docs` `depends-on` in an ontology that extends both.
- `mif-docs` 1.0.0 → 1.1.0: removes `relates-to`, `supersedes`, and `derived-from`,
  which redeclared `mif-base` names with narrower endpoints. `depends-on` is
  unchanged. The
  discovery traversals that follow `supersedes` and `derived-from` resolve to
  `mif-base`.
- `software-engineering` 0.7.0 → 0.8.0: removes `supersedes`, which redeclared the
  `mif-base` name.
- `regenerative-agriculture-research` 0.6.0 → 0.7.0: removes `relates_to`, a copy
  of the `mif-base` declaration.
- `scientific` 0.3.0 → 0.4.0: removes `produces`, `tests`, and `funded-by`, which
  repeated `research` relationships, and `funded_by` and `reports_in`, underscore
  spellings of `research`'s `funded-by` and `reports-in`. Every endpoint
  type is already a `subtype_of` the `research` endpoint (`method` of
  `research-procedure`, `measurement` of `observation`, `research-investigation`
  of `inquiry`, `hypothesis` of `proposition`, `research-funding` of
  `funding-instrument`, `research-publication` of `scholarly-output`), so the same
  edges stay valid.
- `data-engineering` 0.4.0 → 0.5.0: `implements` is now `implements-data-design`
  and `governs` is now `governs-data`, with the same description, `from`, and `to`.
  Their endpoints (`data-platform`, `storage-architecture`, `pipeline-pattern`,
  `data-governance-policy`, `data-product`) are not subtypes of the
  `engineering-base` endpoints, so they keep a name of their own.
- `enterprise-architecture` is added at 0.4.0. An unreleased 0.1.0 draft, which
  the EA Practice Starter Kit vendored, named `realized-by-component` as
  `realized-by`; the rename keeps it from colliding with `mif-docs` `realized-by`
  in an ontology that extends both.
- Removes the `# Compatible with:` header comment from `biology-research-lab`
  (0.1.0 → 0.1.1), `mif-docs`, `psycholinguistics` (0.2.0 → 0.2.1),
  `regenerative-agriculture` (0.3.0 → 0.3.1), `regenerative-agriculture-research`,
  `shared-traits` (1.0.0 → 1.0.1), and `software-security` (0.4.0 → 0.4.1). No
  tool read these comments, several named versions that no longer existed, and
  each ontology's `extends` list already records what it builds on. The patch
  bumps keep each version tied to one `index.json` hash.
- Removes the `# Version:` and `# Last Updated:` header comments from the 23
  ontologies that carried them. They repeated the `ontology.version` field and
  the git history, and most had drifted (for example `software-security` said
  0.1.0 at 0.4.0). Patch bumps, so each version keeps one `index.json` hash:
  `agriculture`, `cardiology`, `clinical-health-base`, `cosmology`, `fitness`,
  `health`, `heliophysics`, `non-ionizing-radiation`, `physical-science-base`,
  `plasma-physics`, `platform-engineering`, and `research` 0.1.0 → 0.1.1, and
  `observability` 0.4.0 → 0.4.1. The other ten already change version in this
  release.
- Regenerated the JSON-LD projection of each changed ontology with the current MIF
  projector, which also adds the `aliases`, `exemplars`, and `negative_examples`
  context terms, and regenerated `ontologies/index.json`.

## [0.4.0] - 2026-07-06

### Added

- Curated `negative_examples` for 59 entity types across 8 packs (`data-engineering`
  0.4.0, `engineering-base` 0.2.0, `market-research` 0.4.0, `mif-generic` 1.1.0,
  `observability` 0.4.0, `software-engineering` 0.7.0, `software-security` 0.4.0,
  `trend-analysis` 0.4.0): 234 human-reviewed near-miss phrases sourced from the
  ranked confusion-pair export of a 666-finding reference corpus (mif-rs#34/#35),
  each grounded in real finding content and targeting a specific gold/top1
  confusion pair. Per MIF ADR-020, these are decision-boundary content only, never
  concatenated into a type's positive embedding document. Regenerated the matching
  `.ontology.jsonld` projections and `ontologies/index.json` for the 8 touched
  packs. Closes #39.

## [0.3.0] - 2026-07-04

### Added

- `heliophysics` (0.1.0, `extends: [physical-science-base]`): 10 entity types
  for the space-weather domain — geomagnetic storms, solar flares, coronal
  mass ejections, solar-terrestrial coupling, the Kp/Dst geomagnetic indices,
  GOES X-ray flare flux, geomagnetically induced currents, aurora
  observations, NOAA G/S/R severity-scale alert levels, and monitoring
  platforms (GOES, ACE/DSCOVR, INTERMAGNET). Grounded in PACS 91.25.-r,
  96.50.-e, 96.60.-j, GFZ Potsdam (Kp), WDC Kyoto (Dst), NOAA GOES/SWPC, NERC
  TPL-007-4 / IEEE C57.163-2016, and the OVATION/Aurorasaurus aurora sources.
- `non-ionizing-radiation` (0.1.0, `extends: [physical-science-base,
  clinical-health-base]`): 8 entity types for non-ionizing EMF exposure —
  power-frequency and RF/microwave exposure sources and quantities (including
  specific absorption rate), regulatory exposure limits, IARC
  carcinogenicity-hazard classifications, and clinical/epidemiological
  exposure/health-outcome findings. Grounded in ICNIRP (2010/2020), IEEE
  C95.1-2019, FCC 47 CFR 1.1310, and IARC Monographs Vol. 102 and Vol. 80.

### Fixed

- `heliophysics.ontology.yaml`'s header comment referenced an internal
  authoring context that did not belong in the corpus; replaced with a plain
  statement of the coverage gap the ontology closes. Comment-only fix, no
  schema or entity change. Closes #36.

## [0.2.2] - 2026-07-04

### Added

- `clinical-health-base` (0.1.0) and `physical-science-base` (0.1.0)
  intermediary base layers (both `extends: [research]`): `clinical-record-subject`,
  `clinical-encounter`, `clinical-observation`, and `diagnostic-classification-entry`
  under `clinical-health-base`; `classification-scheme-entry` and
  `physical-quantity` under `physical-science-base`.
- Five domain ontologies extending those bases: `cardiology`, `health`, and
  `fitness` (0.1.0 each, `extends: [clinical-health-base]`); `plasma-physics`
  and `cosmology` (0.1.0 each, `extends: [physical-science-base]`).
- 75 grounded entity types across the five domain packs, sourced from WHO
  ICD-11/ICF, HL7 FHIR, LOINC, SNOMED CT, ACSM, the Compendium of Physical
  Activities, Open mHealth, PACS, IAU, IVOA, and the Unified Astronomy
  Thesaurus.

### Fixed

- Subtype `required`-field substitutability violations pre-dating this
  release in `scientific` (8), `regenerative-agriculture` (3),
  `regenerative-agriculture-research` (4), and `observability` (2): a
  subtype's `required` set now includes every field its parent requires,
  either by renaming a true naming synonym to the parent's field name or by
  adding a genuinely distinct field the child never modeled. Closes #26.
- `health`'s own `observation` entity type collided with
  `research.ontology.yaml`'s own `observation` type once resolved through
  `health`'s extends chain, both projecting to the same global JSON-LD id
  (`mif:entityType/observation`) with incompatible schemas. Renamed to
  `fhir-observation`.
- The `patient` discovery pattern in `health.ontology.yaml` suggested a
  namespace path declared under the wrong cognitive-triad branch
  (`_semantic/health-clinical-record` instead of the actual
  `_episodic/health-clinical-record`), a broken discovery-routing path.

### Changed

- `scientific` (0.2.1 -> 0.3.0), `regenerative-agriculture` (0.2.0 -> 0.3.0),
  `regenerative-agriculture-research` (0.4.0 -> 0.5.0), and `observability`
  (0.1.0 -> 0.2.0) each take a minor version bump for the field renames
  above: breaking for a consumer that re-vendors and still reads the old
  field name, so a patch bump would understate the change.

## [0.2.1] - 2026-06-30

Re-cut of the burned `v0.2.0` tag (the 0.2.0 immutable release was deleted);
no functional changes from 0.2.0. See [0.2.0] below for the full release notes.

## [0.2.0] - 2026-06-30

### Added

- `platform-engineering` (0.1.0) domain ontology (extends `engineering-base`):
  `developer-portal` and `portal-plugin` (both `subtype_of` `component`),
  `software-template`, `golden-path`, and `portal-integration` (whose
  `integration_category` differentiates identity / scm / cloud / observability /
  incident / security / ci-cd / infrastructure / ticketing bindings).
- `agriculture` and `research` base-layer ontologies (ADR-0003): shared
  supertypes for the agricultural and research domain families.
- Machine-readable `index.json` ontology registry for on-demand vendoring.
- Object+SHA vendoring index (ADR-0002): per-ontology `version`, `file`,
  `sha256`, and `extends[]` closure, so consumers can locate, pin-verify, and
  resolve ancestors.
- MIF-baseline governance configs (CODEOWNERS, branch protection, security
  policy).

### Changed

- Documentation site upgraded from Astro 6 / Starlight 0.40 to Astro 7 /
  Starlight 0.41.
- Trivy license scan adopts the centralized org-wide accepted-license policy.

## [0.1.0] - 2026-06-30

### Added

- Base ontology `mif-base` (1.0.0): the knowledge-triad namespaces `_semantic`,
  `_episodic`, `_procedural` and the core traits `timestamped`, `confidence`,
  `provenance`.
- `shared-traits`: cross-domain trait mixins (`lifecycle`, `located`, `measured`,
  `auditable`, and more) that domain ontologies compose by `extends`.
- Intermediate base ontologies `engineering-base` (shared engineering supertypes)
  and `mif-generic` (always-on generic entity types).
- 13 domain ontologies: `biology-research-lab`, `data-engineering`,
  `market-research`, `mif-docs`, `observability`, `psycholinguistics`,
  `regenerative-agriculture`, `regenerative-agriculture-research`,
  `regulatory-legal`, `scientific`, `software-engineering`, `software-security`,
  `trend-analysis`.
- Committed `*.ontology.jsonld` projection beside every `*.ontology.yaml`, so
  the parser-facing reading is versioned and reviewable alongside the YAML.
- Documentation set organized by Diátaxis: a getting-started tutorial, how-to
  guides for adding and submitting an ontology, the corpus reference, the
  ontology-model explanation, two operational runbooks, and ADR 0001.
- Astro + Starlight documentation site.
- Brand assets: the repository social preview at `.github/social-preview.svg`
  and its rendered `.png`.

### Changed

- Relicensed the repository under MIT.

[Unreleased]: https://github.com/modeled-information-format/ontologies/compare/v0.7.0...HEAD
[0.7.0]: https://github.com/modeled-information-format/ontologies/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/modeled-information-format/ontologies/compare/v0.5.1...v0.6.0
[0.5.1]: https://github.com/modeled-information-format/ontologies/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/modeled-information-format/ontologies/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/modeled-information-format/ontologies/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/modeled-information-format/ontologies/compare/v0.2.2...v0.3.0
[0.2.2]: https://github.com/modeled-information-format/ontologies/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/modeled-information-format/ontologies/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/modeled-information-format/ontologies/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/modeled-information-format/ontologies/releases/tag/v0.1.0
