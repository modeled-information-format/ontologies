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
        # check_subtype_of's own comment, its cycle detection is intentionally scoped to
        # local types only; check_chain looks at the whole chain.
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
        # declares (extends is one-way): the ancestor side already fails independently,
        # on its own validation. Only a type that REPLACES an inherited one can close a
        # cycle across the extends boundary; ReplacedDefinitionTests covers that.
        base_ontology = {"entity_types": [{"name": "b", "subtype_of": ["a"]}]}
        visible = validate_ontologies._type_info(base_ontology)  # base has no extends
        errors = validate_ontologies.check_subtype_of(base_ontology, visible)
        self.assertTrue(any("is not a declared" in e for e in errors), errors)


class RepositoryTestCase(unittest.TestCase):
    """A repository in a temporary folder, for the checks of validate-ontologies.py that need
    more than one file."""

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


class UndefinedNameTests(RepositoryTestCase):
    """Every trait and link end an ontology uses is defined by it or by an ontology it
    extends."""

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


class UnusableNameTests(RepositoryTestCase):
    """The name of a relationship must be one that a document can use as a type."""

    def test_a_name_that_no_document_can_use_fails_closed(self):
        for name in ("resolved_by", "ResolvedBy", "farm:resolved-by", "-resolved", ""):
            with self.subTest(name):
                self.write("solo", relationships={name: {}})
                self.assertEqual(self.check(), {"ontologies/solo.ontology.yaml": [
                    f"  - relationship '{name}': no document can use this name; "
                    "write it in lowercase with hyphens"]})

    def test_a_name_with_hyphens_passes(self):
        self.write("solo", relationships={"resolved-by": {}, "uses": {}, "stage-2-of": {}})
        self.assertEqual(self.check(), {})


class ConflictTests(RepositoryTestCase):
    """Two definitions that MIF does not let a tool choose between (10.8.6 and 10.8.7)."""

    OPEN, DRAFT = {"status": {"enum": ["open"]}}, {"status": {"enum": ["draft"]}}

    def test_traits_that_define_a_field_differently_fail_closed(self):
        self.write("solo", types={"report": ["a", "b"]},
                   traits={"a": {"fields": self.OPEN}, "b": {"fields": self.DRAFT}})
        self.assertEqual(self.check(), {"ontologies/solo.ontology.yaml": [
            "  - entity_type 'report': its traits ['a', 'b'] define the field 'status' differently; "
            "define it in the entity type"]})

    def test_traits_that_agree_pass(self):
        for name, traits in {
            "the same definition": {"a": {"fields": self.OPEN}, "b": {"fields": self.OPEN}},
            "one shared ancestor": {"root": {"fields": self.OPEN}, "a": {"extends": ["root"]},
                                    "b": {"extends": ["root"]}},
            "overridden on one path": {"root": {"fields": self.OPEN}, "a": {"extends": ["root"]},
                                       "b": {"extends": ["root"], "fields": self.DRAFT}},
        }.items():
            with self.subTest(name):
                self.write("solo", types={"report": ["a", "b"]}, traits=traits)
                self.assertEqual(self.check(), {})

    def test_an_entity_type_that_defines_the_field_settles_the_conflict(self):
        self.write("solo", types={"report": ["a", "b"]},
                   traits={"a": {"fields": self.OPEN}, "b": {"fields": self.DRAFT}})
        path = self.root / "ontologies" / "solo.ontology.yaml"
        data = json.loads(path.read_text())
        data["entity_types"][0]["schema"] = {"properties": {"status": {"type": "string"}}}
        path.write_text(json.dumps(data))
        self.assertEqual(self.check(), {})

    def test_a_trait_replaced_further_down_conflicts_where_it_is_replaced(self):
        self.write("base", types={"report": ["a", "b"]},
                   traits={"a": {"fields": self.OPEN}, "b": {"fields": self.OPEN}})
        self.write("child", extends=["base"], traits={"b": {"fields": self.DRAFT}})
        self.write("leaf", extends=["child"])  # its parent reports it
        self.assertEqual(list(self.check()), ["ontologies/child.ontology.yaml"])

    def test_unrelated_parents_that_state_a_relationship_differently_fail_once(self):
        for field, one, other in (("symmetric", True, False), ("to", ["report"], [])):
            with self.subTest(field):
                self.write("root", types={"report": []})
                self.write("a", extends=["root"], relationships={"cites": {field: one}})
                self.write("b", extends=["root"], relationships={"cites": {field: other}})
                self.write("child", extends=["a", "b"])
                self.write("leaf", extends=["child"])
                self.assertEqual(self.check(), {"ontologies/child.ontology.yaml": [
                    f"  - relationship 'cites': ['a', 'b'] state '{field}' differently; "
                    "state it in this ontology"]})
                self.write("child", extends=["a", "b"], relationships={"cites": {field: one}})
                self.assertEqual(self.check(), {})

    def test_relationships_that_agree_pass(self):
        self.write("root", types={"report": [], "memo": []},
                   relationships={"cites": {"symmetric": True}})
        self.write("a", extends=["root"], relationships={
            "cites": {"description": "One text", "to": ["report", "memo"], "symmetric": False}})
        self.write("b", extends=["root"], relationships={
            "cites": {"description": "Another text", "to": ["memo", "report"]}})
        self.write("child", extends=["b", "a"])
        self.assertEqual(self.check(), {})


