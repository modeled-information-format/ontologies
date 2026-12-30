#!/usr/bin/env python3
"""Validate ontology YAML files: schema conformance via ajv (the repo's JSON Schema
tool, matching MIF's own JSON-LD validation job), plus entity-type subsumption
integrity (cross-ontology `subtype_of` resolution, acyclicity, substitutability),
undefined names (a trait, link end, or suggested type that the `extends` chain does not
define, or a parent ontology that is not in the corpus), relationship names that no
document can use, conflicts between traits and between relationships, and unknown keys —
checks no JSON Schema validator expresses, or that MIF's schema leaves open. The ontology
examples in the documentation go through the same checks.

Ported from MIF's retired scripts/validate-ontologies.py (removed by ADR-019 when
ontology content moved to this repo without the validation following it — see
issue #51). Adapted to this repo's actual layout: only ontologies/*.ontology.yaml
exists here, there is no ontologies/examples/ directory.

The schema itself is not vendored in this repo. ontology.schema.json's $id
(https://mif-spec.dev/schema/ontology/ontology.schema.json) is deliberately
resolvable, unversioned, and stable (ADR-007) — CI fetches it fresh from that
canonical URL rather than carrying a local copy that could drift from the
source of record in MIF. See ci.yml's "Validate ontology files" step.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any, Iterator

import yaml


# One use of a name that the chain does not define: (where it is used, name).
Use = tuple[str, str]

SECTIONS = ("ontology", "namespaces", "entity_types", "traits", "relationships", "discovery")

# The pattern of a relationship's `type` in MIF's concept schema, without the prefix: an
# ontology writes its names with none (SPECIFICATION.md 8.1.1).
RELATIONSHIP_NAME = re.compile(r"[a-z0-9][a-z0-9-]*")

# Keys that ontologies of this corpus use and that MIF's schema does not define. Take a key
# off this list when the schema defines it or no ontology uses it.
EXTRA_KEYS = {
    "entityType": {"abstract", "disposition", "prior_art", "source_class", "source_vocab"},
    "discovery": {"description", "strategies"},
}

# The keywords of JSON Schema 2020-12, for the attributes of entity types and traits, by
# what they hold: one schema (or a list of them), schemas by name, or anything else.
SCHEMA_KEYWORDS = frozenset(
    "additionalProperties allOf anyOf contains contentSchema else if items not oneOf prefixItems "
    "propertyNames then unevaluatedItems unevaluatedProperties".split())
SCHEMA_MAP_KEYWORDS = frozenset(
    "$defs definitions dependentSchemas patternProperties properties".split())
OTHER_KEYWORDS = frozenset(
    "$anchor $comment $dynamicAnchor $dynamicRef $id $ref $schema $vocabulary const "
    "contentEncoding contentMediaType default dependentRequired deprecated description enum "
    "examples exclusiveMaximum exclusiveMinimum format maxContains maxItems maxLength "
    "maxProperties maximum minContains minItems minLength minProperties minimum multipleOf "
    "pattern readOnly required title type uniqueItems writeOnly".split())


class _TextDateLoader(yaml.SafeLoader):
    """Reads a date without quotes as text, so that every check sees what JSON has."""


_TextDateLoader.add_constructor(
    "tag:yaml.org,2002:timestamp", lambda loader, node: loader.construct_scalar(node))


def load_yaml(yaml_path: Path) -> Any:
    """Load YAML file."""
    with open(yaml_path) as f:
        return yaml.load(f, Loader=_TextDateLoader)  # noqa: S506 -- a SafeLoader


def _ajv_validate(data: dict, schema_path: Path) -> list[str]:
    """Validate `data` against `schema_path` (draft2020, formats) via
    scripts/ajv-validate.mjs -- a thin wrapper around the ajv/ajv-formats
    libraries, deliberately not the `ajv-cli` package (see that script's
    docstring for why). Fail-closed: a missing Node/script is reported as an
    error, never a silent pass."""
    repo_root = Path(__file__).parent.parent
    validator = repo_root / "scripts" / "ajv-validate.mjs"
    fd, tmp = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)
        proc = subprocess.run(
            ["node", str(validator), "--schema", str(schema_path), "--data", tmp],
            capture_output=True, text=True,
        )
        if proc.returncode == 0:
            return []
        out = (proc.stderr or proc.stdout or "").strip()
        return [f"  - schema: {ln}" for ln in out.splitlines() if ln.strip()][:20]
    except FileNotFoundError:
        return ["  - schema: node not found on PATH"]
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def _entity_types(ontology: Any) -> list[dict]:
    """Normalize entity_types (list, or name-keyed dict) to a list of dicts. Tolerant of
    schema-invalid input (non-dict ontology, scalar entity_types) — never raises."""
    if not isinstance(ontology, dict):
        return []
    ets = ontology.get("entity_types")
    if isinstance(ets, dict):
        # The key is the authoritative name — spread first so a stray `name` in the value can't override it.
        return [{**(v if isinstance(v, dict) else {}), "name": k} for k, v in ets.items()]
    if isinstance(ets, list):
        return [et for et in ets if isinstance(et, dict)]
    return []


def _type_info(ontology: dict) -> dict[str, dict]:
    """Map entity-type name -> {'required': set, 'subtype_of': list} for one ontology."""
    info: dict[str, dict] = {}
    for et in _entity_types(ontology):
        name = et.get("name")
        if not isinstance(name, str) or not name:
            continue
        sch = et.get("schema")
        req = (sch.get("required") if isinstance(sch, dict) else None) or []
        req = req if isinstance(req, list) else []
        sub = et.get("subtype_of") or []
        sub = sub if isinstance(sub, list) else [sub]
        info[name] = {
            # string-only: hashable + fail-closed on malformed YAML (ajv reports the bad type).
            "required": {r for r in req if isinstance(r, str)},
            # Only string parents: keeps `visible.get(p)` / `p in graph` hashable and
            # fail-closed when the YAML is malformed (the schema flags the bad type separately).
            "subtype_of": [s for s in sub if isinstance(s, str)],
        }
    return info


def _mapping(ontology: dict, key: str) -> dict:
    """`ontology[key]` where it is a mapping, else {}: ajv reports the wrong shape."""
    value = ontology.get(key)
    return value if isinstance(value, dict) else {}


def _names(owner: Any, key: str) -> list[str]:
    """The strings of the list `owner[key]`, tolerant of schema-invalid input."""
    value = owner.get(key) if isinstance(owner, dict) else None
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def _ontology_id(ontology: Any) -> str | None:
    """The id of an ontology, or None where it has no usable one."""
    oid = _mapping(ontology, "ontology").get("id") if isinstance(ontology, dict) else None
    return oid if isinstance(oid, str) and oid else None


def _corpus_entry(data: dict, file_name: str) -> dict:
    extends = _mapping(data, "ontology").get("extends") or []
    extends = extends if isinstance(extends, list) else [extends]
    return {
        "extends": [e for e in extends if isinstance(e, str)],
        "types": _type_info(data),
        "traits": _mapping(data, "traits"),
        "data": data,
        "file": file_name,
    }


def load_ontology_corpus(repo_root: Path) -> dict[str, dict]:
    """Load every ontology YAML keyed by its id:
    {id: {'extends': [...], 'types': {name: info}, 'traits': {name: definition},
    'data': <the YAML>, 'file': <its name>}}."""
    corpus: dict[str, dict] = {}
    ontology_dir = repo_root / "ontologies"
    if not ontology_dir.exists():
        return corpus
    for f in sorted(ontology_dir.glob("*.ontology.yaml")):
        try:
            data = load_yaml(f)
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        oid = _ontology_id(data)
        if oid:
            corpus[oid] = _corpus_entry(data, f.name)
    return corpus


def visible_types(oid: str, corpus: dict[str, dict], _seen: set | None = None) -> dict[str, dict]:
    """Type infos visible to ontology `oid`: its own ∪ those of every ontology it
    transitively `extends`. Own definitions win on a name collision."""
    _seen = _seen if _seen is not None else set()
    if oid in _seen or oid not in corpus:
        return {}
    _seen.add(oid)
    merged: dict[str, dict] = {}
    for parent in corpus[oid]["extends"]:
        merged.update(visible_types(parent, corpus, _seen))
    merged.update(corpus[oid]["types"])
    return merged


def chain(oid: str, corpus: dict[str, dict]) -> list[str]:
    """The ontology `oid` and all that it extends, parents first, each once at its first
    place (SPECIFICATION.md 10.8.7). An id that is not in the corpus is left out."""
    order: list[str] = []
    seen: set[str] = set()

    def read(one: str) -> None:
        if one not in seen and one in corpus:
            seen.add(one)
            for parent in corpus[one]["extends"]:
                read(parent)
            order.append(one)

    read(oid)
    return order


def visible_traits(oid: str, corpus: dict[str, dict]) -> dict[str, dict]:
    """The traits visible to ontology `oid`, by name: its own and those of every ontology it
    transitively `extends`. One that is read later replaces one of the same name."""
    return {name: trait if isinstance(trait, dict) else {}
            for one in chain(oid, corpus) for name, trait in corpus[one]["traits"].items()}


def _extends_itself(oid: str, corpus: dict[str, dict]) -> bool:
    """Whether the `extends` chain of ontology `oid` leads back to it."""
    seen: set[str] = set()
    waiting = list(corpus[oid]["extends"])
    while waiting:
        parent = waiting.pop()
        if parent not in seen:
            seen.add(parent)
            waiting.extend(corpus.get(parent, {}).get("extends", []))
    return oid in seen


def undefined_names(oid: str, corpus: dict[str, dict]) -> list[Use]:
    """Every use of a trait or an entity type in ontology `oid` that neither it nor one it
    extends defines. An empty `from` or `to` admits any entity type, so it uses no name."""
    found: set[Use] = set()
    data = corpus[oid]["data"]
    types, traits = visible_types(oid, corpus), visible_traits(oid, corpus)
    for et in _entity_types(data):
        found |= {(f"entity_type '{et.get('name')}': trait", t)
                  for t in _names(et, "traits") if t not in traits}
    for name, trait in _mapping(data, "traits").items():
        found |= {(f"trait '{name}': extends trait", t)
                  for t in _names(trait, "extends") if t not in traits}
    for name, relationship in _mapping(data, "relationships").items():
        for end in ("from", "to"):
            found |= {(f"relationship '{name}': '{end}' type", t)
                      for t in _names(relationship, end) if t not in types}
    discovery = _mapping(data, "discovery")
    for key in ("patterns", "content_patterns", "file_patterns"):
        patterns = discovery.get(key)
        for i, pattern in enumerate(patterns if isinstance(patterns, list) else []):
            suggested = pattern.get("suggest_entity") if isinstance(pattern, dict) else None
            if isinstance(suggested, str) and suggested not in types:
                found.add((f"discovery.{key}.{i}: suggested type", suggested))
    return sorted(found)


def unusable_names(ontology: dict) -> list[str]:
    """The names of relationships that no document can use, because MIF allows only
    lowercase letters, digits and hyphens in the type of a relationship."""
    return [
        f"  - relationship '{name}': no document can use this name; write it in lowercase with hyphens"
        for name in _mapping(ontology, "relationships")
        if not (isinstance(name, str) and RELATIONSHIP_NAME.fullmatch(name))
    ]


def _unknown_keywords(schema: Any, path: str) -> Iterator[str]:
    """The places in a JSON Schema whose key is no keyword. One with `x-` is an extension."""
    if isinstance(schema, list):
        for i, item in enumerate(schema):
            yield from _unknown_keywords(item, f"{path}.{i}")
    if not isinstance(schema, dict):
        return
    for key, value in schema.items():
        where = f"{path}.{key}"
        if key in SCHEMA_KEYWORDS:
            yield from _unknown_keywords(value, where)
        elif key in SCHEMA_MAP_KEYWORDS:
            for name, one in value.items() if isinstance(value, dict) else ():
                yield from _unknown_keywords(one, f"{where}.{name}")
        elif key not in OTHER_KEYWORDS and not str(key).startswith("x-"):
            yield where


def _unknown_keys(value: Any, rule: dict, schema: dict, kind: str, path: str) -> Iterator[str]:
    """The places in `value` whose key `rule`, a part of MIF's ontology schema, does not
    define. A rule that names no key at all limits none."""
    if "$ref" in rule:
        kind = rule["$ref"].rsplit("/", 1)[-1]
        rule = schema.get("$defs", {}).get(kind, {})
    known, others = rule.get("properties", {}), rule.get("additionalProperties")
    if known and kind in ("schema", "propertySchema"):  # a JSON Schema: more keys than MIF lists
        yield from _unknown_keywords(value, path)
    elif isinstance(value, list):
        for i, item in enumerate(value):
            name = item.get("name", i) if isinstance(item, dict) else i
            yield from _unknown_keys(item, rule.get("items", {}), schema, kind, f"{path}.{name}")
    elif isinstance(value, dict):
        for key, item in value.items():
            where = f"{path}.{key}" if path else str(key)
            if key in known:
                yield from _unknown_keys(item, known[key], schema, key, where)
            elif isinstance(others, dict):
                yield from _unknown_keys(item, others, schema, kind, where)
            elif known and key not in EXTRA_KEYS.get(kind, ()):
                yield where


def unknown_keys(ontology: Any, schema_path: Path) -> list[str]:
    """Every key that MIF's ontology schema does not define. The schema accepts such a key,
    and MIF's generator drops it, so a misspelled one would go unnoticed."""
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    return [f"  - {where}: unknown key" for where in _unknown_keys(ontology, schema, schema, "", "")]


