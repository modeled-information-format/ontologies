#!/usr/bin/env python3
"""Regression tests for scripts/validate-ontologies.py,
scripts/validate-namespaces.py and scripts/check-jsonld.py: every check the CI gate relies on gets at
least one deliberately-broken fixture proving it actually fails closed, per
this repo's "every new gate gets a fixture proving it gates" convention
(see issue #52/#53).

Stdlib-only (unittest) -- this repo has no existing Python test runner, so
this avoids introducing one just to cover two small scripts. Run directly:
    python3 scripts/tests/test_ontology_validation.py
"""

import copy
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent


def _load(module_name: str, file_name: str):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / file_name)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validate_ontologies = _load("validate_ontologies", "validate-ontologies.py")
validate_namespaces = _load("validate_namespaces", "validate-namespaces.py")
check_jsonld = _load("check_jsonld", "check-jsonld.py")


class SubtypeOfIntegrityTests(unittest.TestCase):
    """validate-ontologies.py's graph checks -- no JSON Schema validator can
    express these, so they need their own coverage independent of ajv."""

    def test_self_reference_fails_closed(self):
        ontology = {"entity_types": [{"name": "widget", "subtype_of": ["widget"]}]}
        visible = validate_ontologies._type_info(ontology)
        errors = validate_ontologies.check_subtype_of(ontology, visible)
        self.assertTrue(any("cannot reference itself" in e for e in errors), errors)

    def test_missing_parent_fails_closed(self):
        ontology = {"entity_types": [{"name": "widget", "subtype_of": ["nonexistent"]}]}
        errors = validate_ontologies.check_subtype_of(ontology, {})
        self.assertTrue(any("is not a declared" in e for e in errors), errors)

    def test_substitutability_violation_fails_closed(self):
        ontology = {
            "entity_types": [
                {
                    "name": "child",
                    "subtype_of": ["parent"],
                    "schema": {"required": ["a"]},  # missing parent's required "b"
                }
            ]
        }
        visible = {"parent": {"required": {"a", "b"}, "subtype_of": []}}
        errors = validate_ontologies.check_subtype_of(ontology, visible)
        self.assertTrue(any("missing parent field" in e for e in errors), errors)

    def test_valid_subtype_passes(self):
        ontology = {
            "entity_types": [
                {"name": "child", "subtype_of": ["parent"], "schema": {"required": ["a", "b"]}}
            ]
        }
        visible = {"parent": {"required": {"a"}, "subtype_of": []}}
        errors = validate_ontologies.check_subtype_of(ontology, visible)
        self.assertEqual(errors, [])

    def test_missing_from_corpus_falls_back_to_local_types(self):
        # oid isn't a key in `corpus` at all (e.g. an id collision left this file's
        # entry overwritten) -- validate_ontology must not treat every locally
        # declared parent as unresolvable just because visible_types(oid, {}) == {}.
        ontology = {
            "ontology": {"id": "orphaned"},
            "entity_types": [
                {"name": "child", "subtype_of": ["parent"], "schema": {"required": ["a"]}},
                {"name": "parent", "schema": {"required": ["a"]}},
            ],
        }
        empty_corpus: dict = {}
        oid = ontology["ontology"]["id"]
        visible = validate_ontologies.visible_types(oid, empty_corpus)
        self.assertEqual(visible, {})  # confirms the scenario this guards against
        if not visible:
            visible = validate_ontologies._type_info(ontology)
        errors = validate_ontologies.check_subtype_of(ontology, visible)
        self.assertEqual(errors, [])

    def test_local_cycle_fails_closed(self):
        # a.subtype_of b, b.subtype_of a -- both declared in the SAME ontology. Per
        # check_subtype_of's own comment, cycle detection is intentionally scoped to
        # local types only (extends is one-way, so a cycle can never legitimately
        # span the ancestor boundary -- see the next test for why).
        ontology = {
            "entity_types": [
                {"name": "a", "subtype_of": ["b"]},
                {"name": "b", "subtype_of": ["a"]},
            ]
        }
        visible = validate_ontologies._type_info(ontology)
        errors = validate_ontologies.check_subtype_of(ontology, visible)
        self.assertTrue(any("cycle" in e for e in errors), errors)

    def test_ancestor_referencing_descendant_only_type_fails_as_missing_parent(self):
        # An ancestor's subtype_of can never resolve to a type only a descendant
        # declares (extends is one-way) -- this is WHY a subtype_of cycle can't
        # span the extends boundary: the ancestor side already fails independently,
        # on its own validation, before a "cycle" could ever form across repos/files.
        base_ontology = {"entity_types": [{"name": "b", "subtype_of": ["a"]}]}
        visible = validate_ontologies._type_info(base_ontology)  # base has no extends
        errors = validate_ontologies.check_subtype_of(base_ontology, visible)
        self.assertTrue(any("is not a declared" in e for e in errors), errors)


