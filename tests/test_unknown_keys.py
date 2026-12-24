# SPDX-License-Identifier: BSD-3-Clause
"""A key that a definition does not have is reported, wherever in a definition it is written."""

import json
import warnings
from pathlib import Path

import pytest
from click.testing import CliRunner

import whyqd as qd
from whyqd.cli import whyqd
from whyqd.parsers.definition import DefinitionParser
from whyqd.parsers.format import FormatParser

DATA = Path(__file__).resolve().parent / "data"
SCHEMA = {"formatVersion": "2.0", "name": "trees", "fields": [{"name": "girth", "type": "number"}]}
CODE = r" \[whyqd:key-unknown\]$"


def unknown(call) -> list[str]:
    """Each unknown key that `call` warns of."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        call()
    return [str(w.message) for w in caught if "key-unknown" in str(w.message)]


def build(kind: str, source: dict | Path) -> list[str]:
    return unknown(lambda: DefinitionParser().build(kind=FormatParser.KINDS[kind], source=source))


class TestMessage:
    @pytest.mark.parametrize(
        ("field", "says"),
        [
            ({"constraint": {"required": True}}, "of field `girth`, so whyqd ignores it. Use `constraints`."),
            ({"item_type": "string"}, "of field `girth`, so whyqd ignores it. Use `itemType`."),
            ({"format": {"groupChar": ","}}, "of field `girth`, so whyqd ignores it. Write it in `policy`."),
            ({"required": True}, "of field `girth`, so whyqd ignores it. Write it in `constraints`."),
            ({"colour": "red"}, "of field `girth`, so whyqd ignores it. Correct it, or remove it."),
            (
                {"constraints": {"minimun": 1}},
                "of field `girth`'s `constraints`, so whyqd ignores it. Use `minimum`.",
            ),
        ],
    )
    def test_it_says_where_and_what_to_do(self, field, says):
        (key,) = field["constraints"] if "constraints" in field else field
        source = SCHEMA | {"fields": [SCHEMA["fields"][0] | field]}
        assert build("schema", source) == [f"`{key}` is not a key {says} [whyqd:key-unknown]"]

    def test_each_is_reported_once(self):
        source = SCHEMA | {"licence": "CC0", "fields": [SCHEMA["fields"][0] | {"colour": "red", "size": 1}]}
        assert [m.split("`")[1] for m in build("schema", source)] == ["colour", "size", "licence"]


class TestEveryKind:
    """An unknown key is added to each part of each saved definition in turn, so no kind and no level is left out."""

    @pytest.fixture(scope="class")
    def saved(self, tmp_path_factory) -> dict[str, dict]:
        folder = tmp_path_factory.mktemp("kinds")
        (folder / "trees.csv").write_text("kind,girth\nOak,1\nAsh,2\n", encoding="utf-8")
        source = qd.DataSourceDefinition()
        source.derive_model(source=folder / "trees.csv", mimetype="csv")
        read = qd.SchemaDefinition()
        read.derive_model(data=source.get)
        wanted = qd.SchemaDefinition()
        wanted.set(schema={"name": "wanted", "citation": {"author": "A", "title": "T"}})
        wanted.fields.add_multi(
            terms=[
                {"name": "species", "type": "string", "constraints": {"enum": [{"name": "oak"}, {"name": "ash"}]}},
                {"name": "size", "type": "number", "constraints": {"minimum": 0}},
            ]
        )
        read.fields.set_categories(name="kind", terms=["Oak", "Ash"])
        walk = qd.CrosswalkDefinition()
        walk.set(crosswalk={"name": "walk"}, schema_source=read, schema_destination=wanted)
        walk.actions.add_multi(
            terms=[
                {"script": "RENAME > 'size' < ['girth']", "reason": {"comment": "The same measure"}},
                "CATEGORISE > 'species'::'oak' < 'kind'::['Oak']",
                "CATEGORISE > 'species'::'ash' < 'kind'::['Ash']",
            ]
        )
        run = qd.TransformDefinition(crosswalk=walk, data_source=source.get)
        run.process()
        run.save(path=folder / "out.parquet")
        definitions = {"schema": wanted, "crosswalk": walk, "datasource": source, "transform": run}
        kinds = {kind: json.loads(made.get_json()) for kind, made in definitions.items()}
        kinds["termlist"] = {"name": "list", "release": "1", "terms": [{"code": "a", "label": "A"}]}
        kinds["correspondence"] = {
            "name": "pairs",
            "release": "1",
            "object": {"source": "list", "version": "1", "checksum": source.get.checksums[0].model_dump(mode="json")},
            "mappings": [{"subjectLabel": "Oak", "objectLabel": "oak", "predicate": "skos:exactMatch"}],
        }
        return kinds

    def places(self, value, path=()):
        """The path to each dictionary, but for a policy, which refuses an unknown key, those that may have any, and
        the checksums of a crosswalk's schemas, which whyqd writes and does not read."""
        left_out = ["policy", "attributes", "cellTypes", "numberFormats"]
        if path and path[-1] in FormatParser.SCHEMAS:
            left_out.append("checksums")
        if isinstance(value, dict):
            yield path
            for key, each in value.items():
                if key not in left_out:
                    yield from self.places(each, (*path, key))
        elif isinstance(value, list):
            for at, each in enumerate(value):
                yield from self.places(each, (*path, at))

    @pytest.mark.parametrize("kind", FormatParser.KINDS)
    def test_a_key_is_found_at_every_level(self, saved, kind):
        assert build(kind, saved[kind]) == []
        places = list(self.places(saved[kind]))
        for place in places:
            wrong = json.loads(json.dumps(saved[kind]))
            at = wrong
            for step in place:
                at = at[step]
            at["zzz"] = 1
            found = build(kind, wrong)
            assert len(found) == 1 and found[0].startswith("`zzz` is not a key of "), (kind, place, found)

    def test_a_saved_definition_inside_another_keeps_its_format(self, saved):
        walk = saved["crosswalk"]
        assert "formatVersion" in walk and "formatVersion" in saved["schema"]
        assert build("transform", saved["transform"] | {"crosswalk": walk}) == []
        assert build("crosswalk", walk | {"schemaDestination": saved["schema"]}) == []

    def test_deriving_a_schema_has_none(self, saved):
        assert any("profile" in column for column in saved["datasource"]["columns"])
        assert unknown(lambda: qd.SchemaDefinition().derive_model(data=saved["datasource"])) == []