class ReplacedDefinitionTests(RepositoryTestCase):
    """What is wrong only after a definition has replaced an inherited one (10.8.7), and
    circles, which a tool could follow without end."""

    def write_types(self, oid, extends=(), **types):
        """Each type as (the fields it requires, its parents)."""
        self.write(oid, extends=extends)
        path = self.root / "ontologies" / f"{oid}.ontology.yaml"
        data = json.loads(path.read_text())
        data["entity_types"] = [{"name": n, "schema": {"required": required}, "subtype_of": parents}
                                for n, (required, parents) in types.items()]
        path.write_text(json.dumps(data))

    def test_a_replaced_parent_that_breaks_an_inherited_subtype_fails_once(self):
        self.write_types("base", document=(["title"], []), report=(["title"], ["document"]))
        self.write_types("child", ["base"], document=(["title", "owner"], []))
        self.write_types("leaf", ["child"])  # its parent reports it
        self.assertEqual(self.check(), {"ontologies/child.ontology.yaml": [
            "  - inherited entity_type 'report': does not require the field 'owner' of its parent "
            "'document', which another definition replaces"]})
        # Right again when the subtype is replaced with it.
        self.write_types("child", ["base"], document=(["title", "owner"], []),
                         report=(["title", "owner"], ["document"]))
        self.assertEqual(self.check(), {})

    def test_a_replaced_parent_that_still_fits_passes(self):
        self.write_types("base", document=(["title"], []), report=(["title"], ["document"]))
        self.write_types("child", ["base"], document=([], []))
        self.assertEqual(self.check(), {})

    def test_two_parents_that_do_not_fit_together_fail_closed(self):
        self.write_types("base", document=(["title"], []))
        self.write_types("a", ["base"], report=(["title"], ["document"]))
        self.write_types("b", ["base"], document=(["title", "owner"], []))
        self.write_types("child", ["a", "b"])
        self.assertEqual(list(self.check()), ["ontologies/child.ontology.yaml"])

    def test_a_replaced_type_that_closes_a_circle_fails_once(self):
        self.write_types("base", document=([], []), report=([], ["document"]))
        self.write_types("child", ["base"], document=([], ["report"]))
        self.write_types("leaf", ["child"])
        self.assertEqual(self.check(), {"ontologies/child.ontology.yaml": [
            "  - entity types ['document', 'report']: subtype_of leads back to each of them"]})

    def test_a_type_in_two_circles_is_named(self):
        self.write_types("base", a=([], []), c=([], ["a"]))
        self.write_types("child", ["base"], a=([], ["b", "c"]), b=([], ["a"]))
        self.assertIn("  - entity types ['a', 'b', 'c']: subtype_of leads back to each of them",
                      self.check()["ontologies/child.ontology.yaml"])

    def test_traits_that_extend_each_other_fail_once(self):
        for traits, shown in (
            ({"a": {"extends": ["b"]}, "b": {"extends": ["a"]}, "below": {"extends": ["a"]}}, ["a", "b"]),
            ({"a": {"extends": ["a"]}}, ["a"]),
        ):
            with self.subTest(shown):
                self.write("base", types={"report": ["a"]}, traits=traits)
                self.write("child", extends=["base"])
                self.assertEqual(self.check(), {"ontologies/base.ontology.yaml": [
                    f"  - traits {shown}: extends leads back to each of them"]})

    def test_a_replaced_trait_that_closes_a_circle_fails_closed(self):
        self.write("base", traits={"a": {}, "b": {"extends": ["a"]}})
        self.write("child", extends=["base"], traits={"a": {"extends": ["b"]}})
        self.assertEqual(list(self.check()), ["ontologies/child.ontology.yaml"])

    def test_traits_that_share_an_ancestor_pass(self):
        self.write("base", traits={"root": {}, "a": {"extends": ["root"]}, "b": {"extends": ["root", "a"]}})
        self.assertEqual(self.check(), {})