def _same(one: Any, other: Any) -> bool:
    return json.dumps(one, sort_keys=True, default=str) == json.dumps(other, sort_keys=True, default=str)


# field -> {the trait that defines it: (its definition, the traits whose definition it overrides)}
Definitions = dict[str, dict[str, tuple[Any, frozenset[str]]]]


def _add(found: Definitions, more: Definitions) -> None:
    """Add definitions. One trait that is reached on two paths can override more on one of them."""
    for field, definitions in more.items():
        here = found.setdefault(field, {})
        for trait, (definition, overrides) in definitions.items():
            here[trait] = (definition, overrides | (here[trait][1] if trait in here else frozenset()))


def _trait_fields(traits: dict[str, dict], name: str, path: tuple[str, ...] = ()) -> Definitions:
    """Every definition that the trait `name` has or inherits, by field."""
    found: Definitions = {}
    if name not in traits or name in path:
        return found
    for parent in _names(traits[name], "extends"):
        _add(found, _trait_fields(traits, parent, (*path, name)))
    for field, definition in _mapping(traits[name], "fields").items():
        below = found.get(field, {})
        overrides = frozenset(below).union(*(o for _, o in below.values()))
        found[field] = {name: (definition, overrides)}
    return found


def trait_conflicts(oid: str, corpus: dict[str, dict]) -> dict[tuple[str, str], list[str]]:
    """{(entity type, field): the traits} where the traits of an entity type of the chain
    define one field differently (SPECIFICATION.md 10.8.6). A field that the entity type
    defines itself is settled."""
    traits = visible_traits(oid, corpus)
    types = {et.get("name"): et for one in chain(oid, corpus) for et in _entity_types(corpus[one]["data"])}
    conflicts = {}
    for name, et in types.items():
        found: Definitions = {}
        for trait in _names(et, "traits"):
            _add(found, _trait_fields(traits, trait))
        own = _mapping(_mapping(et, "schema"), "properties")
        for field, definitions in found.items():
            overridden = frozenset().union(*(o for _, o in definitions.values()))
            left = [trait for trait in definitions if trait not in overridden]
            if field not in own and any(
                    not _same(definitions[trait][0], definitions[left[0]][0]) for trait in left):
                conflicts[str(name), str(field)] = sorted(left)
    return conflicts


