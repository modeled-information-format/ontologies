#!/usr/bin/env python3
"""Stage the released ontology corpus for the site build.

The site publishes the corpus files at the addresses documents resolve:
`/ontologies/index.json`, `/ontologies/<name>.ontology.{yaml,jsonld}`,
`/ontologies/<name>.context.jsonld`, one folder per corpus release (`/ontologies/0.5.1/...`), and the `latest/` and
`vMAJOR/` aliases. Those files are RELEASED content, not `main`: this script
downloads every release tarball of this repository, verifies each one
fail-closed with `gh attestation verify` (the same six checks `release.yml`'s
`verify` job runs), and composes the tree in `.corpus/`. `astro build` then
copies `.corpus/` into `dist/` (see `astro.config.mjs`), and
`scripts/check-corpus-dist.py` checks the result.

This script began as a port of `scripts/vendor-ontologies.py` in the MIF
repository, which serves the same addresses from `mif-spec.dev`. For the
releases published so far the two write the same bytes. They differ in these
ways:

- No `index.html` is written: the site has its own home page at `/ontologies/`.
- Output goes to `.corpus/` (copied into `dist/` by the build), not `public/`.
- Drafts, pre-releases and tags with a pre-release suffix (`v0.6.0-rc.1`) are
  left out. MIF's script stops on such a tag.
- With no `ref`, the release published at the unversioned addresses is the
  highest version, not the most recently created release.
- Every `vMAJOR` alias the index lists gets a folder, filled from that major's
  newest release. MIF's script creates only the target's.
- `latest/` and each `vMAJOR/` are filled from the release the index says the
  alias names, also when `ref` picks an older target.
- The release list fails the build if it reaches RELEASE_LIMIT; MIF's is cut
  at 100 without notice.
- The version and alias folders hold the `*.context.jsonld` files too. MIF's
  script does not put them there for the newest release.
- `CORPUS_RELEASE_TAG` (below) has no counterpart in MIF's script.

On any failure or interrupt the script exits non-zero, removes its staging
folder and leaves `.corpus/` as it was.

Usage:
    python3 scripts/vendor-corpus.py [ref]
        ref: a release tag (v0.5.1) or bare version (0.5.1) to publish at the
             unversioned addresses. Defaults to the highest released version.

Environment:
    CORPUS_RELEASE_TAG  a release tag (vX.Y.Z) that must be among the staged
                        releases; the build fails if it is not. Set by
                        deploy.yml when a release starts the deploy, so a
                        build that does not yet see that release cannot
                        publish. It does not choose the target.

Requires `gh`, signed in (in CI: `GH_TOKEN`), and Python 3.12 or later.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

OWNER = "modeled-information-format"
REPO = f"{OWNER}/ontologies"
NAME = "ontologies"
FINAL_ROOT = Path(__file__).resolve().parent.parent / ".corpus"
# ROOT is the staging folder while main() runs; it replaces FINAL_ROOT only
# when every release has been fetched and verified.
ROOT = FINAL_ROOT
CANONICAL_BASE = "https://mif-spec.dev/ontologies/"
SEAM_WORKFLOW = f"{OWNER}/.github/.github/workflows/reusable-attest-scan.yml"
VEX_SIGNER_WORKFLOW = f"{OWNER}/.github/.github/workflows/reusable-vex.yml"

RELEASE_TAG = re.compile(r"^v\d+\.\d+\.\d+$")
PRERELEASE_TAG = re.compile(r"^v\d+\.\d+\.\d+-")
# `gh release list` is asked for this many releases. A list that long may have
# been cut, so the build stops instead of publishing an incomplete corpus.
RELEASE_LIMIT = 1000

# Kept word for word with MIF's vendor-ontologies.py: this text is part of the
# served index.json, and its bytes must not change.
INDEX_META = {
    "name": "MIF ontology catalog",
    "description": (
        "Machine-readable index of the MIF (Modeled Information Format) ontology "
        "corpus served at https://mif-spec.dev/ontologies/. Each ontology's "
        "canonical URL is unversioned and tracks the latest corpus release; the "
        "version-pathed mirrors are immutable per-release snapshots. Each entry's "
        "`version` is the ontology's own version, independent of the corpus "
        "release `versions` listed here."
    ),
    "canonicalBase": CANONICAL_BASE,
    "mediaType": {
        "intended": "application/ld+json",
        "note": (
            "GitHub Pages serves .json/.jsonld as application/json and does not "
            "allow per-file Content-Type overrides; application/ld+json is the "
            "intended media type for the .ontology.jsonld files on conforming hosts."
        ),
    },
}


def fail(message: str) -> "SystemExit":
    print(f"vendor-corpus: {message}", file=sys.stderr)
    return SystemExit(1)


def run(*args: str) -> str:
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout, file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        raise fail(f"command failed: {' '.join(args)}")
    return result.stdout


def gh_json(*args: str):
    return json.loads(run("gh", *args))


def release_tags() -> list[str]:
    """Tags of the published releases, highest version first. Drafts,
    pre-releases and tags with a pre-release suffix are left out."""
    releases = gh_json(
        "release", "list", "--repo", REPO,
        "--json", "tagName,isDraft,isPrerelease", "--limit", str(RELEASE_LIMIT),
    )
    if len(releases) >= RELEASE_LIMIT:
        raise fail(f"the release list reached the limit of {RELEASE_LIMIT}; "
                   "it may be incomplete. Raise RELEASE_LIMIT.")
    tags = []
    for r in releases:
        tag = r["tagName"]
        if r.get("isDraft") or r.get("isPrerelease") or PRERELEASE_TAG.match(tag):
            continue
        if not RELEASE_TAG.match(tag):
            raise fail(f"release tag {tag} is not vX.Y.Z")
        tags.append(tag)
    if not tags:
        raise fail(f"no published releases found in {REPO}")
    return sorted(tags, key=lambda t: _semver_key(t[1:]), reverse=True)


def resolve_tag(ref: str | None, tags: list[str]) -> str:
    """The release published at the unversioned addresses: `ref` when given,
    else the highest version."""
    if not ref:
        return tags[0]
    tag = ref if ref.startswith("v") else f"v{ref}"
    if not RELEASE_TAG.match(tag):
        raise fail(f"ref {ref!r} is not a release tag (vX.Y.Z) or version (X.Y.Z)")
    if tag not in tags:
        raise fail(f"release {tag} not found among the published releases: {tags}")
    return tag


def require_release(required: str, tags: list[str]) -> None:
    """Stop unless the release a deploy was started for is among `tags`."""
    if not RELEASE_TAG.match(required):
        raise fail(f"CORPUS_RELEASE_TAG {required!r} is not a release tag (vX.Y.Z)")
    if required not in tags:
        raise fail(f"CORPUS_RELEASE_TAG {required} is not among the published releases: {tags}")


def verify_attestations(tarball: Path) -> None:
    """The six checks of release.yml's verify job; any failure stops the build."""
    run("gh", "attestation", "verify", str(tarball), "--repo", REPO,
        "--predicate-type", "https://slsa.dev/provenance/v1")
    run("gh", "attestation", "verify", str(tarball), "--repo", REPO,
        "--predicate-type", "https://cyclonedx.org/bom")
    for predicate in ("sast", "sca", "iac-license"):
        run("gh", "attestation", "verify", str(tarball),
            "--owner", OWNER, "--signer-workflow", SEAM_WORKFLOW,
            "--predicate-type", f"https://modeled-information-format.github.io/attestations/{predicate}/v1")
    run("gh", "attestation", "verify", str(tarball),
        "--owner", OWNER, "--signer-workflow", VEX_SIGNER_WORKFLOW,
        "--predicate-type", "https://openvex.dev/ns/v0.2.0")


