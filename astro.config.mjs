import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";
import starlightLlmsTxt from "starlight-llms-txt";
import astroMermaid from "astro-mermaid";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

// The released corpus files (index.json, *.ontology.{yaml,jsonld}, *.context.jsonld, the
// version and alias folders) are staged in .corpus/ by
// scripts/vendor-corpus.py and copied into the build output here, so the site
// serves them at /ontologies/<file>. The build fails if nothing is staged, and
// if a corpus file or folder would land on something the site itself built.
function corpusFiles() {
  const staged = fileURLToPath(new URL("./.corpus/", import.meta.url));
  return {
    name: "corpus-files",
    hooks: {
      "astro:build:done": ({ dir, logger }) => {
        const out = fileURLToPath(dir);
        if (!fs.existsSync(path.join(staged, "index.json"))) {
          throw new Error(
            "corpus-files: .corpus/index.json is missing. Run `npm run corpus` (scripts/vendor-corpus.py) before `astro build`, or use `npm run build`, which does both.",
          );
        }
        const entries = fs.readdirSync(staged, { withFileTypes: true });
        const clashes = entries
          .map((e) => e.name)
          .filter((name) => fs.existsSync(path.join(out, name)));
        if (clashes.length > 0) {
          throw new Error(
            `corpus-files: these corpus paths are already taken by the site build and would be overwritten: ${clashes.join(", ")}`,
          );
        }
        for (const e of entries) {
          fs.cpSync(path.join(staged, e.name), path.join(out, e.name), {
            recursive: true,
            force: false,
            errorOnExist: true,
          });
        }
        logger.info(`copied ${entries.length} corpus entries from .corpus/ into the build output`);
      },
    },
  };
}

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
    corpusFiles(),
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
            { label: "Specification (mif-spec.dev)", link: "https://mif-spec.dev/introduction/" },
            { label: "Ontology registry (mif-spec.dev)", link: "https://mif-spec.dev/ontologies/" },
          ],
        },
      ],
    }),
  ],
});