class UndefinedNameTests(unittest.TestCase):
    """validate-ontologies.py's check that every trait and link end an ontology
    uses is defined by it or by an ontology it extends."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        (self.root / "ontologies").mkdir()
        self.schema_path = self.root / "schema.json"
        self.schema_path.write_text('{"type": "object"}')

    def write(self, oid, extends=(), types=None, traits=None, relationships=None, discovery=None, file=None):
        # JSON is YAML, so the fixtures need no YAML writer.
        (self.root / "ontologies" / f"{file or oid}.ontology.yaml").write_text(json.dumps({
            "ontology": {"id": oid, "version": "1.0.0", "extends": list(extends)},
            "entity_types": [{"name": n, "traits": t} for n, t in (types or {}).items()],
            "traits": traits or {},
            "relationships": relationships or {},
            "discovery": discovery or {},
        }))

    def check(self):
        return validate_ontologies.check_repository(self.root, self.schema_path)

    def test_undefined_trait_fails_closed(self):
        self.write("solo", types={"report": ["reviewed"]})
        self.assertEqual(self.check(), {"ontologies/solo.ontology.yaml": [
            "  - entity_type 'report': trait 'reviewed' is not defined in this ontology or any it extends"]})

    def test_undefined_link_ends_fail_closed(self):
        self.write("solo", types={"report": []},
                   relationships={"cites": {"from": ["report"], "to": ["source"]},
                                  "feeds": {"from": ["source"], "to": ["report"]}})
        self.assertEqual(self.check(), {"ontologies/solo.ontology.yaml": [
            "  - relationship 'cites': 'to' type 'source' is not defined in this ontology or any it extends",
            "  - relationship 'feeds': 'from' type 'source' is not defined in this ontology or any it extends"]})

    def test_undefined_parent_trait_fails_closed(self):
        self.write("solo", traits={"signed": {"extends": ["dated"]}})
        self.assertEqual(self.check(), {"ontologies/solo.ontology.yaml": [
            "  - trait 'signed': extends trait 'dated' is not defined in this ontology or any it extends"]})

    def test_undefined_suggested_type_fails_closed(self):
        for key in ("patterns", "content_patterns", "file_patterns"):
            with self.subTest(key):
                self.write("solo", types={"report": []},
                           discovery={key: [{"suggest_entity": "report"}, {"suggest_entity": "ghost"}]})
                self.assertEqual(self.check(), {"ontologies/solo.ontology.yaml": [
                    f"  - discovery.{key}.1: suggested type 'ghost' is not defined in this ontology "
                    "or any it extends"]})

    def test_a_date_without_quotes_is_read_as_text(self):
        (self.root / "ontologies" / "solo.ontology.yaml").write_text(
            "ontology: {id: solo}\n"
            "entity_types: [{name: report, traits: [2026-01-02], subtype_of: [2026-01-02]}]\n"
            "traits: {signed: {fields: {signed_on: {default: 2026-01-02}}}}\n"
            "relationships: {cites: {from: [2026-01-02]}}\n"
            "discovery: {patterns: [{suggest_entity: 2026-01-02}]}\n")
        errors = self.check()["ontologies/solo.ontology.yaml"]
        self.assertEqual(len(errors), 4, errors)
        self.assertTrue(all("'2026-01-02' is not " in e for e in errors), errors)

    def test_a_parent_that_is_not_in_the_corpus_fails_closed(self):
        self.write("solo", extends=["shared-trait"])
        self.assertEqual(self.check(), {"ontologies/solo.ontology.yaml": [
            "  - extends 'shared-trait', but no ontology in the corpus has that id"]})

    def test_two_files_with_one_id_fail_closed(self):
        self.write("same", types={"report": ["reviewed"]}, file="a")
        self.write("same", extends=["same"])
        self.assertEqual(self.check(), {
            "ontologies/a.ontology.yaml": ["  - id 'same' is also the id of same.ontology.yaml"],
            "ontologies/same.ontology.yaml": ["  - extends: the chain leads back to 'same'"]})

    def test_a_file_with_another_name_than_its_id_fails_closed(self):
        self.write("bar", file="foo")
        self.assertEqual(self.check(), {"ontologies/foo.ontology.yaml": [
            "  - id 'bar' needs the file name bar.ontology.yaml"]})

    def test_names_inherited_through_the_chain_pass(self):
        self.write("root", types={"source": []}, traits={"reviewed": {}})
        self.write("middle", extends=["root"])
        self.write("leaf", extends=["middle"], types={"report": ["reviewed"]},
                   traits={"signed": {"extends": ["reviewed"]}},
                   relationships={"cites": {"from": ["report"], "to": ["source"]}, "any": {"from": [], "to": []}})
        self.assertEqual(self.check(), {})

    def test_names_defined_only_outside_the_chain_fail_closed(self):
        self.write("elsewhere", types={"source": []}, traits={"reviewed": {}})
        self.write("solo", types={"report": ["reviewed"]},
                   relationships={"cites": {"from": ["report"], "to": ["source"]}})
        self.assertEqual(len(self.check()["ontologies/solo.ontology.yaml"]), 2)

    def test_a_cycle_of_extends_fails_closed(self):
        self.write("a", extends=["b"], types={"report": ["reviewed"]})
        self.write("b", extends=["a"], traits={"reviewed": {}})
        self.write("below", extends=["a"])  # not part of the cycle
        self.assertEqual(self.check(), {
            "ontologies/a.ontology.yaml": ["  - extends: the chain leads back to 'a'"],
            "ontologies/b.ontology.yaml": ["  - extends: the chain leads back to 'b'"]})

    def test_a_missing_or_empty_ontologies_folder_fails_closed(self):
        expected = {"ontologies": ["  - no *.ontology.yaml file found"]}
        self.assertEqual(self.check(), expected)
        (self.root / "ontologies").rmdir()
        self.assertEqual(self.check(), expected)


class JsonldMatchesYamlTests(unittest.TestCase):
    """check-jsonld.py: the committed JSON-LD says what the YAML says."""

    YAML = """