def relationship_conflicts(oid: str, corpus: dict[str, dict]) -> dict[tuple[str, str], list[str]]:
    """{(relationship, field): the ontologies} where the nearest ontologies of the chain that
    state a field of a relationship state it differently (SPECIFICATION.md 10.8.7)."""
    above = {one: set(chain(one, corpus)) - {one} for one in chain(oid, corpus)}
    stated: dict[tuple[str, str], dict[str, Any]] = {}
    for one in above:
        for name, relationship in _mapping(corpus[one]["data"], "relationships").items():
            for field, value in relationship.items() if isinstance(relationship, dict) else ():
                if field in ("from", "to") and isinstance(value, list):
                    value = sorted({str(v) for v in value})  # the order has no meaning
                if field != "description":  # it is for people
                    stated.setdefault((str(name), str(field)), {})[one] = value
    conflicts = {}
    for place, values in stated.items():
        nearest = [one for one in values if not any(one in above[other] for other in values)]
        if any(not _same(values[one], values[nearest[0]]) for one in nearest):
            conflicts[place] = sorted(nearest)
    return conflicts


def check_conflicts(oid: str, corpus: dict[str, dict]) -> list[str]:
    """The conflicts that arise in ontology `oid`. One that an ontology it extends already
    has is reported there."""
    parents = [p for p in corpus[oid]["extends"] if p in corpus]
    errors = []
    inherited = {place for p in parents for place in trait_conflicts(p, corpus)}
    for (name, field), traits in trait_conflicts(oid, corpus).items():
        if (name, field) not in inherited:
            errors.append(f"  - entity_type '{name}': its traits {traits} define the field '{field}' "
                          "differently; define it in the entity type")
    inherited = {place for p in parents for place in relationship_conflicts(p, corpus)}
    for (name, field), ontologies in relationship_conflicts(oid, corpus).items():
        if (name, field) not in inherited:
            errors.append(f"  - relationship '{name}': {ontologies} state '{field}' differently; "
                          "state it in this ontology")
    return errors


