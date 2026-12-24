import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";
import starlightLlmsTxt from "starlight-llms-txt";
import astroMermaid from "astro-mermaid";

// MIF Ontology Corpus documentation site — Astro + Starlight, modeled on the
// org's doc-site (same versions, same llms.txt + Mermaid + mif-brand wiring).
// Deployed to project Pages at /ontologies; the docs/ tree is sourced via the
// src/content/docs symlink (see src/content.config.ts).
export default defineConfig({
  site: "https://modeled-information-format.github.io",
  base: "/ontologies",
  // The decision records moved from decisions/NNNN-* to adr/ADR-NNN-* and the
  // tutorial folder became tutorials (org style guide, sections 5 and 6). Each
  // old route redirects to its new one; a destination carries the base path.
  redirects: {
    "/decisions/0001-underscore-prefixed-base-namespaces":
      "/ontologies/adr/adr-001-underscore-prefixed-base-namespaces/",
    "/decisions/0002-object-keyed-hash-pinned-vendoring-index":
      "/ontologies/adr/adr-002-object-keyed-hash-pinned-vendoring-index/",
    "/decisions/0003-research-and-agriculture-base-layers":
      "/ontologies/adr/adr-003-research-and-agriculture-base-layers/",
    "/decisions/0004-build-time-attested-ontology-vendoring":
      "/ontologies/adr/adr-004-build-time-attested-ontology-vendoring/",
    "/tutorial/author-your-first-ontology":
      "/ontologies/tutorials/author-your-first-ontology/",
  },
  integrations: [
    astroMermaid(),
    starlight({
      plugins: [starlightLlmsTxt()],
      title: "MIF Ontologies",
      customCss: ["./src/styles/mif-brand.css"],
      logo: {
        light: "./src/assets/logo-light.svg",
        dark: "./src/assets/logo-dark.svg",
        replacesTitle: true,
      },
      social: [
        {
          icon: "github",
          label: "GitHub",
          href: "https://github.com/modeled-information-format/ontologies",
        },
      ],
      sidebar: [
        { label: "Tutorials", items: [{ autogenerate: { directory: "tutorials" } }] },
        { label: "How-to guides", items: [{ autogenerate: { directory: "how-to" } }] },
        { label: "Reference", items: [{ autogenerate: { directory: "reference" } }] },
        { label: "Explanation", items: [{ autogenerate: { directory: "explanation" } }] },
        { label: "Decisions (ADRs)", items: [{ autogenerate: { directory: "adr" } }] },
        { label: "Runbooks", items: [{ autogenerate: { directory: "runbooks" } }] },
        {
          label: "MIF ecosystem",
          items: [
            { label: "MIF home", link: "https://modeled-information-format.github.io/" },
            { label: "Ecosystem docs", link: "https://modeled-information-format.github.io/docs/" },
            { label: "mif-rs", link: "https://modeled-information-format.github.io/mif-rs/" },
            { label: "mif-release", link: "https://modeled-information-format.github.io/mif-release/" },
            { label: "mif-retrieval", link: "https://modeled-information-format.github.io/mif-retrieval/" },
            { label: "mif-docs", link: "https://modeled-information-format.github.io/mif-docs-plugin/" },
            { label: "Plugin marketplace", link: "https://modeled-information-format.github.io/claude-code-plugins/" },
            { label: "Structured MADR", link: "https://smadr.dev/" },
            { label: "Specification (mif-spec.dev)", link: "https://mif-spec.dev/" },
            { label: "Ontology registry (mif-spec.dev)", link: "https://mif-spec.dev/ontologies/" },
          ],
        },
      ],
    }),
  ],
});
