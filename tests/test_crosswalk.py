# SPDX-License-Identifier: BSD-3-Clause
from pathlib import Path

import datetime
import json
import re

import polars as pl
import pytest

import whyqd as qd
from whyqd.config.settings import settings
from whyqd.crosswalk.actions.categorise import Action as Categorise
from whyqd.crosswalk.actions.pivot_categories import Action as PivotCategories
from whyqd.crud.action import CRUDAction
from whyqd.sources.row_key import RowKeyParser
from whyqd.models import (
    ActionScriptModel,
    ChecksumModel,
    FieldModel,
    PolicyModel,
    ReasonModel,
    ReferenceModel,
    SchemaScriptModel,
)
from whyqd.parsers.definition import DefinitionParser
from whyqd.parsers.format import FormatParser

SOURCE_DIRECTORY = Path(__file__).resolve().parent / "data"
SOURCE_SCHEMA_PATH = SOURCE_DIRECTORY / "test_source_schema.schema"
CROSSWALK_PATH = SOURCE_DIRECTORY / "test_crosswalk.crosswalk"
# The stored crosswalk is 1.x's, so it is compared as whyqd reads it
CROSSWALK = FormatParser().upgrade(DefinitionParser().load(source=CROSSWALK_PATH))
CROSSWALK.pop("version", None)
CROSSWALK["schemaSource"].pop("version", None)
CROSSWALK["schemaDestination"].pop("version", None)
# 1.x wrote a boolean's categories to its schema when an action assigned one
for field in CROSSWALK["schemaDestination"]["fields"]:
    if field["type"] == "boolean":
        del field["constraints"]
DESTINATION_SCHEMA_PATH = SOURCE_DIRECTORY / "test_schema.schema"
SCHEMA_SOURCE = qd.SchemaDefinition(source=SOURCE_SCHEMA_PATH)
SCHEMA_DESTINATION = qd.SchemaDefinition(source=DESTINATION_SCHEMA_PATH)
SCHEMA_SCRIPTS = [
    "NEW > 'la_code' < ['E06000044']",
    "RENAME > 'ba_ref' < ['Property Reference Number']",
    "RENAME > 'prop_ba_rates' < ['Current Rateable Value']",
    "RENAME > 'occupant_name' < ['Primary Liable party name']",
    "RENAME > 'postcode' < ['Full Property Address']",
    "CATEGORISE > 'occupation_state'::False < 'Current Relief Type'::['Empty Property Rate Non-Industrial', 'Empty Property Rate Industrial', 'Empty Property Rate Charitable']",
    "CATEGORISE > 'occupation_state_reliefs'::'small_business' < 'Current Relief Type'::['Small Business Relief England', 'Sbre Extension For 12 Months', 'Supporting Small Business Relief']",
    "CATEGORISE > 'occupation_state_reliefs'::'vacancy' < 'Current Relief Type'::['Empty Property Rate Non-Industrial', 'Empty Property Rate Industrial', 'Empty Property Rate Charitable']",
    "CATEGORISE > 'occupation_state_reliefs'::'retail' < 'Current Relief Type'::['Retail Discount']",
    "CATEGORISE > 'occupation_state_reliefs'::'other' < 'Current Relief Type'::['Sports Club (Registered CASC)', 'Mandatory']",
    "SELECT_NEWEST > 'occupation_state_date' < ['Current Relief Award Start Date' + 'Current Relief Award Start Date', 'Account Start date' + 'Account Start date']",
]
NEW_SCRIPT = "SELECT > 'occupation_state_date' < ['Account Start date', 'Current Relief Award Start Date']"


class TestCrosswalk:
    def test_create_validate(self, tmp_path):
        DIRECTORY = tmp_path
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(
            crosswalk={"name": "test_crosswalk"}, schema_source=SCHEMA_SOURCE, schema_destination=SCHEMA_DESTINATION
        )
        crosswalk.actions.add_multi(terms=SCHEMA_SCRIPTS)
        crosswalk.save(directory=DIRECTORY, hide_uuid=True)
        # Validate
        c = crosswalk.exclude_uuid(model=crosswalk.get)
        c.pop("version", None)
        c["schemaSource"].pop("version", None)
        c["schemaDestination"].pop("version", None)
        assert c == CROSSWALK

    def test_new_leaves_the_destination_field_as_declared(self):
        written = json.loads(SCHEMA_DESTINATION.get_json())
        for field in written["fields"]:
            if field["name"] == "la_code":
                field["constraints"] = {"required": True, "minLength": 9}
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(
            crosswalk={"name": "c"},
            schema_source=SCHEMA_SOURCE,
            schema_destination=qd.SchemaDefinition(source=written),
        )
        crosswalk.actions.add(term=SCHEMA_SCRIPTS[0])
        held = crosswalk.schema_destination.fields.get(name="la_code").constraints
        assert (held.required, held.minLength, held.default) == (True, 9, None)
        assert crosswalk.actions.parse(script=SCHEMA_SCRIPTS[0]).value == "E06000044"

    def test_exclude_uuid_keeps_a_current_format(self):
        schema = {"formatVersion": "2.0", "name": "s", "fields": [{"name": "t", "type": "time"}]}
        source = qd.SchemaDefinition(source=schema)
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(crosswalk={"name": "c"}, schema_source=source, schema_destination=SCHEMA_DESTINATION)
        assert crosswalk.exclude_uuid(model=crosswalk.get)["schemaSource"]["fields"][0]["type"] == "time"

    def test_add_remove_update(self):
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(
            crosswalk={"name": "test_crosswalk"}, schema_source=SCHEMA_SOURCE, schema_destination=SCHEMA_DESTINATION
        )
        # Add
        for script in SCHEMA_SCRIPTS:
            crosswalk.actions.add(term=script)
        # Update
        script = crosswalk.actions.get_all()[-1]
        script.script = NEW_SCRIPT
        crosswalk.actions.update(term=script)
        # Remove
        script = crosswalk.actions.get_all()[0]
        script = crosswalk.actions.remove(name=script.uuid)
        # All there
        cw = {cw.script for cw in crosswalk.actions.get_all()}
        CW = set(SCHEMA_SCRIPTS)
        assert cw - CW == {NEW_SCRIPT}
        assert CW - cw == set([SCHEMA_SCRIPTS[0], SCHEMA_SCRIPTS[-1]])