def _subtype_cycles(graph: dict[str, dict]) -> list[str]:
    """Cycle detection over the subtype_of graph via graphlib.TopologicalSorter, which
    reports the ACTUAL cycle nodes (not every type that merely depends on a cycle) and is
    iterative (no recursion limit). Self-edges are handled by the caller."""
    ts: TopologicalSorter = TopologicalSorter()
    for n, info in graph.items():
        preds = [p for p in info.get("subtype_of", []) if p in graph and p != n]
        ts.add(n, *preds)
    try:
        ts.prepare()
    except CycleError as e:
        cycle = e.args[1] if len(e.args) > 1 else []
        return [f"  - subtype_of cycle: {' -> '.join(str(c) for c in cycle)}"]
    return []


def check_subtype_of(ontology: dict, visible: dict[str, dict]) -> list[str]:
    """Entity-type subsumption integrity for one ontology, resolved against `visible`
    (its own types ∪ those of every ontology it extends): every `subtype_of` parent must
    resolve to a visible type, no type may be its own subtype, a subtype's `required` set
    must include each parent's (substitutability), and the graph must be acyclic.
    """
    errors: list[str] = []
    local = _type_info(ontology)
    for name, info in local.items():
        for p in info["subtype_of"]:
            if p == name:
                errors.append(f"  - entity_type '{name}': subtype_of cannot reference itself")
                continue
            parent = visible.get(p)
            if parent is None:
                errors.append(
                    f"  - entity_type '{name}': subtype_of parent '{p}' is not a declared "
                    f"entity type in this ontology or any it extends"
                )
                continue
            missing = parent["required"] - info["required"]
            if missing:
                errors.append(
                    f"  - entity_type '{name}': subtype_of '{p}' but its required set is missing "
                    f"parent field(s) {sorted(missing)} (a subtype must require at least the parent's)"
                )
    # Cycle detection over LOCAL types only: a cycle is attributed to the ontology that
    # declares it, not re-reported by every descendant. check_chain finds one that a
    # replaced type makes with inherited types.
    errors.extend(_subtype_cycles(local))
    return errors