ontology: {id: demo, version: "1.0.0", description: A demo, extends: [base]}
namespaces:
  semantic:
    children:
      reports: {description: Reports, type_hint: semantic, replaces: semantic/papers}
entity_types:
  - {name: report, traits: [reviewed], subtype_of: [document], prior_art: not carried, schema: {required: [name]}}
traits:
  reviewed: {extends: [dated], fields: {reviewed_on: {type: string, default: 2026-01-02}}}
relationships:
  cites: {from: [report], to: [document], symmetric: false}
discovery:
  enabled: true
  strategies: [not carried]
  patterns:
    - {content_pattern: report, suggest_entity: report, suggest_namespace: semantic/reports}
"""
    # Written by hand in the form that MIF's scripts/yaml2jsonld.py gives.
    JSONLD = {
        "@context": {}, "@id": "mif:ontology/demo", "@type": "mif:Ontology", "identifier": "demo",
        "version": "1.0.0", "description": "A demo", "extends": ["mif:ontology/base"],
        "namespaces": {"semantic": {
            "@id": "mif:namespace/semantic", "@type": "mif:Namespace", "name": "semantic",
            "children": {"reports": {
                "@id": "mif:namespace/semantic/reports", "@type": "mif:Namespace", "name": "reports",
                "description": "Reports", "type_hint": "semantic",
                "replaces": "mif:namespace/semantic/papers"}}}},
        "entity_types": [{
            "@id": "mif:entityType/report", "@type": "mif:EntityType", "name": "report",
            "base": "semantic", "traits": ["mif:trait/reviewed"],
            "subtype_of": ["mif:entityType/document"], "schema": {"required": ["name"]}}],
        "traits": {"reviewed": {
            "@id": "mif:trait/reviewed", "@type": "mif:Trait", "name": "reviewed",
            "extends": ["mif:trait/dated"],
            "fields": {"reviewed_on": {"type": "string", "default": "2026-01-02"}}}},
        "relationships": {"cites": {
            "@id": "mif:relationship/cites", "@type": "mif:Relationship", "name": "cites",
            "from": ["mif:entityType/report"], "to": ["mif:entityType/document"], "symmetric": False}},
        "discovery": {"enabled": True, "confidence_threshold": 0.8, "patterns": [{
            "@id": "mif:pattern/demo/0", "@type": "mif:DiscoveryPattern", "content_pattern": "report",
            "suggest_entity": "mif:entityType/report", "suggest_namespace": "semantic/reports"}]},
    }

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.folder = self.root / "ontologies"
        self.folder.mkdir()
        (self.folder / "demo.ontology.yaml").write_text(self.YAML)
        self.document = copy.deepcopy(self.JSONLD)

    def check(self):
        (self.folder / "demo.ontology.jsonld").write_text(json.dumps(self.document))
        return check_jsonld.check_repository(self.root)

    def test_a_matching_file_passes(self):
        self.assertEqual(self.check(), {})

    def test_one_fault_of_each_kind_is_reported_with_its_place(self):
        faults = {
            "version": ("version", "0.9.0"),
            "description": ("description", "Another"),
            "extends": ("extends", None),
            "namespaces.semantic.children.reports.type_hint": ("type_hint", "episodic"),
            "namespaces.semantic.children.reports.replaces": ("replaces", None),
            "entity_types.report.traits": ("traits", []),
            "entity_types.report.subtype_of": ("subtype_of", None),
            "entity_types.report.schema.required": ("required", ["name", "date"]),
            "traits.reviewed.extends": ("extends", None),
            "traits.reviewed.fields.reviewed_on.type": ("type", "integer"),
            "relationships.cites.to": ("to", ["mif:entityType/report"]),
            "relationships.cites.symmetric": ("symmetric", True),
            "discovery.enabled": ("enabled", False),
            "discovery.patterns.0.@id": ("@id", "mif:pattern/0"),
            "discovery.patterns.0.suggest_entity": ("suggest_entity", "mif:entityType/document"),
        }
        for place, (key, value) in faults.items():
            with self.subTest(place):
                self.document = copy.deepcopy(self.JSONLD)
                node = self.document
                for step in place.split(".")[:-1]:
                    node = node[0] if step in ("report", "0") else node[step]
                if value is None:
                    del node[key]
                else:
                    node[key] = value
                errors = self.check()["ontologies/demo.ontology.jsonld"]
                self.assertEqual(len(errors), 1, errors)
                self.assertTrue(errors[0].startswith(f"  - {place}: "), errors)

    def test_a_missing_or_added_part_is_reported(self):
        for section in ("namespaces", "entity_types", "traits", "relationships", "discovery"):
            with self.subTest(section):
                self.document = {k: v for k, v in self.JSONLD.items() if k != section}
                errors = self.check()["ontologies/demo.ontology.jsonld"]
                self.assertTrue(errors[0].startswith(f"  - {section}: missing"), errors)
        self.document = {**self.JSONLD, "entity_types": self.JSONLD["entity_types"] * 3}
        self.assertEqual(self.check(), {"ontologies/demo.ontology.jsonld": [
            "  - entity_types.report (again): not expected from the YAML",
            "  - entity_types.report (again) (again): not expected from the YAML"]})

    def test_a_yaml_key_that_the_generator_drops_is_reported(self):
        # Only the keys in NOT_CARRIED may be missing.
        (self.folder / "demo.ontology.yaml").write_text(self.YAML.replace("prior_art:", "colour:"))
        self.assertEqual(self.check(), {"ontologies/demo.ontology.jsonld": [
            '  - entity_types.report.colour: missing; the YAML has "not carried"']})

    def test_an_unknown_section_is_reported(self):
        (self.folder / "demo.ontology.yaml").write_text(self.YAML + "relationship: {}\n")
        self.assertEqual(self.check(), {"ontologies/demo.ontology.jsonld": [
            "  - relationship: missing; the YAML has {}"]})

    def test_another_order_of_entity_types_is_reported(self):
        (self.folder / "demo.ontology.yaml").write_text(
            self.YAML.replace("traits:\n", "  - {name: memo}\ntraits:\n", 1))
        memo = {"@id": "mif:entityType/memo", "@type": "mif:EntityType", "name": "memo", "base": "semantic"}
        report = self.document["entity_types"][0]
        self.document["entity_types"] = [report, memo]
        self.assertEqual(self.check(), {})
        self.document["entity_types"] = [memo, report]
        self.assertEqual(self.check(), {"ontologies/demo.ontology.jsonld": [
            "  - entity_types: not in the order of the YAML"]})

    def test_a_date_and_time_in_utc_passes(self):
        (self.folder / "demo.ontology.yaml").write_text(
            self.YAML.replace("default: 2026-01-02}", "default: 2026-01-02T03:04:05Z}"))
        self.document["traits"]["reviewed"]["fields"]["reviewed_on"]["default"] = "2026-01-02T03:04:05Z"
        self.assertEqual(self.check(), {})

    def test_a_value_without_a_form_in_json_is_named(self):
        (self.folder / "demo.ontology.yaml").write_text(self.YAML.replace("Reports,", "!!binary aGk=,"))
        self.assertEqual(self.check(), {"ontologies/demo.ontology.jsonld": [
            "  - cannot be compared: TypeError: a value of type bytes has no form in JSON"]})

    def test_empty_values_that_the_generator_leaves_out_pass(self):
        yaml, _, _ = self.YAML.partition("discovery:")
        (self.folder / "demo.ontology.yaml").write_text(
            yaml.replace("extends: [base]", "extends: []").replace("extends: [dated]", "extends: []")
            + "discovery: {}\n")
        del self.document["extends"], self.document["traits"]["reviewed"]["extends"]
        self.document["discovery"] = {"enabled": False, "confidence_threshold": 0.8}
        self.assertEqual(self.check(), {})

    def test_a_missing_or_extra_or_broken_file_fails_closed(self):
        self.assertEqual(check_jsonld.check_repository(self.root),
                         {"ontologies/demo.ontology.jsonld": ["  - missing; generate it from the YAML"]})
        (self.folder / "gone.ontology.jsonld").write_text("{}")
        self.assertEqual(self.check(), {"ontologies/gone.ontology.jsonld": ["  - has no YAML file"]})
        (self.folder / "gone.ontology.jsonld").unlink()
        (self.folder / "demo.ontology.jsonld").write_text("{")
        errors = check_jsonld.check_repository(self.root)["ontologies/demo.ontology.jsonld"]
        self.assertTrue(errors[0].startswith("  - cannot be compared: JSONDecodeError"), errors)

    def test_no_ontology_at_all_fails_closed(self):
        (self.folder / "demo.ontology.yaml").unlink()
        self.assertEqual(check_jsonld.check_repository(self.root),
                         {"ontologies": ["  - no *.ontology.yaml file found"]})


class AjvWrapperTests(unittest.TestCase):
    """Proves the ajv-validate.mjs wrapper (deliberately not ajv-cli -- see its
    own docstring) actually gates on real schema violations."""

    SCHEMA = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "required": ["ontology"],
        "properties": {
            "ontology": {
                "type": "object",
                "required": ["id"],
                "properties": {"id": {"type": "string", "pattern": "^[a-z][a-z0-9-]*$"}},
            }
        },
    }

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        self.schema_path = self.tmpdir / "schema.json"
        self.schema_path.write_text(json.dumps(self.SCHEMA))

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_invalid_id_pattern_fails_closed(self):
        errors = validate_ontologies._ajv_validate({"ontology": {"id": "Not_Valid"}}, self.schema_path)
        self.assertTrue(errors, "expected ajv wrapper to reject a bad id pattern")

    def test_valid_document_passes(self):
        errors = validate_ontologies._ajv_validate({"ontology": {"id": "valid-id"}}, self.schema_path)
        self.assertEqual(errors, [])


class NamespaceConsistencyTests(unittest.TestCase):
    """validate-namespaces.py's fresh checks (see its module docstring for why
    this isn't a port of MIF's retired memory-namespace script)."""

    def test_malformed_yaml_fails_closed_standalone(self):
        # check_duplicate_keys previously silently swallowed any yaml.YAMLError
        # (not just DuplicateKeyError), so a syntactically broken ontology file
        # made validate-namespaces.py exit 0 when run standalone -- it just
        # vanished from the corpus instead of being reported as broken.
        tmpdir = Path(tempfile.mkdtemp())
        try:
            ontology_dir = tmpdir / "ontologies"
            ontology_dir.mkdir()
            (ontology_dir / "broken.ontology.yaml").write_text("namespaces: [unterminated\n")
            errors = validate_namespaces.check_duplicate_keys(tmpdir)
            self.assertIn("broken.ontology.yaml", errors)
            self.assertTrue(any("YAML parse error" in e for e in errors["broken.ontology.yaml"]))
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_a_date_that_does_not_exist_does_not_stop_the_script(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "ontologies").mkdir()
            (Path(folder) / "ontologies" / "solo.ontology.yaml").write_text(
                "ontology: {id: solo}\nreviewed: 2026-02-30\n")
            self.assertEqual(validate_namespaces.check_duplicate_keys(Path(folder)), {})
            self.assertIn("solo", validate_namespaces.load_corpus(Path(folder)))

    def test_duplicate_namespace_key_fails_closed(self):
        text = """