GOOD = "CATEGORISE > 'group'::'g1' < 'kind'::['t1']"
UNKNOWN = "CATEGORISE > 'group'::'nowhere' < 'kind'::['t2']"


def categories() -> tuple[qd.SchemaDefinition, qd.SchemaDefinition]:
    terms = lambda *names: {"category": [{"name": n} for n in names]}  # noqa: E731
    source = qd.SchemaDefinition(
        source={"name": "source", "fields": [{"name": "kind", "type": "string", "constraints": terms("t1", "t2")}]}
    )
    destination = qd.SchemaDefinition(
        source={
            "name": "destination",
            "fields": [{"name": "group", "type": "string", "constraints": terms("g1", "g2")}],
        }
    )
    return source, destination


class TestCategoryScriptForm:
    @pytest.mark.parametrize(
        "action, script, says",
        [
            (Categorise, "CATEGORISE 'group'::'g1' 'kind'::['t1']", "no source"),
            (Categorise, "CATEGORISE > 'group' < 'kind'::['t1']", "no destination term"),
            (PivotCategories, "PIVOT_CATEGORIES > 'group' < 'kind'", "no header rows"),
            (PivotCategories, "PIVOT_CATEGORIES > 'group' < 'kind'::['t1']", "not whole numbers"),
            (PivotCategories, "PIVOT_CATEGORIES 'group' < 'kind'::[0]", "no destination"),
        ],
    )
    def test_a_missing_part_is_refused(self, action, script, says):
        with pytest.raises(ValueError, match=rf"{says}.*\[whyqd:script-form\]"):
            action().parse(script=script)


class TestCategoryParser:
    @pytest.mark.parametrize(
        "script, says",
        [
            ("PIVOT_CATEGORIES > 'group' < 'kind'", r"no header rows.*\[whyqd:script-form\]"),
            ("CATEGORISE > 'group'::'g1' < 'kind'", r"no source terms.*\[whyqd:script-form\]"),
            ("CATEGORISE > 'group'::'g1' 'kind'::['t1']", r"`<`.*\[whyqd:script-form\]"),
            ("CATEGORISE > 'nowhere'::'g1' < 'kind'::['t1']", r"`nowhere`.*destination.*\[whyqd:field-unknown\]"),
            ("CATEGORISE > 'group'::'g1' < 'nowhere'::['t1']", r"`nowhere`.*source.*\[whyqd:field-unknown\]"),
            ("CATEGORISE > 'group'::'g1' < 'plain'::['t1']", r"`plain`.*no categories.*\[whyqd:field-no-categories\]"),
            ("CATEGORISE > 'group'::'g1' < 'kind'::['t9']", r"`t9`.*`kind`.*`t1` and `t2`.*\[whyqd:category-unknown\]"),
        ],
    )
    def test_refuses_naming_the_fault(self, script, says):
        source, destination = categories()
        source.fields.add(term={"name": "plain", "type": "string"})
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(crosswalk={"name": "c"}, schema_source=source, schema_destination=destination)
        with pytest.raises(ValueError, match=says):
            crosswalk.actions.add(term=script)

    def test_a_booleans_term_takes_no_quotes(self):
        source, destination = categories()
        destination.fields.add(term={"name": "empty", "type": "boolean"})
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(crosswalk={"name": "c"}, schema_source=source, schema_destination=destination)
        with pytest.raises(ValueError, match=r"`'empty'::False`.*\[whyqd:term-boolean\]"):
            crosswalk.actions.add(term="CATEGORISE > 'empty'::'false' < 'kind'::['t1']")
        crosswalk.actions.add(term="CATEGORISE > 'empty'::False < 'kind'::['t1']")

    @pytest.mark.parametrize("term", [True, False])
    @pytest.mark.parametrize("dtype", ["string", "number"])
    @pytest.mark.parametrize("constraints", [{}, {"constraints": {"required": True}}], ids=["none", "required"])
    def test_a_boolean_term_is_only_assigned_to_a_boolean(self, term, dtype, constraints):
        source, destination = categories()
        destination.fields.add(term={"name": "note", "type": dtype, **constraints})
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(crosswalk={"name": "c"}, schema_source=source, schema_destination=destination)
        with pytest.raises(ValueError, match=rf"`note`.*`{dtype}`.*`{term}`.*\[whyqd:field-not-boolean\]"):
            crosswalk.actions.add(term=f"CATEGORISE > 'note'::{term} < 'kind'::['t1']")

    @pytest.mark.parametrize("constraints", [{}, {"constraints": {"required": True}}], ids=["none", "required"])
    def test_assigning_a_boolean_leaves_its_schema_as_declared(self, constraints):
        source, destination = categories()
        destination.fields.add(term={"name": "empty", "type": "boolean", **constraints})
        declared = destination.get_json()
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(crosswalk={"name": "c"}, schema_source=source, schema_destination=destination)
        crosswalk.actions.add(term="CATEGORISE > 'empty'::False < 'kind'::['t1']")
        assert destination.get_json() == declared
        assert crosswalk.schema_destination.get_json() == declared

    @pytest.mark.parametrize(
        "constraints, otherwise",
        [(None, None), ({"enum": [{"name": True}, {"name": False}], "default": {"name": True}}, True)],
        ids=["undeclared", "as 1.x saved it"],
    )
    def test_a_boolean_is_left_empty_unless_its_default_is_declared(self, tmp_path, constraints, otherwise):
        path = tmp_path / "source.csv"
        path.write_text("kind\nt1\n\nt2\n", encoding="utf-8")
        data = qd.DataSourceDefinition()
        data.derive_model(source=path, mimetype="csv")
        field = {"name": "empty", "type": "boolean"} | ({"constraints": constraints} if constraints else {})
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(
            crosswalk={"name": "c"},
            schema_source=categories()[0],
            schema_destination=qd.SchemaDefinition(source={"name": "d", "fields": [field]}),
        )
        crosswalk.actions.add(term="CATEGORISE > 'empty'::False < 'kind'::['t1']")
        transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=data.get)
        transform.process()
        assert transform.data["empty"].to_list() == [False, otherwise, otherwise]