def check_content(ontology: Any, oid: str | None, schema_path: Path, corpus: dict[str, dict]) -> list[str]:
    """What is wrong in one ontology, whether it is a file or an example in the documentation."""
    errors = _ajv_validate(ontology, schema_path)
    if not isinstance(ontology, dict):
        return errors
    errors.extend(unknown_keys(ontology, schema_path))
    errors.extend(unusable_names(ontology))
    # An ontology without an id is not in the corpus: check it against its own types.
    visible = visible_types(oid, corpus) if oid in corpus else _type_info(ontology)
    errors.extend(check_subtype_of(ontology, visible))
    errors.extend(f"  - extends '{parent}', but no ontology in the corpus has that id"
                  for parent in _names(_mapping(ontology, "ontology"), "extends") if parent not in corpus)
    return errors


def _in_circles(links: dict[str, list[str]]) -> set[str]:
    """The names that lead back to themselves."""
    found = set()
    for start in links:
        seen: set[str] = set()
        waiting = list(links[start])
        while waiting:
            name = waiting.pop()
            if name in links and name not in seen:
                seen.add(name)
                waiting.extend(links[name])
        if start in seen:
            found.add(start)
    return found


def _missing_fields(types: dict[str, dict]) -> set[tuple[str, str, str]]:
    """(subtype, parent, field) for each field that a parent requires and its subtype does not."""
    return {(name, parent, field) for name, info in types.items() for parent in info["subtype_of"]
            if parent in types for field in types[parent]["required"] - info["required"]}


