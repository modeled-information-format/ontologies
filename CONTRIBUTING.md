# Contributing to the MIF ontology corpus

This repository holds the Modeled Information Format (MIF) ontology corpus: the
ontologies under `ontologies/`, the scripts that validate them, and the
documentation site. Changes reach `main` through a pull request.

## What to change where

| Change | Where | Read first |
| --- | --- | --- |
| A new ontology, or a change to one | `ontologies/<name>.ontology.yaml` and its generated `.ontology.jsonld` and `.context.jsonld`, then `ontologies/index.json` | [Submit an ontology](docs/how-to/submit-an-ontology.md) |
| Documentation | `docs/`, in the Diátaxis folder that fits | [Documentation index](docs/README.md) |
| A decision record | `docs/adr/ADR-NNN-kebab-title.md`, with the next number | [Style guide](https://github.com/modeled-information-format/.github/blob/main/STYLE-GUIDE.md) |
| Site theme | Nothing here: `src/styles/mif-brand.css` is a locked copy | [Style guide](https://github.com/modeled-information-format/.github/blob/main/STYLE-GUIDE.md) |
| A workflow | `.github/workflows/`, every action pinned to a full commit SHA | [Quality gates and workflows](docs/reference/gates.md) |

A change to an ontology file raises that ontology's `version`. The index pins
each file by its SHA-256 digest, so regenerate it in the same pull request, and
add a line to [CHANGELOG.md](CHANGELOG.md) under `[Unreleased]`.

## Check before you open a pull request

```bash
# Install the validators' dependencies and the site's. The scripts need Python 3.12
# or later.
pip install --require-hashes -r scripts/requirements.txt
npm ci

# The regression tests of the validators and of the site's scripts.
python3 scripts/tests/test_ontology_validation.py -v
python3 scripts/tests/test_corpus_site.py -v
python3 scripts/tests/test_release_workflow.py -v

# Every ontology conforms to the schema, and each name in it resolves: extends,
# subtype_of, traits, link ends, and suggested types. Documents can use its relationship
# names, no definitions contradict each other, and no key is unknown. The ontology
# examples in the documentation pass the same checks.
curl -fsSL -o /tmp/ontology.schema.json \
  https://mif-spec.dev/schema/ontology/ontology.schema.json
ONTOLOGY_SCHEMA_PATH=/tmp/ontology.schema.json python3 scripts/validate-ontologies.py

# Namespaces are consistent across the corpus.
python3 scripts/validate-namespaces.py

# Each JSON-LD file matches its YAML.
python3 scripts/check-jsonld.py

# The index matches the ontology files. This needs `jq`, and `yq` version 4 from
# https://github.com/mikefarah/yq.
bash scripts/gen-ontology-index.sh --check

# Markdown lint, and the site builds. The build downloads and verifies the
# released corpus files it publishes, so it needs `gh`, signed in.
npx markdownlint-cli2 "**/*.md"
npm run build
```

If a check fails in CI, see
[CI or release gate failure](docs/runbooks/ci-gate-failure.md). CI runs the same
checks, except Markdown lint, which a Git hook runs before each commit. It also runs
the quality gates in
[Quality gates and workflows](docs/reference/gates.md), and the org
`style-gate`, which holds every repository to the
[style guide](https://github.com/modeled-information-format/.github/blob/main/STYLE-GUIDE.md).

## Pull requests

- Branch from a freshly fetched `main`. Do not push to `main`.
- Write the title as a Conventional Commit, such as
  `feat(ontologies): add the heliophysics ontology`.
- Say what changed, what you checked, and what you did not check.

## Security

Report a vulnerability as [SECURITY.md](SECURITY.md) says, not in a public
issue.