RELIEF_TERMS = [{"name": "retail"}, {"name": "other"}, {"name": "small"}]
AS_BOOLEAN = [{"name": True}, {"name": False}]


def assigning(tmp_path, *scripts: str, flag: str = "string", listed: bool = True) -> tuple:
    """A crosswalk from a council's reliefs and a flag column, to a list of reliefs or one, and its data source.

    Rows: Shop with flag 0, Pub with N, Shop with none, and Pub with 120."""
    path = tmp_path / "source.csv"
    path.write_text("Relief,Flag\nShop,0\nPub,N\nShop,\nPub,120\n", encoding="utf-8")
    data = qd.DataSourceDefinition()
    data.derive_model(source=path, mimetype="csv")
    source = {
        "name": "council",
        "fields": [
            {"name": "Relief", "type": "string", "constraints": {"category": [{"name": "Shop"}, {"name": "Pub"}]}},
            {"name": "Flag", "type": flag, "constraints": {"category": AS_BOOLEAN}},
        ],
    }
    relief = {"name": "relief", "constraints": {"category": RELIEF_TERMS}}
    relief |= {"type": "list", "itemType": "string"} if listed else {"type": "string"}
    crosswalk = qd.CrosswalkDefinition(schema_source=source, schema_destination={"name": "d", "fields": [relief]})
    crosswalk.actions.add_multi(terms=list(scripts))
    return crosswalk, data.get


def found(crosswalk: qd.CrosswalkDefinition, code: str, data_source=None) -> list:
    return [f for f in crosswalk.diagnose(data_source=data_source).findings if f.code == code]