def check_chain(oid: str, corpus: dict[str, dict]) -> list[str]:
    """What is wrong only once the definitions of the chain of ontology `oid` have replaced
    each other (SPECIFICATION.md 10.8.7): an inherited subtype that no longer requires what
    its parent does, and types or traits that lead back to themselves. What an ontology that
    it extends already has is reported there, and what its own types have among themselves
    by check_subtype_of."""
    parents = [p for p in corpus[oid]["extends"] if p in corpus]
    types, own = visible_types(oid, corpus), corpus[oid]["types"]
    above = [visible_types(p, corpus) for p in parents]
    missing = {gap for gap in _missing_fields(types) if gap[0] not in own}.difference(*map(_missing_fields, above))
    errors = [f"  - inherited entity_type '{name}': does not require the field '{field}' of its parent "
              f"'{parent}', which another definition replaces" for name, parent, field in sorted(missing)]

    def type_circles(some: dict[str, dict]) -> set[str]:
        return _in_circles({n: [p for p in info["subtype_of"] if p != n] for n, info in some.items()})

    def trait_circles(one: str) -> set[str]:
        return _in_circles({n: _names(t, "extends") for n, t in visible_traits(one, corpus).items()})

    circles = type_circles(types).difference(*map(type_circles, above))
    if circles - type_circles(own):  # name all of them: one of the own types can close it
        errors.append(f"  - entity types {sorted(circles)}: subtype_of leads back to each of them")
    circles = trait_circles(oid).difference(*map(trait_circles, parents))
    if circles:
        errors.append(f"  - traits {sorted(circles)}: extends leads back to each of them")
    return errors


def check_names(oid: str, corpus: dict[str, dict]) -> list[str]:
    """What is wrong with the definitions of one ontology of the corpus in its chain."""
    errors = [f"  - extends: the chain leads back to '{oid}'"] if _extends_itself(oid, corpus) else []
    errors.extend(f"  - {use} '{name}' is not defined in this ontology or any it extends"
                  for use, name in undefined_names(oid, corpus))
    return errors + check_conflicts(oid, corpus) + check_chain(oid, corpus)


def validate_ontology(ontology_path: Path, schema_path: Path, corpus: dict[str, dict]) -> list[str]:
    """Validate a single ontology file."""
    errors = []
    try:
        ontology = load_yaml(ontology_path)
        oid = _ontology_id(ontology)
        errors.extend(check_content(ontology, oid, schema_path, corpus))
        # The corpus keeps one file for each id, so the names in the other are not checked.
        loaded = corpus.get(oid) if oid else None
        if loaded and loaded["file"] != ontology_path.name:
            errors.append(f"  - id '{oid}' is also the id of {loaded['file']}")
            return errors
        if loaded and loaded["file"] != f"{oid}.ontology.yaml":
            # The site looks a released file up by its name, and the index by its id.
            errors.append(f"  - id '{oid}' needs the file name {oid}.ontology.yaml")
        if loaded:
            errors.extend(check_names(oid, corpus))
    except yaml.YAMLError as e:
        errors.append(f"  - YAML parse error: {e}")
    except Exception as e:
        errors.append(f"  - Unexpected error: {e}")
    return errors


def _by_name(value: Any) -> dict:
    """The entries of a section by name. A section is a mapping or a list of named entries."""
    if isinstance(value, dict):
        return value
    items = value if isinstance(value, list) else []
    return {str(v.get("name", i)) if isinstance(v, dict) else str(i): v for i, v in enumerate(items)}


def _joined(example: dict, block: dict) -> tuple[dict, bool]:
    """The example with the sections of a further block, and whether that block shows
    something again that the example has already."""
    result, again = dict(example), False
    for section, value in block.items():
        before = result.get(section)
        if not before or type(before) is not type(value):
            again |= section in result
            result[section] = value
            continue
        old, new = _by_name(before), _by_name(value)
        again |= not old.keys().isdisjoint(new)
        if isinstance(value, dict):
            result[section] = {**old, **new}
        else:  # a name that one block lists twice stays there twice
            result[section] = [v for v in before if v not in [old[n] for n in old.keys() & new.keys()]] + value
    return result, again


def _is_front_matter(data: dict) -> bool:
    """Whether a mapping is the front matter of a document, which can also have the keys
    `ontology` and `relationships`. No document has the other sections of an ontology."""
    if data.keys() & (set(SECTIONS) - {"ontology", "relationships"}) or isinstance(data.get("relationships"), dict):
        return False
    return (isinstance(data.get("namespace"), str) or isinstance(data.get("relationships"), list)
            or bool(data.keys() & {"type", "created"}))