class UnknownKeyTests(RepositoryTestCase):
    """A key that MIF's ontology schema does not define. The schema lets it pass."""

    SCHEMA = {
        "type": "object",
        "properties": {
            "ontology": {"properties": {"id": {}, "version": {}, "extends": {}}},
            "entity_types": {"items": {"$ref": "#/$defs/entityType"}},
            "traits": {"additionalProperties": {"$ref": "#/$defs/trait"}},
            "relationships": {"additionalProperties": {"$ref": "#/$defs/relationship"}},
            "discovery": {"properties": {"enabled": {}, "patterns": {"items": {"$ref": "#/$defs/pattern"}}}},
        },
        "$defs": {
            "entityType": {"properties": {"name": {}, "traits": {}, "schema": {"properties": {
                "required": {}, "properties": {"additionalProperties": {"$ref": "#/$defs/propertySchema"}}}}}},
            "trait": {"properties": {"fields": {"additionalProperties": {"$ref": "#/$defs/propertySchema"}}}},
            "relationship": {"properties": {"from": {}, "to": {}}},
            "pattern": {"properties": {"content_pattern": {}}},
            "propertySchema": {"properties": {"type": {}, "items": {}}},
        },
    }
    ONTOLOGY = {
        "ontology": {"id": "solo", "version": "1.0.0"},
        "entity_types": [{"name": "report", "traits": [], "prior_art": "a note", "schema": {
            "required": ["when"], "additionalProperties": False, "properties": {
                "when": {"type": "string", "x-label": "When"},
                "parts": {"type": "array", "items": {"type": "object", "properties": {"id": {"minLength": 1}}}}}}}],
        "traits": {"dated": {"fields": {"made": {"type": "string", "anyOf": [{"minLength": 1}]}}}},
        "relationships": {"cites": {"from": [], "to": []}},
        "discovery": {"enabled": True, "strategies": [], "patterns": [{"content_pattern": "report"}]},
    }

    def setUp(self):
        super().setUp()
        self.schema_path.write_text(json.dumps(self.SCHEMA))

    def write_with(self, *place):
        """The ontology with the key 'colour' added at this place."""
        data = copy.deepcopy(self.ONTOLOGY)
        node = data
        for step in place:
            node = node[step]
        node["colour"] = "red"
        (self.root / "ontologies" / "solo.ontology.yaml").write_text(json.dumps(data))

    def test_an_unknown_key_fails_closed_at_every_level(self):
        for shown, place in {
            "colour": (),
            "ontology.colour": ("ontology",),
            "entity_types.report.colour": ("entity_types", 0),
            "entity_types.report.schema.colour": ("entity_types", 0, "schema"),
            "entity_types.report.schema.properties.when.colour": ("entity_types", 0, "schema", "properties", "when"),
            "entity_types.report.schema.properties.parts.items.properties.id.colour":
                ("entity_types", 0, "schema", "properties", "parts", "items", "properties", "id"),
            "traits.dated.colour": ("traits", "dated"),
            "traits.dated.fields.made.colour": ("traits", "dated", "fields", "made"),
            "traits.dated.fields.made.anyOf.0.colour": ("traits", "dated", "fields", "made", "anyOf", 0),
            "relationships.cites.colour": ("relationships", "cites"),
            "discovery.colour": ("discovery",),
            "discovery.patterns.0.colour": ("discovery", "patterns", 0),
        }.items():
            with self.subTest(shown):
                self.write_with(*place)
                self.assertEqual(self.check(), {
                    "ontologies/solo.ontology.yaml": [f"  - {shown}: unknown key"]})

    def test_known_and_listed_keys_pass(self):
        (self.root / "ontologies" / "solo.ontology.yaml").write_text(json.dumps(self.ONTOLOGY))
        self.assertEqual(self.check(), {})