class TestAssignedTerms:
    def test_a_text_field_read_by_presence_is_a_warning(self, tmp_path):
        crosswalk, _ = assigning(tmp_path, "CATEGORISE > 'relief'::'small' < 'Flag'::[True]")
        (warned,) = found(crosswalk, "presence-text")
        assert (warned.kind, warned.field) == ("warning", "Flag")
        assert warned.message == (
            "Action 0 assigns `small` to `relief` by whether `Flag` has a value, but the field is text, so `0`, `N`, "
            "and `-` each count as one. Specify its type as a number, a date, or a boolean."
        )

    def test_with_data_it_shows_the_values_and_how_many_a_number_would_not_count(self, tmp_path):
        crosswalk, data = assigning(tmp_path, "CATEGORISE > 'relief'::'small' < 'Flag'::[True]")
        (warned,) = found(crosswalk, "presence-text", data)
        assert warned.message.endswith(
            " 3 cells have a value, most often `0` (1), `N` (1), and `120` (1); as a number, 2 would be zero or empty."
        )

    def test_a_number_field_read_by_presence_is_not_reported(self, tmp_path):
        crosswalk, _ = assigning(tmp_path, "CATEGORISE > 'relief'::'small' < 'Flag'::[True]", flag="number")
        assert found(crosswalk, "presence-text") == []

    def test_a_source_term_assigned_two_terms_in_a_list_is_a_fact(self, tmp_path):
        crosswalk, _ = assigning(
            tmp_path,
            "CATEGORISE > 'relief'::'retail' < 'Relief'::['Shop']",
            "CATEGORISE > 'relief'::'other' < 'Relief'::['Shop', 'Pub']",
        )
        (fact,) = found(crosswalk, "terms-together")
        assert (fact.kind, fact.field) == ("fact", "relief")
        assert fact.message == (
            "Actions 0 and 1 assign `retail` and `other` to `relief` from `Shop` in `Relief`, so every such row has both."
        )

    def test_a_column_read_by_presence_assigned_two_terms_in_a_list_is_a_fact(self, tmp_path):
        crosswalk, _ = assigning(
            tmp_path,
            "CATEGORISE > 'relief'::'small' < 'Flag'::[True]",
            "CATEGORISE > 'relief'::'other' < 'Flag'::[True]",
            flag="number",
        )
        (fact,) = found(crosswalk, "terms-together")
        assert fact.message == (
            "Actions 0 and 1 assign `small` and `other` to `relief` wherever `Flag` has a value, so every such row has "
            "both."
        )

    def test_different_source_terms_to_different_terms_are_not_reported(self, tmp_path):
        crosswalk, _ = assigning(
            tmp_path,
            "CATEGORISE > 'relief'::'retail' < 'Relief'::['Shop']",
            "CATEGORISE > 'relief'::'other' < 'Relief'::['Pub']",
            "CATEGORISE > 'relief'::'small' < 'Flag'::[True]",
            "CATEGORISE > 'relief'::'other' < 'Flag'::[False]",
            flag="number",
        )
        assert found(crosswalk, "terms-together") == [] and found(crosswalk, "category-overwritten") == []

    def test_two_fields_assigning_one_value_is_a_warning(self, tmp_path):
        crosswalk, _ = assigning(
            tmp_path,
            "CATEGORISE > 'relief'::'retail' < 'Relief'::['Shop']",
            "CATEGORISE > 'relief'::'small' < 'Flag'::[True]",
            flag="number",
            listed=False,
        )
        (warned,) = found(crosswalk, "category-overwritten")
        assert warned.message == (
            "Actions 0 and 1 both assign a term to `relief`, which contains one value, so where both apply, action 1's "
            "replaces the other. Specify the field as a list, or pivot the columns into rows."
        )

    def test_one_source_term_assigned_two_terms_of_one_value_is_a_warning(self, tmp_path):
        crosswalk, _ = assigning(
            tmp_path,
            "CATEGORISE > 'relief'::'retail' < 'Relief'::['Shop']",
            "CATEGORISE > 'relief'::'other' < 'Relief'::['Shop']",
            listed=False,
        )
        assert [f.kind for f in found(crosswalk, "category-overwritten")] == ["warning"]
        assert found(crosswalk, "terms-together") == []

    def test_with_data_it_counts_the_rows_where_both_apply(self, tmp_path):
        # Pub is rows 2 and 4, and as a number Flag has a value in row 4 alone, as `0` is zero and `N` none
        crosswalk, data = assigning(
            tmp_path,
            "CATEGORISE > 'relief'::'retail' < 'Relief'::['Pub']",
            "CATEGORISE > 'relief'::'small' < 'Flag'::[True]",
            flag="number",
            listed=False,
        )
        (warned,) = found(crosswalk, "category-overwritten", data)
        assert warned.message.endswith(" It applies in 1 row.")

    def test_with_data_and_no_row_where_both_apply_it_is_left_out(self, tmp_path):
        crosswalk, data = assigning(
            tmp_path,
            "CATEGORISE > 'relief'::'retail' < 'Relief'::['Shop']",
            "CATEGORISE > 'relief'::'small' < 'Flag'::[True]",
            flag="number",
            listed=False,
        )
        assert found(crosswalk, "category-overwritten") != [] and found(crosswalk, "category-overwritten", data) == []


def listing(*scripts: str) -> list[str]:
    """The `list-items` facts for a crosswalk from a council's reliefs and their amounts, to two lists."""
    names = ("Relief 1", "Relief 2", "Amount 1", "Amount 2", "Amounts")
    fields = [
        {"name": name, "type": "string", "constraints": {"category": [{"name": "Shop"}, {"name": "Pub"}]}}
        for name in names[:2]
    ]
    fields += [{"name": name, "type": "string"} for name in names[2:4]]
    fields += [{"name": "Amounts", "type": "list", "itemType": "string"}]
    reliefs = {"name": "reliefs", "type": "list", "itemType": "string", "constraints": {"category": RELIEF_TERMS}}
    amounts = {"name": "amounts", "type": "list", "itemType": "string"}
    crosswalk = qd.CrosswalkDefinition(
        schema_source={"name": "council", "fields": fields},
        schema_destination={"name": "d", "fields": [reliefs, amounts]},
    )
    crosswalk.actions.add_multi(terms=list(scripts))
    return [f.message for f in crosswalk.diagnose().findings if f.code == "list-items"]


class TestListItems:
    def test_each_lists_items_by_the_actions_that_fill_them(self):
        assert listing(
            "CATEGORISE > 'reliefs'::'retail' < 'Relief 1'::['Shop']",
            "CATEGORISE > 'reliefs'::'other' < 'Relief 1'::['Pub']",
            "CATEGORISE > 'reliefs'::'retail' < 'Relief 2'::['Shop']",
            "COLLATE > 'amounts' < ['Amount 1', 'Amount 1', ~]",
        ) == [
            "Field `reliefs` has 3 items: 1 and 2 from `Relief 1` (actions 0 and 1) and 3 from `Relief 2` (2).",
            "Field `amounts` has 3 items, from action 3: 1 and 2 `Amount 1` and 3 empty.",
        ]

    def test_a_list_collated_from_a_list_is_left_out(self):
        assert listing("COLLATE > 'amounts' < ['Amount 1', 'Amounts']") == []