def documentation_examples(text: str) -> Iterator[dict | Exception]:
    """The ontologies that the YAML blocks of a page show, and an error for each block that
    cannot be read. A block without an `ontology` header continues the one before it, as the
    steps of a tutorial do. Where it shows something again, the example so far counts too.
    The front matter of a document is left out."""
    example: dict = {}
    for _, _, block in re.findall(r"(?ms)^([ \t]*)(```+|~~~+)[ \t]*ya?ml\b[^\n]*\n(.*?)^\1\2", text):
        block = textwrap.dedent(block)
        if not re.search(rf"(?m)^({'|'.join(SECTIONS)})\b", block):
            continue
        try:
            documents = list(yaml.load_all(block, Loader=_TextDateLoader))  # noqa: S506 -- a SafeLoader
        except yaml.YAMLError as e:
            yield e
            continue
        for data in documents:
            if data is not None and not isinstance(data, dict):
                yield ValueError(f"a mapping was expected, not {data!r}")
                continue
            if not data or not data.keys() & set(SECTIONS) or _is_front_matter(data):
                continue
            if "ontology" in data and example:
                yield example
                example = {}
            joined, again = _joined(example, data)
            if again:
                yield example
            example = joined
    if example:
        yield example


def check_documentation(repo_root: Path, schema_path: Path, corpus: dict[str, dict]) -> dict[str, list[str]]:
    """Every error in the ontology examples of the documentation, by page."""
    pages = [p for pattern in ("*.md", "ontologies/*.md", "docs/**/*.md", "docs/**/*.mdx")
             for p in repo_root.glob(pattern)]
    all_errors: dict[str, list[str]] = {}
    for page in sorted(pages):
        errors: list[str] = []
        for example in documentation_examples(page.read_text(encoding="utf-8")):
            try:
                if isinstance(example, Exception):
                    raise example
                oid = _ontology_id(example) or "without an id"
                if oid.startswith("<"):  # a template, with placeholders for its values
                    found = unknown_keys(example, schema_path)
                else:
                    known = {**corpus, oid: _corpus_entry(example, page.name)}
                    found = check_content(example, oid, schema_path, known) + check_names(oid, known)
                errors.extend(f"  - example '{oid}': {error.removeprefix('  - ')}" for error in found)
            except Exception as e:  # noqa: BLE001 -- an example that cannot be checked fails, and only it
                errors.append(f"  - an ontology example cannot be checked: {type(e).__name__}: {e}")
        if errors:
            all_errors[str(page.relative_to(repo_root))] = list(dict.fromkeys(errors))
    return all_errors


def check_repository(repo_root: Path, schema_path: Path) -> dict[str, list[str]]:
    """Every error in the repository's ontologies and in the examples of its documentation,
    by file. No ontology at all is an error."""
    files = sorted((repo_root / "ontologies").glob("*.ontology.yaml"))
    if not files:
        return {"ontologies": ["  - no *.ontology.yaml file found"]}

    corpus = load_ontology_corpus(repo_root)
    all_errors: dict[str, list[str]] = {}
    for ontology_file in files:
        errors = validate_ontology(ontology_file, schema_path, corpus)
        if errors:
            all_errors[str(ontology_file.relative_to(repo_root))] = errors
    return {**all_errors, **check_documentation(repo_root, schema_path, corpus)}


def main():
    """Main entry point."""
    repo_root = Path(__file__).parent.parent
    schema_env = os.environ.get("ONTOLOGY_SCHEMA_PATH")
    schema_path = Path(schema_env) if schema_env else repo_root / "schema" / "ontology.schema.json"

    if not schema_path.exists():
        print(f"ERROR: Schema not found: {schema_path}")
        print("Set ONTOLOGY_SCHEMA_PATH, or fetch it first "
              "(see ci.yml's 'Validate ontology files' step).")
        sys.exit(1)

    all_errors = check_repository(repo_root, schema_path)
    if all_errors:
        print("Ontology validation FAILED:")
        for file_path, errors in all_errors.items():
            print(f"\n{file_path}:")
            for error in errors:
                print(error)
        sys.exit(1)

    print("All ontology files, and the ontology examples in the documentation, validated successfully.")
    sys.exit(0)


if __name__ == "__main__":
    main()
