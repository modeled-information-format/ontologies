#!/usr/bin/env python3
"""Stage the released ontology corpus for the site build.

The site publishes the corpus files at the addresses documents resolve:
`/ontologies/index.json`, `/ontologies/<name>.ontology.{yaml,jsonld}`, one
folder per corpus release (`/ontologies/0.5.1/...`), and the `latest/` and
`vMAJOR/` aliases. Those files are RELEASED content, not `main`: this script
downloads every release tarball of this repository, verifies each one
fail-closed with `gh attestation verify` (the same six checks `release.yml`'s
`verify` job runs), and composes the tree in `.corpus/`. `astro build` then
copies `.corpus/` into `dist/` (see `astro.config.mjs`), and
`scripts/check-corpus-dist.py` checks the result.

The steps and the output are those of `scripts/vendor-ontologies.py` in the
MIF repository, which serves the same addresses from `mif-spec.dev`: the same
release list in, the same bytes out. The one difference is that no
`index.html` is written, because the site has its own home page at
`/ontologies/`.

On any failure the script exits non-zero and leaves `.corpus/` as it was.

Usage:
    python3 scripts/vendor-corpus.py [ref]
        ref: a release tag (v0.5.1) or bare version (0.5.1) to publish at the
             unversioned addresses. Defaults to the latest release.

Requires `gh`, signed in (in CI: `GH_TOKEN`).
"""
from __future__ import annotations

import json
import re
import shutil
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

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")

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


def resolve_tag(ref: str | None) -> str:
    if ref:
        return ref if ref.startswith("v") else f"v{ref}"
    releases = gh_json(
        "release", "list", "--repo", REPO, "--json", "tagName,isDraft", "--limit", "1"
    )
    if not releases:
        raise fail(f"no releases found in {REPO}")
    return releases[0]["tagName"]


def all_release_tags() -> list[str]:
    releases = gh_json(
        "release", "list", "--repo", REPO, "--json", "tagName,isDraft", "--limit", "100"
    )
    return [r["tagName"] for r in releases if not r["isDraft"]]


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


def build_index(attested_core: dict, versions: list[str]) -> dict:
    """Add the discovery addresses to the attested {version, file, sha256,
    extends} entries. Those four fields come unchanged from the tarball's own
    index.json and are never recomputed here."""
    versions = sorted(set(versions), key=_semver_key)
    newest = versions[-1]
    majors = sorted({v.split(".")[0] for v in versions}, key=int)
    aliases = {"latest": newest}
    for m in majors:
        aliases[f"v{m}"] = max((v for v in versions if v.split(".")[0] == m), key=_semver_key)

    ontologies = {}
    for name in _canonical_names():
        core = attested_core.get(name, {})
        versioned = {}
        for alias in (*versions, "latest", *(f"v{m}" for m in majors)):
            if (ROOT / alias / f"{name}.ontology.jsonld").is_file():
                versioned[alias] = f"{CANONICAL_BASE}{alias}/{name}.ontology.jsonld"
        ontologies[name] = {
            **core,
            "canonical": f"{CANONICAL_BASE}{name}.ontology.jsonld",
            "yaml": f"{CANONICAL_BASE}{name}.ontology.yaml",
            "versioned": versioned,
        }

    return {**INDEX_META, "versions": versions, "aliases": aliases, "ontologies": ontologies}


def _build(tag: str, all_tags: list[str]) -> dict:
    fetched_index_by_tag: dict[str, dict] = {}
    for t in all_tags:
        version = t.lstrip("v")
        if not SEMVER.match(version):
            raise fail(f"release tag {t} is not vX.Y.Z")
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

    # <target version>/, latest/ and vMAJOR/ hold the target release's
    # *.ontology.{yaml,jsonld} pairs and nothing else.
    latest_version = tag.lstrip("v")
    canonical_files = [
        p for p in ROOT.iterdir()
        if p.is_file() and (p.name.endswith(".ontology.yaml") or p.name.endswith(".ontology.jsonld"))
    ]
    for alias_dir in (latest_version, "latest", f"v{latest_version.split('.')[0]}"):
        dst = ROOT / alias_dir
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir(parents=True)
        for f in canonical_files:
            shutil.copy2(f, dst / f.name)

    attested_core = fetched_index_by_tag[latest_version]["ontologies"]
    index = build_index(attested_core, list(fetched_index_by_tag.keys()))
    (ROOT / "index.json").write_text(json.dumps(index, indent=2) + "\n")
    return index


def main() -> int:
    global ROOT
    ref = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else None

    tag = resolve_tag(ref)
    all_tags = all_release_tags()
    if tag not in all_tags:
        print(f"vendor-corpus: resolved tag {tag} not found among releases: {all_tags}", file=sys.stderr)
        return 1
    print(f"vendor-corpus: {len(all_tags)} release tag(s) to stage: {all_tags}")

    staging = FINAL_ROOT.parent / ".corpus-staging"
    if staging.exists():
        shutil.rmtree(staging)
    ROOT = staging
    try:
        index = _build(tag, all_tags)
    except SystemExit:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    except Exception as exc:  # noqa: BLE001 -- any unexpected error also stops the build
        print(f"vendor-corpus: unexpected error, staged build discarded: {exc}", file=sys.stderr)
        shutil.rmtree(staging, ignore_errors=True)
        return 1

    if FINAL_ROOT.exists():
        shutil.rmtree(FINAL_ROOT)
    staging.rename(FINAL_ROOT)
    ROOT = FINAL_ROOT

    files = sum(1 for p in FINAL_ROOT.rglob("*") if p.is_file())
    print(f"vendor-corpus: staged {len(index['ontologies'])} ontologies at {tag}, "
          f"{len(index['versions'])} corpus version(s), {files} files in {FINAL_ROOT.name}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
