---
id: 9ebef813-56e1-4a78-a99f-44e9643c06ad
type: semantic
created: '2026-06-30T02:59:41-04:00'
title: MIF Ontology Corpus
description: The shared, growing corpus of ontologies for the Modeled Information Format (MIF) — one model a person and a parser read the same way.
template: splash
hero:
  tagline: One model, read the same by a person and a parser — no translation, no drift.
  image:
    html: |
      <svg class="mif-hero" viewBox="0 0 560 440" width="560" height="440" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="MIF Ontology Corpus — a machine-cyan typed base that domain ontologies extend, fanning out as human-amber nodes; the corpus still growing.">
        <title>A shared base, extended by domains</title>
        <desc>The knowledge triad and shared-traits mixins form a typed cyan base; domain ontologies extend it, fanning out to the right as amber nodes — software-security, scientific, regenerative-agriculture, and more — with a dashed node still forming.</desc>
        <defs>
          <radialGradient id="growGlowAmber" cx="0.5" cy="0.5" r="0.5">
            <stop offset="0" stop-opacity="0.18" style="stop-color: var(--mif-human)"/>
            <stop offset="1" stop-opacity="0" style="stop-color: var(--mif-human)"/>
          </radialGradient>
        </defs>
        <rect class="field" width="560" height="440" rx="20"/>
        <rect class="frame" x="12" y="12" width="536" height="416" rx="14" stroke-width="1.5"/>

        <g transform="translate(238 30) scale(1.55)" fill="none" stroke-width="5" stroke-linejoin="round" stroke-linecap="round">
          <path class="machine" d="M6 42 L6 6 L24 29"/>
          <path class="human" d="M24 29 L42 6 L42 42"/>
          <path class="node" d="M24 25.6 L27.4 29 L24 32.4 L20.6 29 Z" stroke="none"/>
        </g>
        <text class="primary" x="356" y="68" font-size="26" font-weight="700" letter-spacing="0.04em">MIF</text>
        <text class="muted" x="280" y="130" text-anchor="middle" font-size="12" letter-spacing="0.1em">ONE BASE, MANY DOMAINS</text>

        <g transform="translate(-157.3 86.3) scale(0.511)" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="1040" cy="236" r="78" fill="url(#growGlowAmber)"/>

          <g class="machine" stroke-width="2.5" fill="none" opacity="0.55">
            <path d="M772 340 L1015 212"/>
            <path d="M772 340 L1040 278"/>
            <path d="M772 340 L1050 350"/>
            <path d="M772 340 L1040 422"/>
            <path d="M772 340 L1015 488"/>
          </g>

          <g class="machine" stroke-width="2" style="fill: var(--sl-color-accent-low)">
            <rect x="894" y="302" width="11" height="11" rx="2" opacity="0.8"
                  transform="rotate(-15 899 307)"/>
            <rect x="900" y="376" width="11" height="11" rx="2" opacity="0.8"
                  transform="rotate(10 905 381)"/>
          </g>

          <g style="fill: var(--mif-machine)">
            <rect x="700" y="300" width="9" height="9" rx="1.5" opacity="0.9"/>
            <rect x="700" y="316" width="9" height="9" rx="1.5" opacity="0.7"/>
            <rect x="700" y="332" width="9" height="9" rx="1.5" opacity="0.55"/>
          </g>
          <g stroke-width="1.5" style="stroke: var(--sl-color-gray-5)">
            <line x1="709" y1="304.5" x2="740" y2="316"/>
            <line x1="709" y1="320.5" x2="740" y2="320"/>
            <line x1="709" y1="336.5" x2="740" y2="324"/>
          </g>
          <rect class="machine" x="740" y="306" width="22" height="22" rx="3" stroke-width="2.5" style="fill: var(--sl-color-accent-low)"/>
          <line class="machine" x1="751" y1="328" x2="751" y2="372" stroke-width="2.5" opacity="0.7"/>
          <rect class="machine" x="740" y="372" width="22" height="22" rx="3" stroke-width="2.5" style="fill: var(--sl-color-accent-low)"/>

          <circle cx="1040" cy="278" r="9" opacity="0.78" style="fill: var(--mif-human)"/>
          <circle cx="1050" cy="350" r="9.5" style="fill: var(--mif-human)"/>
          <circle cx="1040" cy="422" r="9" opacity="0.86" style="fill: var(--mif-human)"/>
          <circle cx="1015" cy="488" r="8.5" opacity="0.7" style="fill: var(--mif-human)"/>
          <circle class="human" cx="1015" cy="212" r="9" fill="none" stroke-width="2.5" stroke-dasharray="3 3"/>

          <g letter-spacing="0.02em">
            <text class="secondary" x="734" y="296" text-anchor="end" font-size="17">mif-base</text>
            <text class="machine-text" x="850" y="256" text-anchor="middle" font-size="17">extends</text>
            <text class="human-text" x="1000" y="200" text-anchor="end" font-size="17">+new</text>
          </g>
        </g>

        <rect x="124" y="362" width="312" height="30" rx="15" style="fill: var(--sl-color-gray-7); stroke: var(--sl-color-gray-5)"/>
        <circle cx="148" cy="377" r="4.5" style="fill: var(--mif-machine)"/>
        <text x="164" y="381" font-size="12.5" textLength="252" lengthAdjust="spacing" xml:space="preserve"><tspan class="machine-text">typed base</tspan><tspan class="secondary">  ·  domains extend it</tspan></text>
      </svg>
  actions:
    - text: The ontology model
      link: explanation/ontology-model/
      icon: right-arrow
    - text: Author your first ontology
      link: tutorials/author-your-first-ontology/
      variant: minimal
    - text: Ontology registry
      link: reference/ontology-corpus/#catalog
      variant: minimal
    - text: MIF home
      link: https://modeled-information-format.github.io/
      icon: external
      variant: minimal
    - text: Specification
      link: https://mif-spec.dev/introduction/
      icon: external
      variant: minimal
---

## How the corpus fits together

A domain ontology does not invent its own vocabulary. It `extends` a shared base
and adds only what is its own — the machine-cyan typed base every domain builds
on, the human-amber meaning each domain contributes.

```mermaid
graph LR
  base["mif-base<br/>_semantic · _episodic · _procedural"] --> traits["shared-traits"]
  base --> generic["mif-generic"]
  traits --> eng["engineering-base"]
  generic --> eng
  traits --> research["research"]
  traits --> farm["agriculture"]
  eng --> sec["software-security"]
  research --> sci["scientific"]
  farm --> agri["regenerative-agriculture"]
```

Each ontology is three files: the `*.ontology.yaml` a person reads, the generated
`*.ontology.jsonld` a parser resolves, and the generated `*.context.jsonld`, the JSON-LD
context for concepts that use the ontology. Start with
[the ontology model](explanation/ontology-model/) for the why, then
[author your first ontology](tutorials/author-your-first-ontology/) for the how.

## Registry

The registry is the released corpus, published as files that documents and
tools resolve.

- [Catalog](reference/ontology-corpus/#catalog): every released ontology with
  its version, what it extends, and links to its files.
- [`https://mif-spec.dev/ontologies/index.json`](https://mif-spec.dev/ontologies/index.json):
  the machine-readable index that runtimes read.

Each ontology is published at `https://mif-spec.dev/ontologies/<name>.ontology.jsonld`
and `https://mif-spec.dev/ontologies/<name>.ontology.yaml`. From the first release after
0.6.0, its context is at `https://mif-spec.dev/ontologies/<name>.context.jsonld`.