def fetch_and_verify(tag: str, dest: Path) -> None:
    """Download tag's release tarball, verify it, extract ontologies/ into dest."""
    version = tag.lstrip("v")
    asset = f"{NAME}-{version}.tar.gz"
    with tempfile.TemporaryDirectory() as tmp_str:
        tmp = Path(tmp_str)
        run("gh", "release", "download", tag, "--repo", REPO, "--pattern", asset, "-D", str(tmp))
        tarball = tmp / asset
        if not tarball.is_file():
            raise fail(f"expected asset {asset} not found in release {tag}")
        verify_attestations(tarball)
        print(f"vendor-corpus: {tag} -> {asset} verified (SLSA provenance, SBOM, sast/sca/iac-license, VEX)")

        extract_root = tmp / "extracted"
        with tarfile.open(tarball) as tf:
            tf.extractall(extract_root, filter="data")
        # git archive --prefix="ontologies-X.Y.Z/" -> one top-level folder.
        top_dirs = [p for p in extract_root.iterdir() if p.is_dir()]
        if len(top_dirs) != 1:
            raise fail(f"expected exactly one top-level folder in {asset}, found {len(top_dirs)}")
        src = top_dirs[0] / NAME
        if not src.is_dir():
            raise fail(f"{asset} has no {NAME}/ subtree")
        dest.mkdir(parents=True, exist_ok=True)
        for item in src.iterdir():
            if item.is_file():
                shutil.copy2(item, dest / item.name)
            else:
                shutil.copytree(item, dest / item.name, dirs_exist_ok=True)


def _semver_key(v: str) -> tuple[int, int, int]:
    a, b, c = v.split(".")
    return (int(a), int(b), int(c))


def _canonical_names() -> list[str]:
    names = []
    for j in sorted(ROOT.glob("*.ontology.jsonld")):
        name = j.name[: -len(".ontology.jsonld")]
        if (ROOT / f"{name}.ontology.yaml").is_file():
            names.append(name)
    return names