class TestUnknownCategory:
    def test_refused_when_written(self):
        source, destination = categories()
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(crosswalk={"name": "c"}, schema_source=source, schema_destination=destination)
        with pytest.raises(ValueError, match=r"`nowhere`.*`g1` and `g2`.*\[whyqd:category-unknown\]"):
            crosswalk.actions.add(term=UNKNOWN)

    @pytest.mark.parametrize(
        "named, says",
        [("Busines 7", r"which has 500, the nearest `Business 7`"), ("zzz", r"which has 500, none spelt like it\.")],
    )
    def test_of_many_the_nearest_are_listed(self, named, says):
        _, destination = categories()
        source = qd.SchemaDefinition()
        source.set(schema={"name": "s", "fields": [{"name": "kind", "type": "string"}]})
        source.fields.set_categories(name="kind", terms=[f"Business {n}" for n in range(500)])
        crosswalk = qd.CrosswalkDefinition(schema_source=source, schema_destination=destination)
        with pytest.raises(ValueError, match=says) as refused:
            crosswalk.actions.add(term=f"CATEGORISE > 'group'::'g1' < 'kind'::['{named}']")
        assert str(refused.value).count("`Business") <= settings.REPORT_TERMS

    def test_diagnose_finds_it_and_proposes_dropping_it(self):
        source, destination = categories()
        stored = {"name": "c", "actions": [{"script": GOOD}, {"script": UNKNOWN}]}
        report = qd.CrosswalkDefinition().diagnose(
            crosswalk=stored, schema_source=source, schema_destination=destination, propose=True
        )
        (finding,) = report.findings
        assert finding.code == "category-unknown" and "`nowhere`" in finding.message
        (proposal,) = report.proposals
        assert (proposal.setting, proposal.value) == ("drop", finding.action)

    def test_diagnose_reports_a_coded_refusal_by_its_code(self):
        source, destination = categories()
        stored = {"name": "c", "actions": [{"script": GOOD}, {"script": "RENAME > 'group' < ['nowhere']"}]}
        report = qd.CrosswalkDefinition().diagnose(
            crosswalk=stored, schema_source=source, schema_destination=destination
        )
        assert [(f.code, f.action) for f in report.findings] == [("field-unknown", 1)]

    def test_set_drops_the_actions_named(self):
        source, destination = categories()
        stored = {"name": "c", "actions": [{"script": GOOD}, {"script": UNKNOWN}]}
        report = qd.CrosswalkDefinition().diagnose(
            crosswalk=stored, schema_source=source, schema_destination=destination
        )
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(
            crosswalk=stored, schema_source=source, schema_destination=destination, drop=[report.findings[0].action]
        )
        assert [action.script for action in crosswalk.actions.get_all()] == [GOOD]


NESTED = "CALCULATE > 'x' < [+ 'a', + [CALCULATE < [+ 'b', + 'c']]]"


def numbers() -> qd.CrosswalkDefinition:
    source = qd.SchemaDefinition(source={"name": "source", "fields": [{"name": n, "type": "number"} for n in "abc"]})
    destination = qd.SchemaDefinition(source={"name": "destination", "fields": [{"name": "x", "type": "number"}]})
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(crosswalk={"name": "nested"}, schema_source=source, schema_destination=destination)
    return crosswalk


class TestMapped:
    def test_removing_one_of_two_actions_keeps_the_field_mapped(self):
        crosswalk = numbers()
        crosswalk.actions.add_multi(terms=["RENAME > 'x' < ['a']", "RENAME > 'x' < ['b']"])
        first, second = crosswalk.actions.get_all()
        crosswalk.actions.remove(name=first.uuid)
        assert [field.name for field in crosswalk.actions.validate()] == []
        crosswalk.actions.remove(name=second.uuid)
        assert [field.name for field in crosswalk.actions.validate()] == ["x"]

    def test_removing_every_action_leaves_no_field_mapped(self):
        crosswalk = numbers()
        crosswalk.actions.add(term="RENAME > 'x' < ['a']")
        crosswalk.actions.reset()
        assert [field.name for field in crosswalk.actions.validate()] == ["x"]


