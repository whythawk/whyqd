# SPDX-License-Identifier: BSD-3-Clause
from pathlib import Path

import pytest

import whyqd as qd
from whyqd.crosswalk.actions import actions
from whyqd.dtypes import ActionKind
from whyqd.models import CatalogueModel
from whyqd.parsers.catalogue import CatalogueParser

PAGES = Path(__file__).resolve().parent.parent / "docs" / "actions"

# Every field an action's examples name, so each example parses as written
SOURCE = {
    "name": "examples-source",
    "fields": [
        {"name": name, "type": "string"}
        for name in [
            "income",
            "expenses",
            "Mandatory Relief Amount",
            "Discretionary Relief Amount",
            "Small Business Rate Relief Amount",
            "Field",
            "1990",
            "1991",
            "1992",
            "1993",
            "Primary Liable party name",
            "Account Start date",
            "Current Relief Award Start Date",
            "separate_column",
            "Reference 1",
            "Reference 2",
            "Reference 3",
        ]
    ]
    + [
        {
            "name": "Current Relief Type",
            "type": "string",
            "constraints": {"category": [{"name": "Sports Club (Registered CASC)"}, {"name": "Mandatory"}]},
        },
        {
            "name": "Additional Relief Amount",
            "type": "number",
            "constraints": {"category": [{"name": True}, {"name": False}]},
        },
    ],
}
DESTINATION = {
    "name": "examples-destination",
    "fields": [
        {"name": "total", "type": "number"},
        {"name": "laReliefExemptionAmount", "type": "list"},
        {"name": "la_code", "type": "string"},
        {"name": "NewField", "type": "string"},
        {"name": "year", "type": "string"},
        {"name": "values", "type": "string"},
        {"name": "occupant_name", "type": "string"},
        {"name": "occupation_state", "type": "boolean"},
        {"name": "occupation_state_date", "type": "date"},
        {"name": "new_1", "type": "string"},
        {"name": "new_2", "type": "string"},
        {"name": "new_3", "type": "string"},
        {"name": "new_4", "type": "string"},
        {"name": "reference", "type": "string"},
        {
            "name": "occupation_state_reliefs",
            "type": "string",
            "constraints": {"category": [{"name": "other"}, {"name": "retail"}]},
        },
    ],
}
EXAMPLES = [(name, example) for name, action in actions.items() for example in action.examples]


class TestExamples:
    def test_every_action_has_a_template_and_an_example(self):
        assert all(action.templates and action.examples for action in actions.values())

    @pytest.mark.parametrize("name, example", EXAMPLES)
    def test_every_example_parses(self, name, example):
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(crosswalk={"name": "examples"}, schema_source=SOURCE, schema_destination=DESTINATION)
        assert crosswalk.actions.parse(script=example).action.name == name


class TestCatalogue:
    def test_every_action_has_an_entry_by_name(self):
        catalogue = qd.CrosswalkDefinition.catalogue()
        assert [entry.name for entry in catalogue.actions] == sorted(actions)

    def test_an_entry_is_found_in_any_case(self):
        assert qd.CrosswalkDefinition.catalogue().get("rename").name == "RENAME"
        assert qd.CrosswalkDefinition.catalogue().get("RENAMED") is None

    def test_an_entry_holds_what_its_action_declares(self):
        entry = qd.CrosswalkDefinition.catalogue().get("CALCULATE")
        assert entry.kind == ActionKind.SCHEMA.value
        assert entry.structure == ["modifier", "field"]
        assert [m.name for m in entry.modifiers] == ["+", "-"]
        assert entry.reads_as == "number"
        assert qd.CrosswalkDefinition.catalogue().get("PIVOT_LONGER").melts
        assert qd.CrosswalkDefinition.catalogue().get("DELETE_ROWS").structure == ["rows"]

    def test_it_round_trips_as_json(self):
        catalogue = qd.CrosswalkDefinition.catalogue()
        assert CatalogueModel.model_validate_json(catalogue.model_dump_json()) == catalogue
        assert "actions" in CatalogueModel.model_json_schema()["properties"]

    def test_the_summary_is_the_catalogue_rendered(self):
        parser = CatalogueParser()
        page = PAGES / f"{parser.INDEX}{parser.SUFFIX}"
        assert page.read_text(encoding="utf-8") == parser.summary(parser.build()), (
            "The summary differs from the catalogue. Write the pages again: "
            "`CatalogueParser().write(directory='docs/actions')`."
        )

    def test_the_summary_says_what_each_script_contains(self):
        catalogue, parser = CatalogueParser().build(), CatalogueParser()
        field, term, text, source, terms, rows = parser.PARTS
        assert {entry.name: parser.contents(entry) for entry in catalogue.actions} == {
            "CALCULATE": {field: "X", source: "[m X,]"},
            "CATEGORISE": {field: "X", term: "X", source: "X", terms: "[X,]"},
            "COLLATE": {field: "X", source: "[X, m,]"},
            "DEBLANK": {},
            "DEDUPE": {},
            "DELETE_ROWS": {rows: "[X,]"},
            "NEW": {field: "X", text: "[X]"},
            "PIVOT_CATEGORIES": {field: "X", source: "X", rows: "[X,]"},
            "PIVOT_LONGER": {field: "[X, X]", source: "[X,]"},
            "RENAME": {field: "X", source: "[X]"},
            "SELECT": {field: "X", source: "[X,]"},
            "SELECT_NEWEST": {field: "X", source: "[X m X,]"},
            "SELECT_OLDEST": {field: "X", source: "[X m X,]"},
            "SEPARATE": {field: "[X,]", text: "X", source: "[X]"},
            "UNITE": {field: "X", text: "X", source: "[X,]"},
        }

    @pytest.mark.parametrize("name", sorted(actions))
    def test_each_page_is_its_entry_rendered(self, name):
        parser = CatalogueParser()
        page = PAGES / f"{name.lower()}{parser.SUFFIX}"
        assert page.read_text(encoding="utf-8") == parser.page(parser.build().get(name)), (
            f"`{page.name}` differs from the catalogue. Write the pages again: "
            "`CatalogueParser().write(directory='docs/actions')`."
        )