namespaces:
  semantic:
    children:
      foo:
        type_hint: semantic
      foo:
        type_hint: semantic
"""
        with self.assertRaises(validate_namespaces.DuplicateKeyError):
            import yaml

            yaml.load(text, Loader=validate_namespaces._UniqueKeyLoader)

    def test_cross_ontology_type_hint_conflict_fails_closed(self):
        corpus = {
            "base": {
                "file": "base.ontology.yaml",
                "extends": [],
                "namespaces": {"semantic/foo": {"type_hint": "semantic", "replaces": None}},
            },
            "child": {
                "file": "child.ontology.yaml",
                "extends": ["base"],
                "namespaces": {"semantic/foo": {"type_hint": "episodic", "replaces": None}},
            },
        }
        errors = validate_namespaces.check_corpus(corpus)
        self.assertIn("child.ontology.yaml", errors)
        self.assertTrue(any("conflicts with type_hint" in e for e in errors["child.ontology.yaml"]))

    def test_a_type_hint_that_is_left_out_is_inherited(self):
        def entry(parents, hint, file):
            return {"extends": parents, "file": file,
                    "namespaces": {"semantic/foo": {"type_hint": hint, "replaces": None}}}
        corpus = {
            "root": entry([], "semantic", "root.ontology.yaml"),
            "middle": entry(["root"], None, "middle.ontology.yaml"),
            "leaf": entry(["middle"], "episodic", "leaf.ontology.yaml"),
        }
        errors = validate_namespaces.check_corpus(corpus)
        self.assertEqual(list(errors), ["leaf.ontology.yaml"])
        self.assertIn("conflicts with type_hint 'semantic'", errors["leaf.ontology.yaml"][0])

    def test_unrelated_parents_with_different_type_hints_fail_once(self):
        def entry(oid, parents, hint):
            tree = {"semantic/foo": {"type_hint": hint, "replaces": None}} if hint else {}
            return {"extends": parents, "file": oid, "namespaces": tree}
        for own in (None, "semantic", "episodic"):
            for parents in (["a", "b"], ["b", "a"]):
                corpus = {
                    "a": entry("a", [], "semantic"),
                    "b": entry("b", [], "episodic"),
                    "child": entry("child", parents, own),
                    "leaf": entry("leaf", ["child"], None),
                }
                errors = validate_namespaces.check_corpus(corpus)
                self.assertEqual(list(errors), ["child"])
                self.assertEqual(len(errors["child"]), 1)
                self.assertIn("conflicts with type_hint", errors["child"][0])

    def test_a_path_is_the_same_with_and_without_the_underscore(self):
        def entry(oid, parents, path, hint, replaces=None):
            return {"extends": parents, "file": oid,
                    "namespaces": {path: {"type_hint": hint, "replaces": replaces}}}
        corpus = {
            "base": entry("base", [], "semantic/foo", "semantic"),
            "child": entry("child", ["base"], "_semantic/foo", "episodic"),
            "moved": entry("moved", ["base"], "_semantic/bar", "semantic", "_semantic/foo"),
        }
        self.assertEqual(list(validate_namespaces.check_corpus(corpus)), ["child"])

    def test_two_hints_for_one_path_in_one_ontology_fail_once(self):
        def entry(oid, parents, **hints):
            return {"extends": parents, "file": oid,
                    "namespaces": {p: {"type_hint": h, "replaces": None} for p, h in hints.items()}}
        corpus = {
            "a": entry("a", [], semantic="semantic", _semantic="episodic"),
            "b": entry("b", ["a"]),
            "c": entry("c", ["a"], _semantic="procedural"),
        }
        errors = validate_namespaces.check_corpus(corpus)
        self.assertEqual(list(errors), ["a"])
        self.assertEqual(len(errors["a"]), 1)

    def test_a_namespace_that_replaces_itself_fails(self):
        for replaces in ("semantic/foo", "_semantic/foo"):
            corpus = {"solo": {"file": "solo", "extends": [], "namespaces": {
                "_semantic/foo": {"type_hint": "semantic", "replaces": replaces}}}}
            errors = validate_namespaces.check_corpus(corpus)
            self.assertIn("replaces itself", errors.get("solo", [""])[0])

    def test_matching_type_hint_across_extends_passes(self):
        corpus = {
            "base": {
                "file": "base.ontology.yaml",
                "extends": [],
                "namespaces": {"semantic/foo": {"type_hint": "semantic", "replaces": None}},
            },
            "child": {
                "file": "child.ontology.yaml",
                "extends": ["base"],
                "namespaces": {"semantic/foo": {"type_hint": "semantic", "replaces": None}},
            },
        }
        errors = validate_namespaces.check_corpus(corpus)
        self.assertEqual(errors, {})

    def test_dangling_replaces_fails_closed(self):
        corpus = {
            "solo": {
                "file": "solo.ontology.yaml",
                "extends": [],
                "namespaces": {
                    "semantic/new": {"type_hint": "semantic", "replaces": "semantic/nonexistent"}
                },
            }
        }
        errors = validate_namespaces.check_corpus(corpus)
        self.assertIn("solo.ontology.yaml", errors)
        self.assertTrue(any("not declared" in e for e in errors["solo.ontology.yaml"]))


if __name__ == "__main__":
    unittest.main()