class TestReorder:
    def crosswalk(self) -> qd.CrosswalkDefinition:
        crosswalk = numbers()
        crosswalk.actions.add_multi(terms=["DEBLANK", "RENAME > 'x' < ['a']", "RENAME > 'x' < ['b']"])
        return crosswalk

    @pytest.mark.parametrize("form", [lambda uuid: uuid, lambda uuid: uuid.hex], ids=["uuid", "hex"])
    def test_actions_are_put_in_the_order_given(self, form):
        crosswalk = self.crosswalk()
        first, second, third = crosswalk.actions.get_all()
        crosswalk.actions.reorder(order=[form(action.uuid) for action in (third, first, second)])
        assert crosswalk.actions.get_all() == [third, first, second]
        assert crosswalk.get.actions == [third, first, second]
        assert crosswalk.actions.validate() == []

    def test_fields_are_put_in_the_order_given_by_name_or_uuid(self):
        schema = numbers().schema_source
        a, b, c = schema.fields.get_all()
        schema.fields.reorder(order=["c", a.uuid, "b"])
        assert schema.get.fields == [c, a, b]

    @pytest.mark.parametrize(
        "order, says",
        [
            (["a", "b"], "leaves out 1"),
            (["a", "b", "c", "c"], "order has 1 repeated or unknown"),
            (["a", "b", "z"], "leaves out 1, and has 1 repeated or unknown"),
        ],
        ids=["short", "repeated", "unknown"],
    )
    def test_an_order_that_does_not_name_each_once_changes_nothing(self, order, says):
        schema = numbers().schema_source
        with pytest.raises(ValueError, match=rf"{says}.*\[whyqd:order-mismatch\]"):
            schema.fields.reorder(order=order)
        assert [field.name for field in schema.get.fields] == ["a", "b", "c"]


class TestSetAgain:
    """Setting one part of a definition leaves the rest as it is, whatever was changed since it was last read."""

    SCRIPTS = ("RENAME > 'p' < ['x']", "RENAME > 'q' < ['y']")

    def schema(self, *names: str) -> qd.SchemaDefinition:
        return qd.SchemaDefinition(source={"name": "s", "fields": [{"name": n, "type": "string"} for n in names]})

    def crosswalk(self) -> qd.CrosswalkDefinition:
        crosswalk = qd.CrosswalkDefinition(
            schema_source=self.schema("x", "y"), schema_destination=self.schema("p", "q")
        )
        crosswalk.actions.add_multi(terms=list(self.SCRIPTS))
        return crosswalk

    def scripts(self, crosswalk: qd.CrosswalkDefinition) -> tuple[str, ...]:
        return tuple(action.script for action in crosswalk.get.actions)

    @pytest.mark.parametrize("seen", [False, True], ids=["unread", "read"])
    def test_a_crosswalk_named_keeps_each_action_once(self, seen):
        crosswalk = self.crosswalk()
        if seen:
            assert crosswalk.get
        crosswalk.set(crosswalk={"name": "named"})
        assert (crosswalk.get.name, self.scripts(crosswalk), crosswalk.actions.validate()) == (
            "named",
            self.SCRIPTS,
            [],
        )

    def test_a_crosswalk_given_another_schema_keeps_its_actions(self):
        crosswalk = self.crosswalk()
        crosswalk.set(schema_destination=self.schema("p", "q", "r"))
        assert self.scripts(crosswalk) == self.SCRIPTS
        assert [field.name for field in crosswalk.actions.validate()] == ["r"]

    def test_a_crosswalk_imported_twice_has_each_action_once(self, tmp_path):
        crosswalk = self.crosswalk()
        crosswalk.save(path=tmp_path / "c.crosswalk")
        crosswalk.set(crosswalk=tmp_path / "c.crosswalk")
        assert self.scripts(crosswalk) == self.SCRIPTS

    def test_a_crosswalk_keeps_a_field_added_to_its_schema(self):
        crosswalk = self.crosswalk()
        crosswalk.schema_destination.fields.add(term={"name": "r", "type": "string"})
        crosswalk.set(crosswalk={"name": "named"})
        assert [field.name for field in crosswalk.get.schemaDestination.fields] == ["p", "q", "r"]

    def test_a_schema_named_keeps_what_was_done_to_its_fields(self):
        schema = self.schema("x", "y")
        schema.fields.add(term={"name": "z", "type": "string"})
        schema.fields.remove(name="y")
        schema.fields.update(term={"name": "x", "type": "string", "title": "X"})
        schema.set(schema={"name": "named"})
        assert [(field.name, field.title) for field in schema.get.fields] == [("x", "X"), ("z", None)]

    def test_a_transform_named_keeps_its_crosswalks_actions(self):
        crosswalk = self.crosswalk()
        transform = qd.TransformDefinition(crosswalk=crosswalk)
        crosswalk.actions.remove(name=crosswalk.actions.get_all()[1].uuid)
        transform.set(transform={"name": "named"})
        assert self.scripts(transform.crosswalk) == self.SCRIPTS[:1]


