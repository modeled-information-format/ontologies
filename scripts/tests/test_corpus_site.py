#!/usr/bin/env python3
"""Regression tests for scripts/vendor-corpus.py and
scripts/check-corpus-dist.py: the two scripts that put the released corpus
files into the site build.

No network: the release list (`gh_json`) and the download-and-verify step
(`fetch_and_verify`) are replaced by fakes that write small folders.

Needs PyYAML, as the validators do. Run directly:
    python3 scripts/tests/test_corpus_site.py
"""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

import yaml

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
NAMES = ("alpha", "beta")


def _load(module_name: str, file_name: str):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / file_name)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _release(tag: str, draft: bool = False, prerelease: bool = False) -> dict:
    return {"tagName": tag, "isDraft": draft, "isPrerelease": prerelease}


class WorkflowInputTests(unittest.TestCase):
    """A shell line left under `with:` becomes an input of the action. GitHub only warns."""

    def test_every_input_of_a_step_has_the_form_of_a_name(self):
        checked = 0
        for path in sorted((SCRIPTS_DIR.parent / ".github" / "workflows").glob("*.yml")):
            jobs = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]
            for name, job in jobs.items():
                for part in [job, *job.get("steps", [])]:
                    for key in part.get("with", {}):
                        checked += 1
                        self.assertRegex(key, r"\A[A-Za-z_][A-Za-z0-9_-]*\Z", f"{path.name}, job {name}")
        self.assertGreater(checked, 20)