class TestEveryWay:
    def test_a_field(self):
        schema = qd.SchemaDefinition()
        schema.set(schema={"name": "trees"})
        with pytest.warns(UserWarning, match="`colour` is not a key of field `a`.*" + CODE):
            schema.fields.add(term={"name": "a", "type": "string", "colour": "red"})
        with pytest.warns(UserWarning, match="`colour` is not a key of field `a`.*" + CODE):
            schema.fields.update(term={"name": "a", "type": "string", "colour": "red"})
        with pytest.warns(UserWarning, match="`requird` is not a key of field `a`'s `constraints`.*" + CODE):
            schema.fields.set_constraints(name="a", constraints={"requird": True})

    def test_an_action(self):
        walk = qd.CrosswalkDefinition()
        walk.set(crosswalk={"name": "walk"}, schema_source=SCHEMA, schema_destination=SCHEMA)
        script = "RENAME > 'girth' < ['girth']"
        with pytest.warns(UserWarning, match="`reasons` is not a key of the action script.*Use `reason`.*" + CODE):
            walk.actions.add(term={"script": script, "reasons": {"description": "x"}})
        (action,) = walk.actions.get_all()
        with pytest.warns(UserWarning, match="`reasons` is not a key.*" + CODE):
            walk.actions.update(term={"uuid": action.uuid, "script": script, "reasons": {}})

    def test_a_citation(self):
        schema = qd.SchemaDefinition()
        schema.set(schema={"name": "trees"})
        with pytest.warns(UserWarning, match="`license` is not a key of the citation.*Use `licence`.*" + CODE):
            schema.set_citation(citation={"author": "A", "title": "T", "license": "CC0"})

    def test_a_command_warns_and_does_not_fail(self, tmp_path):
        path = tmp_path / "trees.json"
        path.write_text(json.dumps(SCHEMA | {"feilds": []}), encoding="utf-8")
        shown = CliRunner().invoke(whyqd, ["schema", "show", str(path)])
        assert shown.exit_code == 0
        assert shown.stderr.count("`feilds` is not a key of schema `trees`") == 1


class TestStored:
    @pytest.mark.parametrize("path", sorted((DATA / "sample").glob("*/*.TRANSFORM")), ids=lambda p: p.parent.name)
    def test_a_transform_saved_by_1x_has_none(self, path):
        assert build("transform", path) == []