class TestUnusedTerms:
    """A script that contains something its action does not use, or lacks something it needs, is an error as it is
    written, as the wrangler means something by everything they write."""

    def crosswalk(self) -> qd.CrosswalkDefinition:
        def schema(names: str) -> dict:
            return {"name": names, "fields": [{"name": n, "type": "string"} for n in names]}

        return qd.CrosswalkDefinition(schema_source=schema("abc"), schema_destination=schema("xy"))

    @pytest.mark.parametrize(
        "script, says",
        [
            ("RENAME > 'x' < ['a', 'b']", "`a` and `b`, but renames only one"),
            ("RENAME > 'x' < []", "no source field"),
            ("RENAME > ['x', 'y'] < ['a']", "2 destination fields, but needs 1"),
            ("RENAME < ['a']", "0 destination fields, but needs 1"),
            ("RENAME > 'x' < ['a'] then more", "outside its brackets"),
            ("CALCULATE > ['x', 'y'] < [+ 'a']", "2 destination fields, but needs 1"),
            ("COLLATE > ['x', 'y'] < ['a', 'b']", "2 destination fields, but needs 1"),
            ("COLLATE > 'x' < []", "no source field"),
            ("COLLATE > 'x' < ['a', [RENAME < []]]", "no source field"),
            ("SELECT > ['x', 'y'] < ['a', 'b']", "2 destination fields, but needs 1"),
            ("NEW > 'x' < ['p', 'q']", "2 values, but writes only one"),
            ("NEW > 'x' < []", "0 values, but writes only one"),
            ("NEW > 'x'", "0 values, but writes only one"),
            ("UNITE > ['x', 'y'] < ['a', 'b']", "2 destination fields, but needs 1"),
            ("UNITE > 'x'", "no source field"),
            ("DEBLANK < [0]", "accepts nothing after `<`"),
            ("DEDUPE < ['a']", "accepts nothing after `<`"),
            ("DELETE_ROWS < ['a']", "not whole numbers"),
        ],
    )
    def test_it_is_an_error_with_a_code(self, script, says):
        with pytest.raises(ValueError, match=rf"{re.escape(says)}.*\[whyqd:(action-structure|script-form)\]"):
            self.crosswalk().actions.add(term=script)

    def test_one_destination_in_brackets_is_one(self):
        crosswalk = self.crosswalk()
        crosswalk.actions.add(term="RENAME > ['x'] < ['a']")
        assert [field.name for field in crosswalk.actions.validate()] == ["y"]


class TestNewValue:
    """The value of `NEW` is the text as written, which its field's type coerces."""

    def written(self, tmp_path, *, value: str, kind: str = "string") -> list:
        """The column a value produces, in a crosswalk whose source has a field named `Council`."""
        (tmp_path / "s.csv").write_text("Name,Council\na,x\nb,y\n", encoding="utf-8")
        source = qd.DataSourceDefinition()
        source.derive_model(source=tmp_path / "s.csv", mimetype="csv")
        schema = qd.SchemaDefinition()
        schema.derive_model(data=source.get)
        fields = [{"name": "n", "type": kind}, {"name": "who", "type": "string"}]
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(
            crosswalk={"name": "new"}, schema_source=schema, schema_destination={"name": "d", "fields": fields}
        )
        crosswalk.actions.add_multi(terms=[f"NEW > 'n' < {value}", "RENAME > 'who' < ['Name']"])
        transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=source.get)
        transform.process()
        return transform.data["n"].to_list()

    @pytest.mark.parametrize(
        "value, expected",
        [
            ("['Smith, John']", "Smith, John"),
            ("['Council']", "Council"),
            ("['a < b']", "a < b"),
            ("['O'Brien']", "O'Brien"),
            ("['']", ""),
            ("[Leeds]", "Leeds"),
            ("'Leeds'", "Leeds"),
            ("Leeds", "Leeds"),
            ("[0044]", "0044"),
            ("[2007.50]", "2007.50"),
            ("[None]", None),
        ],
    )
    def test_text_is_unchanged(self, tmp_path, value, expected):
        assert self.written(tmp_path, value=value) == [expected, expected]

    @pytest.mark.parametrize(
        "kind, value, expected",
        [
            ("year", "[2007]", datetime.date(2007, 12, 31)),
            ("year", "2007", datetime.date(2007, 12, 31)),
            ("integer", "[5]", 5),
            ("number", "[-2.50]", -2.5),
            ("date", "[2024-01-04]", datetime.date(2024, 1, 4)),
            ("boolean", "[True]", True),
        ],
    )
    def test_it_is_coerced_to_its_fields_type(self, tmp_path, kind, value, expected):
        assert self.written(tmp_path, value=value, kind=kind) == [expected, expected]

    @pytest.mark.parametrize("value", ["[p, q]", "[1,234]", "['a'] junk", "junk ['a']", "[['a']]"])
    def test_anything_but_one_value_is_an_error(self, tmp_path, value):
        with pytest.raises(ValueError, match=r"\[whyqd:action-structure\]"):
            self.written(tmp_path, value=value)


class TestPivotLonger:
    @pytest.mark.parametrize("destinations", [["n"], ["n", "v", "w"]])
    def test_refuses_any_count_of_destinations_but_two(self, destinations):
        source = qd.SchemaDefinition(source={"name": "source", "fields": [{"name": n, "type": "string"} for n in "ab"]})
        destination = qd.SchemaDefinition(
            source={"name": "destination", "fields": [{"name": n, "type": "string"} for n in "nvw"]}
        )
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(crosswalk={"name": "pivot"}, schema_source=source, schema_destination=destination)
        with pytest.raises(ValueError, match=rf"{len(destinations)} destination.*\[whyqd:action-structure\]"):
            crosswalk.actions.add(term=f"PIVOT_LONGER > {destinations} < ['a', 'b']")


