#!/usr/bin/env python3
"""Check that the built site holds every corpus file the corpus index names.

Run after `astro build`, in CI and in the deploy workflow before the upload.
It reads `dist/index.json` (served at `/ontologies/index.json`) and fails if:

- an address the index names (`canonical`, `yaml`, each `versioned` entry) has
  no file in `dist/`;
- a served `<name>.ontology.yaml` does not hash to the `sha256` its index
  entry pins;
- an alias or version the index lists has no folder in `dist/`;
- an entry's `file` is missing from `dist/`;
- `.corpus/` is absent or holds no file: the staged corpus is what `dist/` is
  compared with, so without it nothing was checked;
- a file staged in `.corpus/` is missing from `dist/` or differs from it;
- the site's own home page, `dist/index.html`, is missing.

Usage:
    python3 scripts/check-corpus-dist.py [dist-dir]
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
STAGED = REPO_ROOT / ".corpus"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    dist = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "dist"
    errors: list[str] = []

    index_path = dist / "index.json"
    if not index_path.is_file():
        print(f"check-corpus-dist: {index_path} is missing: the build did not publish the corpus", file=sys.stderr)
        return 1
    index = json.loads(index_path.read_text())
    base = index["canonicalBase"]
    ontologies = index["ontologies"]
    if not ontologies:
        errors.append("index.json lists no ontologies")

    named = 0
    for name, entry in sorted(ontologies.items()):
        urls = [entry["canonical"], entry["yaml"], *entry["versioned"].values()]
        for url in urls:
            named += 1
            if not url.startswith(base):
                errors.append(f"{name}: {url} is outside {base}")
                continue
            rel = url[len(base):]
            if not (dist / rel).is_file():
                errors.append(f"{name}: {rel} is named by index.json and missing from dist")
        yaml_file = dist / entry["file"]
        if not yaml_file.is_file():
            errors.append(f"{name}: {entry['file']} is the entry's file and missing from dist")
        elif sha256(yaml_file) != entry["sha256"]:
            errors.append(f"{name}: {entry['file']} does not match the sha256 in index.json")

    for folder in (*index["versions"], *index["aliases"]):
        if not (dist / folder).is_dir():
            errors.append(f"{folder}/ is listed by index.json and missing from dist")

    staged = 0
    if not STAGED.is_dir():
        errors.append(f"{STAGED.name}/ is absent: run scripts/vendor-corpus.py and build again")
    else:
        for src in sorted(p for p in STAGED.rglob("*") if p.is_file()):
            staged += 1
            rel = src.relative_to(STAGED)
            dst = dist / rel
            if not dst.is_file():
                errors.append(f"{rel} is staged in .corpus and missing from dist")
            elif dst.read_bytes() != src.read_bytes():
                errors.append(f"{rel} in dist differs from the staged corpus file")

        if staged == 0:
            errors.append(f"{STAGED.name}/ holds no staged file: nothing was compared with dist")

    if not (dist / "index.html").is_file():
        errors.append("index.html (the site home page) is missing from dist")

    if errors:
        for e in errors:
            print(f"check-corpus-dist: {e}", file=sys.stderr)
        print(f"check-corpus-dist: FAILED with {len(errors)} problem(s)", file=sys.stderr)
        return 1
    print(f"check-corpus-dist: OK: {len(ontologies)} ontologies, {named} addresses named by index.json, "
          f"{staged} staged file(s) present and identical in {dist}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
