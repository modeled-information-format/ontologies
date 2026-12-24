---
id: adr-005-ontologies-site-publishes-the-corpus
type: semantic
created: '2026-12-24T00:00:00Z'
modified: '2026-12-24T00:00:00Z'
namespace: decisions/ontology-corpus
title: The Ontologies Site Publishes the Corpus
tags:
  - adr
  - accepted
  - registry
  - vendoring
  - supply-chain
  - deployment
temporal:
  '@type': TemporalMetadata
  validFrom: '2026-12-24T00:00:00Z'
  recordedAt: '2026-12-24T00:00:00Z'
relationships:
  - type: relates-to
    target: ADR-004-build-time-attested-ontology-vendoring.md
  - type: relates-to
    target: ADR-002-object-keyed-hash-pinned-vendoring-index.md
  - type: relates-to
    target: ../reference/ontology-corpus.mdx
ontology:
  '@type': OntologyReference
  id: mif-docs
  version: 1.0.0
  uri: https://mif-spec.dev/ontologies/mif-docs
entity:
  name: The Ontologies Site Publishes the Corpus
  entity_type: decision-record
---

# ADR-005: The Ontologies Site Publishes the Corpus

## Status

accepted

Author: project owner. Decided 2026-12-24.

This record amends
[ADR-004](https://modeled-information-format.github.io/ontologies/adr/adr-004-build-time-attested-ontology-vendoring/).
It replaces one part of ADR-004: who publishes the corpus at `/ontologies/…`.
Everything else ADR-004 decided stands and is listed under Decision.

## Context

### Background and Problem Statement

Documents and tools resolve the ontology corpus at
`https://mif-spec.dev/ontologies/…`: the catalog `index.json`, each
`<name>.ontology.yaml` and `<name>.ontology.jsonld`, one folder per corpus
release, and the `latest/` and `vMAJOR/` aliases. Under ADR-004 and its
companion, MIF ADR-019, the `MIF` repository publishes those addresses. Its
deploy downloads this repository's signed release tarballs, verifies their
attestations, and copies the files into the MIF Pages build.

ADR-004 rejected the alternative, "let the `ontologies` repo self-publish the
served path" (its Option 3), for one reason: `mif-spec.dev` was the domain of
one Pages site, the MIF repository's, and two repositories cannot serve
subpaths of a domain that belongs to one project site. It recorded "the
single-publisher, single-signer, single-apex-domain invariant" with MIF as
"the assembler/signer".

That reason no longer holds. The owner is making `mif-spec.dev` and the org
site `modeled-information-format.github.io` one site: `mif-spec.dev` becomes
the org site's domain. GitHub Pages serves each repository's project site
under the org site's domain at `/<repository>/`. This repository's project
site is therefore what answers at `/ontologies/…` on that domain, and no
other site can publish there.

### Current Limitations

- Once the domain moves, the files MIF's build places under `/ontologies/`
  are not served: GitHub routes that whole path to this repository's site.
  Every corpus address would return 404 unless this site publishes the files.
- Keeping MIF, or the org site, as the publisher would mean copying the
  corpus into a site that cannot serve the path, or moving this repository's
  documentation site somewhere else to free the path.

## Decision Drivers

### Primary Decision Drivers

- No corpus address changes and no served byte changes: `index.json`, every
  ontology file, every release folder and every alias stay at the path they
  have today.
- The fail-closed admission rule of ADR-004 stays: only the verified contents
  of a signed, attested release tarball are published.
- The corpus is published by the site that GitHub serves at the path.

### Secondary Decision Drivers

- The root site should not carry vendoring for a path it does not serve.
- The `index.json` contract of ADR-002 stays one contract, enriched and never
  recomputed.

## Considered Options

### Option 1: MIF stays the publisher (ADR-004 as written)

MIF keeps its vendoring step and stays the only publisher.

- **Pro:** No change to this repository; ADR-004 stands whole.
- **Con:** It stops working when the domain moves. The MIF site no longer
  owns `mif-spec.dev`, and the path is routed to this repository's site.

#### Risk Assessment

- *Technical:* High. Every corpus address returns 404 after the domain moves.
- *Ecosystem:* High. Consumers that fetch `index.json` and verify against it
  fail.

### Option 2: The org root site vendors the corpus

The org site's build vendors the corpus, as MIF's does today.

- **Pro:** One build assembles everything under the domain.
- **Con:** The org site cannot serve `/ontologies/…` while this repository has
  a project site at that path. Freeing the path means renaming this
  repository or moving its documentation. It also adds vendoring to the root
  site for content it does not own.

#### Risk Assessment

- *Technical:* Medium to high. It needs a second move (this site's address)
  on top of the domain move.
- *Ecosystem:* Medium. The documentation addresses of this site would change.

### Option 3: This repository's site publishes the corpus (chosen)

The site build of this repository downloads every release tarball of this
repository, verifies each one as ADR-004 requires, and publishes the files
beside the documentation pages.

- **Pro:** The site GitHub serves at the path is the publisher. No address
  changes. The content owner publishes its own releases, with no cross-repo
  dispatch and no App token: the run's own token reads this repository's
  releases and attestations.
- **Con:** The site build depends on GitHub Releases and the attestation
  service. The vendoring code now lives here.

#### Risk Assessment

- *Technical:* Medium. A build-time network fetch on every build, bounded by
  the fail-closed checks and by leaving the published site as it is when a
  build fails.
- *Ecosystem:* Low. Addresses and bytes are unchanged.

## Decision

Adopt **Option 3**. The project site of `modeled-information-format/ontologies`
publishes the corpus at `/ontologies/…`.

What this replaces in ADR-004:

- **Who publishes.** ADR-004's rejection of its Option 3 and its statement
  that "MIF must remain the assembler/signer" no longer apply. This
  repository's site assembles and publishes the served corpus.
- **The single-publisher invariant, restated.** There is still one publisher
  for the path on the canonical domain: this repository's site. Until
  `mif-spec.dev` moves, MIF's site keeps answering there and this site
  publishes the same bytes at its own address; see Consequences.
- **Freshness triggers.** The site deploys on a push to `main` and when
  `release.yml` starts `deploy.yml` after a release is published
  (`workflow_dispatch`, carrying the tag; the deploy fails unless that release
  is among those it publishes). There is no scheduled deploy for this site.
  ADR-004's `repository_dispatch` to MIF and MIF's scheduled backstop describe
  MIF's deploy and stay in force there for as long as MIF publishes.

What stays from ADR-004, unchanged:

- **Attested releases are the only source.** The published files come from
  the signed `${NAME}-${VERSION}.tar.gz` of each release tag, never from
  `main` and never from a committed copy.
- **The six verifications, fail closed.** Each tarball passes
  `gh attestation verify` for SLSA provenance, the SBOM, the three
  seam-signed gate verdicts (SAST, SCA, IaC and license) and the VEX
  disposition before any of its bytes are published. On any failure the build
  stops before the upload and the site already published stays as it is.
- **The `index.json` contract (ADR-002).** The published `index.json` is the
  target release's attested `{version, file, sha256, extends[]}` core,
  enriched with `canonical`, `yaml`, `versioned`, `versions` and `aliases`.
  The core is never recomputed. `canonicalBase` stays
  `https://mif-spec.dev/ontologies/`.
- **Signer.** The attestations are made by this repository's `release.yml`
  and the org's reusable signing workflows, as before.
- **Uniform vendoring.** Every ontology, `mif-base` and `shared-traits`
  included, is published the same way from the same tarball.
- **No committed mirror.** The staged files are build output.

Rules this record adds:

- Drafts and pre-releases are not published.
- The unversioned addresses and `latest/` carry the highest released version.
  Each `vMAJOR/` carries the newest release of that major.
- The build fails if a corpus path is already taken by a page of the site,
  and if the built site lacks any file the index names.
- The site's own home page stays at `/ontologies/`. The generated catalog
  page MIF serves there is not published.

## Consequences

### Positive

- The corpus addresses keep resolving after `mif-spec.dev` moves, with the
  same bytes.
- The content owner publishes its own releases. No cross-repo dispatch and no
  App token stand between a release and its publication.
- The root site carries no vendoring for this path.
- Every pull request builds the corpus into the site and checks it, so a
  change that would break the published addresses fails before merge.

### Negative

- **The site build depends on GitHub Releases and the attestation service on
  every pull request**, not only at deploy. When either is unavailable or
  rate-limited, the `Build site` check fails for reasons unrelated to the
  change under review, and the build takes about two minutes longer.
- **The vendoring logic now lives in this repository**
  (`scripts/vendor-corpus.py`). ADR-004 counted "no new fetch/verify code to
  maintain" as a benefit; that no longer holds here. Until MIF retires
  `scripts/vendor-ontologies.py`, the logic exists in two places, and the two
  already differ (pre-releases, target choice, `vMAJOR` folders). A change to
  what is published must be made in both, or the two sites diverge.
- **Two sites publish the corpus until the domain moves and MIF retires its
  copy.** They read the same tarballs, so the bytes agree, but nothing
  enforces that agreement.
- **No scheduled backstop.** If the start from `release.yml` is missed, the
  unversioned addresses stay on the previous release until `deploy.yml` is
  run by hand or the next push to `main`. ADR-004 relied on a schedule for
  convergence; this site does not have one.
- **The generated human catalog is not published.** MIF's `index.html` at
  `/ontologies/` lists every ontology with its version and links to both
  files. ADR-002 named keeping it as a secondary driver, and MIF ADR-018
  serves the catalog to "two readers". After the move a person reads the
  site's reference page and `index.json` instead.
- **A corpus file and a site page cannot share a path.** A future release
  that adds a top-level file or folder named like a site page fails the
  build until one of them is renamed.

### Neutral

- The `index.json` contract, the address patterns, per-ontology `version`
  semantics and the identity of each file are unchanged.
- MIF ADR-018 and ADR-019 still say MIF serves the path. They are MIF's
  records and are amended there, not here.
- `release.yml`'s `notify-mif` job stays until MIF stops publishing the
  corpus.

## Decision Outcome

The decision meets its drivers. The addresses and bytes are unchanged: every
file the site build publishes was compared with the live
`mif-spec.dev/ontologies/…` address and found identical (primary driver one).
Admission stays fail-closed on the six verifications (primary driver two).
The publisher is the site GitHub serves at the path (primary driver three).
The root site carries no vendoring (secondary driver one), and the index is
enriched, not recomputed (secondary driver two).

The costs accepted are a site build that needs the network on every pull
request, vendoring code to maintain here, and the loss of the generated
catalog page.

## Related Decisions

- [ADR-004: Build-Time, Attestation-Verified Ontology Vendoring](https://modeled-information-format.github.io/ontologies/adr/adr-004-build-time-attested-ontology-vendoring/)
  — amended by this record: the publisher changes; the attested source, the
  verifications, fail-closed admission and the index contract stand.
- [ADR-002: Object-Keyed, Hash-Pinned Ontology Vendoring Index](https://modeled-information-format.github.io/ontologies/adr/adr-002-object-keyed-hash-pinned-vendoring-index/)
  — the index contract this record keeps. Its generated `index.html` catalog
  is no longer published at `/ontologies/`.
- `modeled-information-format/MIF` ADR-018 and ADR-019 — the MIF-side
  records that name MIF as the serving surface. Their amendment is MIF's
  work and is not part of this record.
- `research-harness-template` ADR-0012 (on-demand vendoring) — the consumer
  that reads `https://mif-spec.dev/ontologies/index.json` and verifies each
  file against it. Its contract is unchanged.

## Links

- `scripts/vendor-corpus.py`: downloads, verifies and stages the released
  corpus.
- `scripts/check-corpus-dist.py`: fails the build if the built site lacks a
  file the index names.
- `astro.config.mjs`, the `corpus-files` integration: copies the staged files
  into the build output and refuses to overwrite a site page.
- `.github/workflows/deploy.yml` and the `republish-site` job of
  `.github/workflows/release.yml`: when the site is published.
- `modeled-information-format/MIF` `scripts/vendor-ontologies.py`: the copy of
  the vendoring logic that MIF runs until it stops publishing the corpus.

## More Information

The invariant to audit is ADR-004's, with the publisher changed: the bytes
this site serves under `/ontologies/…` must be the verified contents of
signed release tarballs of this repository, enriched but not recomputed. If
the served `{version, file, sha256, extends[]}` of any ontology differs from
the attested tarball's `index.json`, or if a file is served that no verified
tarball contains, this decision has been violated.

## Audit

- 2026-12-24: **Accepted; implemented in this repository, not yet live.**
  Decided by the project owner. The site build stages the seven releases
  published so far and publishes 557 corpus files; each was compared with
  the live `https://mif-spec.dev/ontologies/…` address and is identical in
  status, content type and bytes. Open: the domain move itself, MIF retiring
  its vendoring step and its `notify-mif` receiver, and the amendment of MIF
  ADR-018 and ADR-019.
- 2026-12-24: **Live.** The owner moved `mif-spec.dev` to the organization
  site, so this repository's site answers at
  `https://mif-spec.dev/ontologies/…`. After the move, 550 corpus data files
  were fetched from that address and each was identical to the staged file.
  MIF removed its own Pages deploy (MIF #392), which was the receiver of the
  `ontology-corpus-released` event, so `release.yml`'s `notify-mif` job is
  removed here, as the Neutral consequence above foresaw. Open: the amendment
  of MIF ADR-018 and ADR-019.