class TestUpdate:
    def dated(self) -> qd.CrosswalkDefinition:
        source = qd.SchemaDefinition(
            source={"name": "source", "fields": [{"name": n, "type": "string"} for n in ("day", "year")]}
        )
        destination = qd.SchemaDefinition(source={"name": "destination", "fields": [{"name": "d", "type": "date"}]})
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(crosswalk={"name": "dated"}, schema_source=source, schema_destination=destination)
        crosswalk.actions.add(term="UNITE > 'd' < '-'::['day', 'year']")
        return crosswalk

    def updated(self, crosswalk: qd.CrosswalkDefinition, **slots) -> ActionScriptModel:
        (action,) = crosswalk.actions.get_all()
        crosswalk.actions.update(term=action.model_copy(update=slots))
        (action,) = crosswalk.actions.get_all()
        return action

    def test_an_update_keeps_a_new_policy(self):
        action = self.updated(self.dated(), policy=PolicyModel(format="dd/MM-yyyy"))
        assert action.policy.format == "dd/MM-yyyy"

    def test_an_update_keeps_a_new_reason(self):
        action = self.updated(self.dated(), reason=ReasonModel(comment="Day and year joined"))
        assert action.reason.comment == "Day and year joined"

    def test_an_update_checks_a_new_correspondence(self):
        source, destination = categories()
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(crosswalk={"name": "c"}, schema_source=source, schema_destination=destination)
        crosswalk.actions.add(term=GOOD)
        pinned = ChecksumModel(algorithm="BLAKE2b-512", checksumValue="ab" * 64, content="definition")
        cited = ReferenceModel(source="https://example.org/kinds", version="1", checksum=pinned)
        with pytest.raises(ValueError, match=r"\[whyqd:correspondence-and-terms\]"):
            self.updated(crosswalk, correspondence=cited)
        with pytest.raises(ValueError, match=r"\[whyqd:correspondence-not-categorise\]"):
            self.updated(crosswalk, script="RENAME > 'group' < ['kind']", correspondence=cited)


class TestNestedScripts:
    FRAME = {RowKeyParser.ROW: [0], "a": ["1"], "b": ["2"], "c": ["3"]}

    def test_a_nested_script_parses(self):
        action = numbers().actions.parse(script=NESTED)
        (nested,) = [term for term in action.source if isinstance(term, SchemaScriptModel)]
        assert [term.name for term in action.source if isinstance(term, FieldModel)] == ["a"]
        assert nested.action.name == "CALCULATE"
        assert [term.name for term in nested.source if isinstance(term, FieldModel)] == ["b", "c"]

    def test_a_nested_script_runs_beside_a_field(self):
        df = numbers().actions.transform(df=pl.DataFrame(self.FRAME), script=NESTED)
        assert df[f"{CRUDAction.DESTINATION}x"].to_list() == [6.0]
        assert df[f"{CRUDAction.NESTED}3"].to_list() == [5.0]

    def test_a_nested_script_is_collated_beside_a_field(self):
        script = "COLLATE > 'x' < ['a', [CALCULATE < [+ 'b', + 'c']]]"
        df = numbers().actions.transform(df=pl.DataFrame(self.FRAME), script=script)
        assert df[f"{CRUDAction.NESTED}1"].to_list() == [5.0]
        (collated,) = df[f"{CRUDAction.DESTINATION}x"].to_list()
        assert len(collated) == 2 and collated[0] == "1"

    def test_a_list_inside_a_collation_is_refused(self):
        with pytest.raises(ValueError, match=r"`COLLATE` contains a list.*\[whyqd:action-structure\]"):
            numbers().actions.parse(script="COLLATE > 'x' < ['a', ['b', 'c']]")

    def test_a_script_nested_two_deep_runs(self):
        script = "CALCULATE > 'x' < [+ 'a', - [CALCULATE < [+ 'b', + [CALCULATE < [+ 'c', + 'c']]]]]"
        df = numbers().actions.transform(df=pl.DataFrame(self.FRAME), script=script)
        assert df[f"{CRUDAction.NESTED}3.3"].to_list() == [6.0]
        assert df[f"{CRUDAction.DESTINATION}x"].to_list() == [1.0 - (2.0 + 6.0)]

    def test_the_nested_column_never_reaches_the_output(self, tmp_path):
        path = tmp_path / "source.csv"
        path.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=path, mimetype="CSV")
        crosswalk = numbers()
        crosswalk.actions.add(term=NESTED)
        transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
        transform.process()
        assert transform.data.columns == ["x"] and transform.data["x"].to_list() == [6.0]

    @pytest.mark.parametrize(
        "script, says",
        [
            ("CALCULATE > 'x' < [+ 'a', + [DEDUPE < [+ 'b']]]", "only an action that produces a column"),
            ("CALCULATE > 'x' < [+ 'a', + [CALCULATE > 'x' < [+ 'b']]]", "with a destination"),
        ],
    )
    def test_a_nesting_it_cannot_run_is_refused(self, script, says):
        with pytest.raises(ValueError, match=rf"{says}.*\[whyqd:nesting-invalid\]"):
            numbers().actions.parse(script=script)

    @pytest.mark.parametrize("prefix", [CRUDAction.NESTED, CRUDAction.DESTINATION])
    def test_a_field_named_with_a_reserved_prefix_is_refused(self, prefix):
        source = qd.SchemaDefinition(source={"name": "source", "fields": [{"name": f"{prefix}0", "type": "number"}]})
        destination = qd.SchemaDefinition(source={"name": "destination", "fields": [{"name": "x", "type": "number"}]})
        with pytest.raises(ValueError, match=rf"`{prefix}0`.*\[whyqd:name-reserved\]"):
            qd.CrosswalkDefinition().set(crosswalk={"name": "c"}, schema_source=source, schema_destination=destination)