class DocumentationExampleTests(RepositoryTestCase):
    """The ontology examples in the documentation go through the checks of the corpus."""

    PAGE = """# A page

1. Write the header:

   ```yaml
   ontology:
     id: example
     extends: [base]
   ```

2. Add a type:

   ```yaml
   entity_types:
     - name: report
       traits: [reviewed]
   ```

A document that uses it, which is no ontology:

```yaml
ontology:
  id: example
namespace: semantic/reports
```

```yaml
ontology: {id: second, extends: [base]}
relationships:
  cites: {from: [source], to: [source]}
```
"""

    def setUp(self):
        super().setUp()
        self.write("base", types={"source": []}, traits={"reviewed": {}})
        (self.root / "docs" / "how-to").mkdir(parents=True)

    def check_page(self, text, name="docs/how-to/page.md"):
        (self.root / name).write_text(text)
        return self.check().get(name, [])

    def test_right_examples_pass(self):
        examples = list(validate_ontologies.documentation_examples(self.PAGE))
        self.assertEqual([e["ontology"]["id"] for e in examples], ["example", "second"])
        self.assertIn("entity_types", examples[0])  # the second block continues the first
        self.assertEqual(self.check_page(self.PAGE), [])

    def test_a_fault_in_an_example_fails_closed(self):
        for name in ("README.md", "ontologies/README.md", "docs/how-to/page.md", "docs/page.mdx"):
            with self.subTest(name):
                self.assertEqual(self.check_page(self.PAGE.replace("[reviewed]", "[signed]"), name), [
                    "  - example 'example': entity_type 'report': trait 'signed' is not defined "
                    "in this ontology or any it extends"])
        self.assertEqual(self.check_page(self.PAGE.replace("cites:", "cited_by:")), [
            "  - example 'second': relationship 'cited_by': no document can use this name; "
            "write it in lowercase with hyphens"])

    def test_an_example_that_cannot_be_checked_fails_alone(self):
        self.write("base", types={"report": ["ghost"]})
        for block in ("ontology: {id: [", "ontology:x", "ontology: {id: a}\nentity_types: [{name: [a]}]"):
            with self.subTest(block):
                (self.root / "README.md").write_text(f"```yaml\n{block}\n```\n")
                errors = self.check()
                self.assertIn("an ontology example cannot be checked", errors["README.md"][0])
                self.assertIn("ontologies/base.ontology.yaml", errors)

    def test_the_other_examples_of_a_page_are_still_checked(self):
        bad = "ontology: {id: x}\nrelationships: {bad_name: {}}"
        self.assertEqual(len(self.blocks(bad, "ontology: {id: [", bad.replace("x", "y"))), 3)

    def test_every_document_of_a_block_is_checked(self):
        for second in ("ontology: {id: y}\nrelationships: {bad_name: {}}", "traits: {id: ["):
            with self.subTest(second):
                self.assertEqual(len(self.blocks(f"ontology: {{id: x}}\n---\n{second}")), 1)

    def test_an_ontology_with_a_key_of_a_document_is_checked(self):
        for wrong in ("relationships: [{name: a}]", "namespace: x", "type: x"):
            with self.subTest(wrong):
                errors = self.blocks(f"ontology: {{id: x}}\nentity_types: [{{name: r, traits: [ghost]}}]\n{wrong}")
                self.assertIn("trait 'ghost' is not defined", "".join(errors))

    def test_other_yaml_is_left_out(self):
        self.assertEqual(self.blocks("ontology: {id: x}", "ontology-file: x"), [])

    def test_a_type_that_is_listed_twice_keeps_both_entries(self):
        errors = self.blocks("ontology: {id: x}", "entity_types: [{name: r, traits: [ghost]}, {name: r}]",
                             "entity_types: [{name: s}]")
        self.assertIn("trait 'ghost' is not defined", "".join(errors))

    def blocks(self, *blocks, fence="```"):
        return self.check_page("\n".join(f"{fence}yaml\n{b}\n{fence}\n" for b in blocks))

    def test_blocks_that_continue_a_section_are_joined(self):
        header, a, b = "ontology: {id: x}", "entity_types: [{name: a}]", "entity_types: [{name: b}]"
        self.assertEqual(self.blocks(header, a, b, "relationships: {links: {from: [a], to: [b]}}"), [])
        self.assertEqual(len(self.blocks(header, "relationships: {bad_name: {}}", "relationships: {good: {}}")), 1)

    def test_a_fault_in_a_part_that_is_shown_again_fails_closed(self):
        for later in ("relationships: {cites: {}}", "relationships: {}"):
            with self.subTest(later):
                self.assertEqual(self.blocks("ontology: {id: x}", "relationships: {cites: {from: [ghost]}}", later), [
                    "  - example 'x': relationship 'cites': 'from' type 'ghost' is not defined "
                    "in this ontology or any it extends"])

    def test_an_example_that_extends_itself_fails_closed(self):
        self.assertEqual(self.blocks("ontology: {id: x, extends: [x]}"), [
            "  - example 'x': extends: the chain leads back to 'x'"])

    def test_an_example_without_a_header_is_checked(self):
        self.assertEqual(self.blocks("entity_types: [{name: report, traits: [ghost]}]", fence="~~~"), [
            "  - example 'without an id': entity_type 'report': trait 'ghost' is not defined "
            "in this ontology or any it extends"])

    def test_a_misspelled_section_does_not_hide_an_example(self):
        self.assertEqual(len(self.blocks("ontology: {id: x}\nnamespace: {a: {}}\nrelationships: {bad_name: {}}")), 1)

    def test_the_front_matter_of_a_document_is_left_out(self):
        for block in ("ontology: {id: ghost}\ntype: semantic", "relationships: [{type: uses, target: a.md}]",
                      "---\nontology: {id: ghost, extends: [ghost]}\nnamespace: semantic\n---"):
            with self.subTest(block):
                self.assertEqual(self.blocks(block), [])

    def test_only_the_keys_of_a_template_are_checked(self):
        template = "```yaml\nontology:\n  id: <id>\nrelationships:\n  <name>:\n    from: [<type>]\n```\n"
        self.assertEqual(self.check_page(template), [])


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
            "@id": "https://mif-spec.dev/ns/ontology/demo/relationship/cites", "@type": "mif:Relationship", "name": "cites",
            "from": ["mif:entityType/report"], "to": ["mif:entityType/document"], "symmetric": False}},
        "attributes": {"reviewed_on": {
            "@id": "https://mif-spec.dev/ns/ontology/demo/attribute/reviewed_on", "@type": "mif:Attribute",
            "name": "reviewed_on"}},
        "discovery": {"enabled": True, "confidence_threshold": 0.8, "patterns": [{
            "@id": "mif:pattern/demo/0", "@type": "mif:DiscoveryPattern", "content_pattern": "report",
            "suggest_entity": "mif:entityType/report", "suggest_namespace": "semantic/reports"}]},
    }

    @staticmethod
    def context(attributes: dict, relationships: dict) -> dict:
        """The context file that defines these names."""
        ns = "https://mif-spec.dev/ns/"
        fields = {"name": "https://schema.org/name", "entity_type": f"{ns}entity_type", "entity_id": f"{ns}entity_id"}
        address = {n: t["@id"] if isinstance(t, dict) else t for n, t in attributes.items()}
        types = {
            "relates-to": "mif:RelatesTo", "derived-from": "mif:DerivedFrom", "supersedes": "mif:Supersedes",
            "conflicts-with": "mif:ConflictsWith", "part-of": "mif:PartOf", "implements": "mif:Implements",
            "uses": "mif:Uses", "created": "mif:Created", "mentioned-in": "mif:MentionedIn", **relationships}
        relationship = {
            "@vocab": ns, "type": {"@id": "mif:relationshipType", "@type": "@vocab", "@context": types},
            "target": {"@id": "mif:target", "@type": "@id"}}
        return copy.deepcopy({"@context": {
            "@version": 1.1, "mif": ns,
            "entity": {"@id": "mif:entity", "@type": "@id",
                       "@context": [None, {"EntityData": f"{ns}EntityData", **fields, **attributes}]},
            "relationships": {"@id": "mif:relationships", "@container": "@set", "@context": {
                **relationship, "metadata": {"@id": "mif:metadata", "@type": "@json"}}},
            "statements": {"@id": "mif:statements", "@container": "@set", "@context": {
                "attribute": {"@id": "mif:aboutAttribute", "@type": "@vocab", "@context": [None, {
                    "@vocab": f"{ns}undefined/", **fields,
                    "attribute": {"@id": f"{ns}undefined/attribute", "@type": "@vocab"}, **address}]},
                "relationship": {"@id": "mif:aboutRelationship", "@context": relationship}}},
        }})

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.folder = self.root / "ontologies"
        self.folder.mkdir()
        (self.folder / "demo.ontology.yaml").write_text(self.YAML)
        self.document = copy.deepcopy(self.JSONLD)
        own = "https://mif-spec.dev/ns/ontology/demo/"
        self.names = self.context({"reviewed_on": f"{own}attribute/reviewed_on"}, {"cites": f"{own}relationship/cites"})
        (self.folder / "demo.context.jsonld").write_text(json.dumps(self.names))
        base = {"ontology": {"id": "base", "version": "1.0.0"}}
        (self.folder / "base.ontology.yaml").write_text(json.dumps(base))
        (self.folder / "base.ontology.jsonld").write_text(json.dumps({"@context": {}, **check_jsonld.expected_jsonld(base, {})}))
        (self.folder / "base.context.jsonld").write_text(json.dumps(self.context({}, {})))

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
            "relationships.cites.@id": ("@id", "mif:relationship/cites"),
            "attributes.reviewed_on.@id": ("@id", "https://mif-spec.dev/ns/ontology/base/attribute/reviewed_on"),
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
        for section in ("namespaces", "entity_types", "traits", "relationships", "attributes", "discovery"):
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

    def test_each_fault_of_a_context_is_reported(self):
        def leaves(value, path=()):
            """The path of every key and list item."""
            for key, one in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
                yield (*path, key)
                yield from leaves(one, (*path, key))

        paths = list(leaves(self.names))
        self.assertGreater(len(paths), 60)
        for path in paths:
            for change in ("removed", "changed"):
                with self.subTest(change=change, path=path):
                    document = copy.deepcopy(self.names)
                    place = document
                    for key in path[:-1]:
                        place = place[key]
                    if change == "removed":
                        del place[path[-1]]
                    else:
                        place[path[-1]] = "https://example.org/other"
                    (self.folder / "demo.context.jsonld").write_text(json.dumps(document))
                    self.assertEqual(list(self.check()), ["ontologies/demo.context.jsonld"])

    def test_the_fault_of_a_context_is_named_with_its_place(self):
        self.names["@context"]["entity"]["@context"][1]["gone"] = "https://example.org/gone"
        (self.folder / "demo.context.jsonld").write_text(json.dumps(self.names))
        self.assertEqual(self.check(), {
            "ontologies/demo.context.jsonld": ["  - @context.entity.@context.1.gone: not expected from the YAML"]})

    def test_a_key_that_yaml_does_not_read_as_text_is_a_name(self):
        path = self.folder / "numbers.ontology.yaml"
        path.write_text("ontology: {id: numbers}\ntraits: {t: {fields: {2024: {type: string}, on: {type: string}}}}\n")
        names = check_jsonld.expected_context(check_jsonld._read(path), {})["@context"]["entity"]["@context"][1]
        for name in ("2024", "on"):
            self.assertEqual(names[name], f"https://mif-spec.dev/ns/ontology/numbers/attribute/{name}")

    def test_a_missing_context_and_one_without_yaml_are_reported(self):
        (self.folder / "demo.context.jsonld").rename(self.folder / "gone.context.jsonld")
        self.assertEqual(self.check(), {
            "ontologies/demo.context.jsonld": ["  - missing; generate it from the YAML"],
            "ontologies/gone.context.jsonld": ["  - has no YAML file"]})

    def test_a_parent_that_cannot_be_read_is_named_alone(self):
        (self.folder / "base.ontology.yaml").write_text("ontology: [")
        errors = self.check()
        for kind in ("ontology", "context"):
            self.assertEqual(errors[f"ontologies/demo.{kind}.jsonld"],
                             ["  - not compared: base, which it extends, is missing or cannot be read; correct that first"])
            self.assertIn("cannot be compared", errors[f"ontologies/base.{kind}.jsonld"][0])

    def test_an_attribute_name_that_json_ld_cannot_use_is_reported(self):
        for name in ("dc:title", "a/b", "@id"):
            with self.subTest(name):
                parent = {"ontology": {"id": "x"}, "traits": {"t": {"fields": {name: {"type": "string"}, "a@b": {}}}}}
                child = {"ontology": {"id": "y", "extends": ["x"]}}
                message = [f"  - attribute '{name}' of x: JSON-LD cannot use this name; rename it in the YAML"]
                self.assertEqual(check_jsonld._obstacles(parent, {}), message)
                self.assertEqual(check_jsonld._obstacles(child, {"x": parent}), message)

    def test_the_address_of_an_inherited_name(self):
        """SPECIFICATION.md 10.8.9 of MIF: the parent's, or one's own where parents differ."""
        def ontology(oid, extends=(), names=("tends",), **meta):
            return {"ontology": {"id": oid, "extends": list(extends), **meta}, "relationships": dict.fromkeys(names)}
        corpus = {one["ontology"]["id"]: one for one in (
            ontology("harbor"), ontology("coast", ["harbor"]), ontology("orchard"),
            ontology("island", ["coast", "orchard"], []), ontology("cove", ["island", "orchard"]),
            ontology("both", ["harbor", "coast"], []), ontology("own", base_uri="https://example.org/own/"),
            ontology("core", ["own"], ["uses", "a b"]), ontology("one", ["two"], ["x"]), ontology("two", ["one"], ["y"]),
            ontology("same1", base_uri="https://e.org/"), ontology("same2", base_uri="https://e.org/"),
            ontology("heir", ["same1", "same2"], []))}
        ns = "https://mif-spec.dev/ns/"
        for oid, name, address in (
            ("coast", "tends", f"{ns}ontology/harbor/relationship/tends"),
            ("island", "tends", f"{ns}ontology/island/relationship/tends"),
            ("cove", "tends", f"{ns}ontology/island/relationship/tends"),
            ("both", "tends", f"{ns}ontology/harbor/relationship/tends"),
            ("core", "tends", "https://example.org/own/relationship/tends"),
            ("core", "uses", f"{ns}Uses"),
            ("core", "a b", f"{ns}ontology/core/relationship/a%20b"),
            ("heir", "tends", "https://e.org/relationship/tends"),  # the parents give one address
            ("one", "y", f"{ns}ontology/two/relationship/y"),  # a circle ends
        ):
            with self.subTest(f"{oid} {name}"):
                self.assertEqual(check_jsonld._addresses(corpus, oid, "relationship")[name], address)

    def test_the_form_of_an_attribute(self):
        for definition, form in (
            ({"type": "number"}, "literal"), ({"type": "array", "items": {"type": "string"}}, "list"),
            ({"type": "array"}, "json"), ({"type": "object"}, "json"), ({}, "json"), ({"type": ["string", "null"]}, "json"),
        ):
            with self.subTest(definition):
                self.assertEqual(check_jsonld._form(definition), form)

    def test_no_ontology_at_all_fails_closed(self):
        for file in self.folder.glob("*.ontology.yaml"):
            file.unlink()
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

    def test_a_message_names_the_path_without_the_underscore(self):
        def entry(oid, parents, path, hint, replaces=None):
            return {"extends": parents, "file": oid,
                    "namespaces": {path: {"type_hint": hint, "replaces": replaces}}}
        corpus = {
            "base": entry("base", [], "_semantic/foo", "semantic"),
            "child": entry("child", ["base"], "_semantic/foo", "episodic"),
        }
        message = validate_namespaces.check_corpus(corpus)["child"][0]
        self.assertIn("namespace 'semantic/foo'", message)
        self.assertNotIn("_semantic", message)

    def test_only_the_three_base_types_lose_the_underscore(self):
        for path in ("_semantic/x", "_episodic/x", "_procedural/x"):
            self.assertEqual(validate_namespaces._same(path), path[1:])
        for path in ("_public/x", "_shared/x", "_local/x", "_system/x", "semantic/x", "team/_semantic"):
            self.assertEqual(validate_namespaces._same(path), path)

    def test_an_outside_ontology_resolves_against_mif_base_in_either_form(self):
        """An ontology of somebody else that extends `mif-base` may write `_semantic` or
        `semantic`, whichever of the two `mif-base` itself writes."""
        outside = """
ontology:
  id: {id}
  version: "1.0.0"
  extends:
    - mif-base
namespaces:
  {root}:
    type_hint: semantic
    children:
      decisions:
        type_hint: semantic
      harbors:
        type_hint: semantic
        replaces: {replaces}
"""
        with tempfile.TemporaryDirectory() as folder:
            ontologies = Path(folder) / "ontologies"
            ontologies.mkdir()
            shutil.copy(SCRIPTS_DIR.parent / "ontologies" / "mif-base.ontology.yaml", ontologies)
            for oid, root, replaces in (("old-form", "_semantic", "_semantic/knowledge"),
                                        ("new-form", "semantic", "semantic/knowledge"),
                                        ("old-to-new", "_semantic", "semantic/knowledge"),
                                        ("new-to-old", "semantic", "_semantic/knowledge")):
                (ontologies / f"{oid}.ontology.yaml").write_text(
                    outside.format(id=oid, root=root, replaces=replaces))
            self.assertEqual(validate_namespaces.check_duplicate_keys(Path(folder)), {})
            corpus = validate_namespaces.load_corpus(Path(folder))
            self.assertEqual(len(corpus), 5)
            self.assertEqual(validate_namespaces.check_corpus(corpus), {})
            # Both forms are one name, so a different type_hint is still found in either.
            for oid, root in (("old-wrong", "_semantic"), ("new-wrong", "semantic")):
                (ontologies / f"{oid}.ontology.yaml").write_text(
                    outside.format(id=oid, root=root, replaces="semantic/knowledge").replace(
                        "      decisions:\n        type_hint: semantic", "      decisions:\n        type_hint: episodic"))
            errors = validate_namespaces.check_corpus(validate_namespaces.load_corpus(Path(folder)))
            self.assertEqual(sorted(errors), ["new-wrong.ontology.yaml", "old-wrong.ontology.yaml"])
            for found in errors.values():
                self.assertIn("namespace 'semantic/decisions'", found[0])

    def test_no_ontology_of_the_corpus_writes_a_base_type_with_an_underscore(self):
        """ADR-006: the corpus declares and suggests `semantic/x`, never `_semantic/x`."""
        import re

        import yaml

        old_form = re.compile(r"^_(semantic|episodic|procedural)(/|$)")

        def paths(value, key=None):
            if isinstance(value, dict):
                for name, inner in value.items():
                    if key in ("namespaces", "children") and isinstance(name, str):
                        yield name
                    yield from paths(inner, name)
            elif isinstance(value, list):
                for inner in value:
                    yield from paths(inner, key)
            elif isinstance(value, str) and key in ("namespace", "namespaces", "suggest_namespace", "replaces"):
                yield value

        files = sorted((SCRIPTS_DIR.parent / "ontologies").glob("*.ontology.yaml"))
        self.assertGreater(len(files), 20)
        found = {}
        for file in files:
            data = yaml.safe_load(file.read_text())
            wrong = sorted({p for p in paths(data) if old_form.match(p)})
            if wrong:
                found[file.name] = wrong
        self.assertEqual(found, {})
        # The search itself finds the older form in each place where an ontology can write it.
        sample = {"namespaces": {"_semantic": {"children": {"x": {"replaces": "_episodic/y"}}}},
                  "discovery": {"patterns": [{"suggest_namespace": "_procedural/z"}],
                                "content_patterns": [{"namespace": "_semantic/a", "namespaces": ["_episodic"]}]}}
        self.assertEqual(sorted(p for p in paths(sample) if old_form.match(p)),
                         ["_episodic", "_episodic/y", "_procedural/z", "_semantic", "_semantic/a"])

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