class VendorCorpusTests(unittest.TestCase):
    def setUp(self):
        self.vendor = _load("vendor_corpus", "vendor-corpus.py")
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.out = self.tmp / ".corpus"
        self.staging = self.tmp / ".corpus-staging"
        self.vendor.FINAL_ROOT = self.out
        self.vendor.ROOT = self.out
        self.releases: list[dict] = []  # newest-created first, as gh lists them
        self.no_index: set[str] = set()
        self.no_contexts: set[str] = set()
        self.fetched: list[str] = []
        self.vendor.gh_json = self._fake_gh_json
        self.vendor.fetch_and_verify = self._fake_fetch

    def _fake_gh_json(self, *args):
        self.assertEqual(args[:2], ("release", "list"))
        limit = int(args[args.index("--limit") + 1])
        return self.releases[:limit]

    def _fake_fetch(self, tag, dest):
        self.fetched.append(tag)
        dest.mkdir(parents=True, exist_ok=True)
        core = {}
        for name in NAMES:
            yaml_bytes = f"# {name} from {tag}\n".encode()
            (dest / f"{name}.ontology.yaml").write_bytes(yaml_bytes)
            (dest / f"{name}.ontology.jsonld").write_text(f'{{"from": "{tag}"}}\n')
            if tag not in self.no_contexts:
                (dest / f"{name}.context.jsonld").write_text(f'{{"from": "{tag}"}}\n')
            core[name] = {
                "version": "1.0.0",
                "file": f"{name}.ontology.yaml",
                "sha256": hashlib.sha256(yaml_bytes).hexdigest(),
                "extends": [],
            }
        (dest / "README.md").write_text(f"# corpus {tag}\n")
        if tag not in self.no_index:
            (dest / "index.json").write_text(json.dumps({"ontologies": core}))

    def _run(self, *argv: str, env: dict | None = None) -> int:
        """Exit code of main(); output is swallowed."""
        clean = {k: v for k, v in os.environ.items() if k != "CORPUS_RELEASE_TAG"}
        clean.update(env or {})
        with mock.patch.object(sys, "argv", ["vendor-corpus.py", *argv]), \
                mock.patch.dict(os.environ, clean, clear=True), \
                contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                return self.vendor.main() or 0
            except SystemExit as exc:
                return exc.code if isinstance(exc.code, int) else 1

    def _index(self) -> dict:
        return json.loads((self.out / "index.json").read_text())

    def _from(self, rel: str) -> str:
        return (self.out / rel).read_text()

    def test_the_context_of_each_ontology_is_served_beside_it(self):
        self.releases = [_release(t) for t in ("v0.7.0", "v0.6.0")]
        self.no_contexts = {"v0.6.0"}  # a release from before the contexts
        self.assertEqual(self._run(), 0)
        for folder in ("", "0.7.0/", "latest/", "v0/"):
            self.assertIn("v0.7.0", self._from(f"{folder}alpha.context.jsonld"), folder)
        self.assertFalse((self.out / "0.6.0/alpha.context.jsonld").exists())

    def test_the_folder_of_a_release_never_changes(self):
        def folder(*tags):
            self.releases = [_release(t) for t in tags]
            self.assertEqual(self._run(), 0)
            return {str(p.relative_to(self.out / "0.7.0")): p.read_text()
                    for p in (self.out / "0.7.0").rglob("*") if p.is_file()}

        newest = folder("v0.7.0", "v0.6.0")
        self.assertIn("README.md", newest)
        self.assertEqual(newest, folder("v0.8.0", "v0.7.0", "v0.6.0"))

    # -- item 1: a vN/ folder for every major the index lists ---------------

    def test_every_major_alias_has_a_folder_filled_from_its_newest_release(self):
        self.releases = [_release(t) for t in ("v1.0.0", "v0.6.0", "v0.5.1")]
        self.assertEqual(self._run(), 0)
        index = self._index()
        self.assertEqual(index["aliases"], {"latest": "1.0.0", "v0": "0.6.0", "v1": "1.0.0"})
        for alias in index["aliases"]:
            self.assertTrue((self.out / alias).is_dir(), f"{alias}/ is listed and missing")
        self.assertIn("v0.6.0", self._from("v0/alpha.ontology.yaml"))
        self.assertIn("v1.0.0", self._from("v1/alpha.ontology.yaml"))
        self.assertIn("v1.0.0", self._from("latest/alpha.ontology.yaml"))
        # An alias folder holds the files of the ontologies only.
        self.assertEqual(sorted(p.name for p in (self.out / "v0").iterdir()),
                         sorted(f"{n}.{e}" for n in NAMES for e in ("ontology.yaml", "ontology.jsonld", "context.jsonld")))
        self.assertIn("https://mif-spec.dev/ontologies/v0/alpha.ontology.jsonld",
                      index["ontologies"]["alpha"]["versioned"].values())

    def test_one_major_layout_is_unchanged(self):
        self.releases = [_release(t) for t in ("v0.5.1", "v0.5.0", "v0.1.0")]
        self.no_index = {"v0.1.0"}
        self.assertEqual(self._run(), 0)
        index = self._index()
        self.assertEqual(index["versions"], ["0.5.0", "0.5.1"])
        self.assertEqual(index["aliases"], {"latest": "0.5.1", "v0": "0.5.1"})
        self.assertEqual(sorted(p.name for p in self.out.iterdir() if p.is_dir()),
                         ["0.1.0", "0.5.0", "0.5.1", "latest", "v0"])
        self.assertIn("v0.5.1", self._from("alpha.ontology.yaml"))
        self.assertIn("v0.5.1", self._from("v0/alpha.ontology.yaml"))
        self.assertTrue((self.out / "0.5.0" / "README.md").is_file())
        self.assertTrue((self.out / "0.5.1" / "README.md").is_file())

    # -- item 2: pre-releases and drafts are left out, not fatal ------------

    def test_prereleases_and_drafts_are_left_out(self):
        self.releases = [
            _release("v0.7.0", draft=True),
            _release("v0.6.0-rc.1", prerelease=True),
            _release("v0.5.1"),
            _release("v0.5.0"),
        ]
        self.assertEqual(self._run(), 0)
        self.assertEqual(self._index()["versions"], ["0.5.0", "0.5.1"])
        self.assertEqual(sorted(self.fetched), ["v0.5.0", "v0.5.1"])
        self.assertIn("v0.5.1", self._from("alpha.ontology.yaml"))

    def test_prerelease_tag_not_flagged_as_one_is_left_out(self):
        self.releases = [_release("v0.6.0-rc.1"), _release("v0.5.1")]
        self.assertEqual(self._run(), 0)
        self.assertEqual(self._index()["versions"], ["0.5.1"])

    # -- item 3: the target is the highest version, not the newest created --

    def test_backport_does_not_roll_the_unversioned_addresses_back(self):
        self.releases = [_release(t) for t in ("v0.5.2", "v0.6.0", "v0.5.1")]
        self.assertEqual(self._run(), 0)
        self.assertEqual(self._index()["aliases"]["latest"], "0.6.0")
        self.assertIn("v0.6.0", self._from("alpha.ontology.yaml"))
        self.assertIn("v0.6.0", self._from("latest/alpha.ontology.yaml"))
        self.assertIn("v0.5.2", self._from("0.5.2/alpha.ontology.yaml"))

    # -- item 4: the release list is never cut silently ---------------------

    def test_more_than_100_releases_are_all_staged(self):
        self.releases = [_release(f"v0.0.{n}") for n in range(149, -1, -1)]
        self.assertEqual(self._run(), 0)
        self.assertEqual(len(self._index()["versions"]), 150)
        self.assertTrue((self.out / "0.0.0").is_dir())

    def test_a_list_that_reaches_the_limit_fails(self):
        self.vendor.RELEASE_LIMIT = 3
        self.releases = [_release(t) for t in ("v0.3.0", "v0.2.0", "v0.1.0", "v0.0.1")]
        self.assertNotEqual(self._run(), 0)
        self.assertFalse(self.out.exists())

    # -- item 7: the release a deploy was started for -----------------------

    def test_required_release_present_passes(self):
        self.releases = [_release(t) for t in ("v0.6.0", "v0.5.1")]
        self.assertEqual(self._run(env={"CORPUS_RELEASE_TAG": "v0.6.0"}), 0)
        self.assertIn("v0.6.0", self._from("alpha.ontology.yaml"))

    def test_required_release_missing_from_the_list_fails(self):
        self.releases = [_release("v0.5.1")]
        self.assertNotEqual(self._run(env={"CORPUS_RELEASE_TAG": "v0.6.0"}), 0)
        self.assertFalse(self.out.exists())

    def test_required_release_must_be_vxyz(self):
        self.releases = [_release("v0.5.1")]
        for bad in ("0.5.1", "v0.5", "v0.5.1; rm -rf /", "v0.6.0-rc.1", "latest"):
            self.assertNotEqual(self._run(env={"CORPUS_RELEASE_TAG": bad}), 0, bad)
            self.assertEqual(self.fetched, [], bad)

    def test_required_backport_is_staged_without_rolling_back(self):
        self.releases = [_release(t) for t in ("v0.5.2", "v0.6.0")]
        self.assertEqual(self._run(env={"CORPUS_RELEASE_TAG": "v0.5.2"}), 0)
        self.assertIn("v0.6.0", self._from("alpha.ontology.yaml"))
        self.assertTrue((self.out / "0.5.2").is_dir())

    def test_ref_argument_must_be_a_release(self):
        self.releases = [_release("v0.5.1")]
        self.assertNotEqual(self._run("v9.9.9"), 0)
        self.assertNotEqual(self._run("not-a-version"), 0)
        self.assertEqual(self.fetched, [])

    # -- item 9: nothing is left behind on failure or interrupt -------------

    def test_interrupt_removes_staging_and_keeps_the_previous_corpus(self):
        self.releases = [_release("v0.5.1")]
        self.out.mkdir()
        (self.out / "keep.txt").write_text("previous")

        def interrupted(tag, dest):
            dest.mkdir(parents=True, exist_ok=True)
            (dest / "partial.txt").write_text("x")
            raise KeyboardInterrupt

        self.vendor.fetch_and_verify = interrupted
        with self.assertRaises(KeyboardInterrupt):
            self._run()
        self.assertFalse(self.staging.exists(), "staging folder left behind")
        self.assertEqual((self.out / "keep.txt").read_text(), "previous")

    def test_failure_removes_staging_and_keeps_the_previous_corpus(self):
        self.releases = [_release("v0.5.1")]
        self.no_index = {"v0.5.1"}
        self.out.mkdir()
        (self.out / "keep.txt").write_text("previous")
        self.assertNotEqual(self._run(), 0)
        self.assertFalse(self.staging.exists())
        self.assertEqual((self.out / "keep.txt").read_text(), "previous")