def compute_aliases(versions: list[str]) -> dict[str, str]:
    """`latest` and one `vMAJOR` per major, each naming its newest version."""
    versions = sorted(set(versions), key=_semver_key)
    aliases = {"latest": versions[-1]}
    for m in sorted({v.split(".")[0] for v in versions}, key=int):
        aliases[f"v{m}"] = max((v for v in versions if v.split(".")[0] == m), key=_semver_key)
    return aliases


def build_index(attested_core: dict, versions: list[str]) -> dict:
    """Add the discovery addresses to the attested {version, file, sha256,
    extends} entries. Those four fields come unchanged from the tarball's own
    index.json and are never recomputed here."""
    versions = sorted(set(versions), key=_semver_key)
    aliases = compute_aliases(versions)

    ontologies = {}
    for name in _canonical_names():
        core = attested_core.get(name, {})
        versioned = {}
        for alias in (*versions, *aliases):
            if (ROOT / alias / f"{name}.ontology.jsonld").is_file():
                versioned[alias] = f"{CANONICAL_BASE}{alias}/{name}.ontology.jsonld"
        ontologies[name] = {
            **core,
            "canonical": f"{CANONICAL_BASE}{name}.ontology.jsonld",
            "yaml": f"{CANONICAL_BASE}{name}.ontology.yaml",
            "versioned": versioned,
        }

    return {**INDEX_META, "versions": versions, "aliases": aliases, "ontologies": ontologies}


def _ontology_files(folder: Path) -> list[Path]:
    """The YAML, the JSON-LD and the context of each ontology. Releases before the contexts
    have only the first two."""
    return [
        p for p in folder.iterdir()
        if p.is_file() and p.name.endswith((".ontology.yaml", ".ontology.jsonld", ".context.jsonld"))
    ]


def _build(tag: str, all_tags: list[str]) -> dict:
    fetched_index_by_tag: dict[str, dict] = {}
    for t in all_tags:
        version = t.lstrip("v")
        dest = ROOT / version if t != tag else ROOT
        fetch_and_verify(t, dest)
        idx_path = dest / "index.json"
        if not idx_path.is_file():
            if t == tag:
                raise fail(f"target release {t}'s tarball has no ontologies/index.json")
            # A release older than the index.json registry (ADR-002): its
            # files are mirrored under <version>/, and it is left out of the
            # versions and aliases lists.
            print(f"vendor-corpus: {t} predates ontologies/index.json -- mirrored its files, left out of versions/aliases")
            continue
        fetched_index_by_tag[version] = json.loads(idx_path.read_text())

    # <target version>/ holds the target release's ontology files
    # and nothing else. So do latest/ and every vMAJOR/ the index lists,
    # each filled from the release its alias names: the target's are in
    # ROOT, any other release's are in its <version>/ folder.
    latest_version = tag.lstrip("v")
    versions = list(fetched_index_by_tag.keys())
    files_of = {v: _ontology_files(ROOT if v == latest_version else ROOT / v) for v in versions}
    folders = {latest_version: latest_version, **compute_aliases(versions)}
    for folder, version in folders.items():
        dst = ROOT / folder
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir(parents=True)
        for f in files_of[version]:
            shutil.copy2(f, dst / f.name)

    attested_core = fetched_index_by_tag[latest_version]["ontologies"]
    index = build_index(attested_core, versions)
    (ROOT / "index.json").write_text(json.dumps(index, indent=2) + "\n")
    return index


def main() -> int:
    global ROOT
    ref = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else None
    required = os.environ.get("CORPUS_RELEASE_TAG", "").strip()

    # Check what was passed in before any call to GitHub.
    if required and not RELEASE_TAG.match(required):
        raise fail(f"CORPUS_RELEASE_TAG {required!r} is not a release tag (vX.Y.Z)")
    all_tags = release_tags()
    if required:
        require_release(required, all_tags)
    tag = resolve_tag(ref, all_tags)
    print(f"vendor-corpus: {len(all_tags)} release tag(s) to stage, target {tag}: {all_tags}")

    staging = FINAL_ROOT.parent / ".corpus-staging"
    if staging.exists():
        shutil.rmtree(staging)
    ROOT = staging
    try:
        index = _build(tag, all_tags)
        if FINAL_ROOT.exists():
            shutil.rmtree(FINAL_ROOT)
        staging.rename(FINAL_ROOT)
    except Exception as exc:  # noqa: BLE001 -- any unexpected error also stops the build
        print(f"vendor-corpus: unexpected error, staged build discarded: {exc}", file=sys.stderr)
        return 1
    finally:
        # Also reached on SystemExit and on an interrupt (Ctrl-C, SIGTERM).
        shutil.rmtree(staging, ignore_errors=True)
        ROOT = FINAL_ROOT

    files = sum(1 for p in FINAL_ROOT.rglob("*") if p.is_file())
    print(f"vendor-corpus: staged {len(index['ontologies'])} ontologies at {tag}, "
          f"{len(index['versions'])} corpus version(s), {files} files in {FINAL_ROOT.name}/")
    return 0


def _terminated(signum, _frame):
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _terminated)
    raise SystemExit(main())
