# SPDX-License-Identifier: BSD-3-Clause
from pathlib import Path
import json

import pandas as pd
import polars as pl
import pytest

import whyqd as qd
from whyqd.parsers.definition import DefinitionParser
from whyqd.parsers.format import FormatParser

DEFINITIONS = DefinitionParser()
DIRECTORY = Path(__file__).resolve().parent / "data"
DATA_MODEL = {"SINGLE": DEFINITIONS.load(source=DIRECTORY / "raw_E06000044_014_0.data")}
SCHEMA_SOURCE = DIRECTORY / "test_schema.schema"
SCHEMA_DATA = {
    # The stored schema is 1.x's, so it is compared as whyqd reads it
    "SOURCE": FormatParser().upgrade(DEFINITIONS.load(source=SCHEMA_SOURCE)),
    "DERIVED": DEFINITIONS.load(source=DIRECTORY / "test_derived_schema.schema"),
}


class TestSchema:
    def test_create(self):
        s = qd.SchemaDefinition()
        field: qd.models.FieldModel = {
            "name": "test_field",
            "type": "string",
            "constraints": {
                "required": True,
                "category": [
                    {"name": "dog", "description": "A type of mammal"},
                    {"name": "cat", "description": "A different type of mammal"},
                    {"name": "mouse", "description": "A small type of mammal"},
                ],
            },
        }
        schema: qd.models.SchemaModel = {
            "name": "test_schema",
        }
        s.set(schema=schema)
        s.fields.add(term=field)

    def test_load(self):
        s = qd.SchemaDefinition(source=SCHEMA_SOURCE)
        d = s.exclude_uuid(model=s.get)
        D = s.exclude_uuid(model=SCHEMA_DATA["SOURCE"])
        d.pop("version", None)
        D.pop("version", None)
        assert json.dumps(d) == json.dumps(D)

    def test_build(self):
        s = qd.SchemaDefinition()
        details = {
            "name": SCHEMA_DATA["SOURCE"]["name"],
            "title": SCHEMA_DATA["SOURCE"]["title"],
            "description": SCHEMA_DATA["SOURCE"]["description"],
        }
        s.set(schema=details)
        s.fields.add_multi(terms=SCHEMA_DATA["SOURCE"]["fields"])
        # also this https://github.com/samuelcolvin/pydantic/issues/1283#issuecomment-594041870
        # foo_excludes = {idx: {"id"} for idx in range(len(my_bar.foos))}
        # my_bar.model_dump(exclude={"foos": foo_excludes})
        # https://pydantic-docs.helpmanual.io/usage/exporting_models/#advanced-include-and-exclude
        schema_exclude = {
            f_idx: (
                {
                    "uuid": ...,
                    "constraints": {"category": {c_idx: {"uuid"} for c_idx in range(len(f.constraints.category))}},
                }
                if f.constraints
                else {"uuid"}
            )
            for f_idx, f in enumerate(s.get.fields)
        }
        d = s.get.model_dump(
            by_alias=True, exclude_defaults=True, exclude_none=True, exclude={"uuid": ..., "fields": schema_exclude}
        )
        # d = s.exclude_uuid(model=s.get)
        D = s.exclude_uuid(model=SCHEMA_DATA["SOURCE"])
        d.pop("version", None)
        D.pop("version", None)
        assert json.dumps(d) == json.dumps(D)

    def test_derive(self):
        s = qd.SchemaDefinition()
        s.derive_model(data=DATA_MODEL["SINGLE"])
        d = s.get_json(hide_uuid=True)
        D = s.exclude_uuid(model=SCHEMA_DATA["DERIVED"])
        D["name"] = s.get.name
        D.pop("version", None)
        # The stored schema is 1.x's, with its file's row count; a derived one has none, its data source holding it
        D.pop("index")
        saved = {FormatParser.CONTEXT: FormatParser().context_iri(version="2.0"), "formatVersion": "2.0"}
        assert json.loads(d) == saved | D

    def test_a_field_without_categories_says_so(self):
        schema = qd.SchemaDefinition(source={"name": "s", "fields": [{"name": "a", "type": "string"}]})
        with pytest.raises(ValueError, match=r"\[whyqd:field-no-categories\]"):
            schema.fields.get_category(name="a", category="x")


class TestCategoriesFromData:
    """A field's categories are a column's distinct terms, in the order they first appear, with no missing value."""

    def categories(self, terms, dtype="string", **settings) -> list:
        schema = qd.SchemaDefinition(source={"name": "s", "fields": [{"name": "a", "type": dtype}]})
        schema.fields.set_categories(name="a", terms=terms, **settings)
        return [c.name for c in schema.fields.get(name="a").constraints.category]

    def test_a_table_gives_its_columns_terms(self):
        table = pl.DataFrame({"__row__": [0, 1, 2, 3], "a": ["y", None, "x", "y"]})
        assert self.categories(table) == ["y", "x"]

    def test_a_column_or_a_list_gives_its_terms(self):
        assert self.categories(pl.Series("a", ["y", "x", "y"])) == ["y", "x"]
        assert self.categories(["x", "y"]) == ["x", "y"]

    def test_a_list_column_gives_each_item_once(self):
        table = pl.DataFrame({"a": [["x", "y"], ["y", None], None]})
        assert self.categories(table, dtype="list") == ["x", "y"]

    def test_a_list_of_lists_gives_each_item_once(self):
        assert self.categories([["x", "y"], ["y"]], has_list=True) == ["x", "y"]

    @pytest.mark.parametrize("method", ["set_categories", "source_terms"])
    @pytest.mark.parametrize("terms", [pd.DataFrame({"a": ["x"]}), pd.Series(["x"], name="a"), None])
    def test_terms_not_in_polars_or_a_list_are_refused(self, method, terms):
        schema = qd.SchemaDefinition(source={"name": "s", "fields": [{"name": "a", "type": "string"}]})
        with pytest.raises(TypeError, match=r"Polars.*\[whyqd:terms-form\]"):
            getattr(schema.fields, method)(name="a", terms=terms)
        assert schema.fields.get(name="a").constraints is None