class CheckCorpusDistTests(unittest.TestCase):
    BASE = "https://mif-spec.dev/ontologies/"

    def setUp(self):
        self.check = _load("check_corpus_dist", "check-corpus-dist.py")
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.dist = self.tmp / "dist"
        self.staged = self.tmp / ".corpus"
        self.check.STAGED = self.staged
        files = {"index.html": b"<html></html>"}
        ontologies = {}
        for name in NAMES:
            yaml_bytes = f"# {name}\n".encode()
            for folder in ("", "0.5.1/", "latest/", "v0/"):
                files[f"{folder}{name}.ontology.yaml"] = yaml_bytes
                files[f"{folder}{name}.ontology.jsonld"] = b"{}\n"
            ontologies[name] = {
                "version": "1.0.0",
                "file": f"{name}.ontology.yaml",
                "sha256": hashlib.sha256(yaml_bytes).hexdigest(),
                "extends": [],
                "canonical": f"{self.BASE}{name}.ontology.jsonld",
                "yaml": f"{self.BASE}{name}.ontology.yaml",
                "versioned": {a: f"{self.BASE}{a}/{name}.ontology.jsonld" for a in ("0.5.1", "latest", "v0")},
            }
        self.index = {
            "canonicalBase": self.BASE,
            "versions": ["0.5.1"],
            "aliases": {"latest": "0.5.1", "v0": "0.5.1"},
            "ontologies": ontologies,
        }
        files["index.json"] = json.dumps(self.index).encode()
        for rel, data in files.items():
            for root in (self.dist, self.staged):
                if root is self.staged and rel == "index.html":
                    continue
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)

    def _run(self) -> tuple[int, str]:
        err = io.StringIO()
        with mock.patch.object(sys, "argv", ["check-corpus-dist.py", str(self.dist)]), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            try:
                code = self.check.main() or 0
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else 1
        return code, err.getvalue()

    def _write_index(self):
        data = json.dumps(self.index).encode()
        (self.dist / "index.json").write_bytes(data)
        (self.staged / "index.json").write_bytes(data)

    def test_complete_dist_passes(self):
        code, err = self._run()
        self.assertEqual(code, 0, err)

    def test_missing_named_file_fails(self):
        (self.dist / "0.5.1" / "alpha.ontology.jsonld").unlink()
        code, err = self._run()
        self.assertNotEqual(code, 0)
        self.assertIn("0.5.1/alpha.ontology.jsonld", err)

    def test_absent_staged_corpus_fails(self):
        shutil.rmtree(self.staged)
        code, err = self._run()
        self.assertNotEqual(code, 0)
        self.assertIn(".corpus", err)

    def test_empty_staged_corpus_fails(self):
        shutil.rmtree(self.staged)
        self.staged.mkdir()
        code, err = self._run()
        self.assertNotEqual(code, 0)
        self.assertIn("no staged", err)

    def test_entry_file_missing_from_dist_fails(self):
        # `file` names a YAML that no address in the entry points at, so only
        # the sha256 pin check can notice that it is gone.
        self.index["ontologies"]["alpha"]["file"] = "alpha-renamed.ontology.yaml"
        self._write_index()
        code, err = self._run()
        self.assertNotEqual(code, 0)
        self.assertIn("alpha-renamed.ontology.yaml", err)


class PageIdTests(unittest.TestCase):
    """MIF requires a UUID as the id of a document, and forms its `urn:mif:` from it."""

    def test_every_page_has_a_uuid_of_its_own(self):
        root = SCRIPTS_DIR.parent
        pages = [root / "CHANGELOG.md", root / "ontologies" / "README.md", *(root / "docs").rglob("*.md*")]
        pages = [p for p in pages if p.suffix in (".md", ".mdx")]
        self.assertGreater(len(pages), 15)
        found: dict[str, str] = {}
        for page in pages:
            with self.subTest(str(page.relative_to(root))):
                front = page.read_text(encoding="utf-8").split("\n---\n")[0]  # not an example below it
                match = re.search(r"(?m)^id: (\S+)$", front)
                assert match is not None, "the page has no id"
                self.assertEqual(str(uuid.UUID(match[1])), match[1])
                self.assertNotIn(match[1], found)
                found[match[1]] = page.name


if __name__ == "__main__":
    unittest.main()
