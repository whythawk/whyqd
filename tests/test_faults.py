# SPDX-License-Identifier: BSD-3-Clause
import json
import re
from pathlib import Path

import pytest

import whyqd as qd
from whyqd.crud.action import CRUDAction
from whyqd.parsers.script import ScriptParser

FIXTURE = json.loads(
    (Path(__file__).resolve().parent / "data" / "crosswalk-faults" / "crosswalk-faults.json").read_text(
        encoding="utf-8"
    )
)
# A placeholder a parser gives a name while it splits a script, which no message may show
PLACEHOLDER = re.compile(r"[0-9a-f]{32}")


def actions(when: str | None) -> list:
    return [pytest.param(action, id=action["script"]) for action in FIXTURE["actions"] if action["when"] == when]


def crosswalk() -> qd.CrosswalkDefinition:
    built = qd.CrosswalkDefinition()
    built.set(crosswalk={"name": "faults"}, schema_source=FIXTURE["source"], schema_destination=FIXTURE["destination"])
    return built


class TestWritten:
    @pytest.mark.parametrize("action", actions("written"))
    def test_a_fault_is_refused_with_its_code(self, action):
        with pytest.raises(ValueError, match=re.escape(f"[whyqd:{action['code']}]")) as refused:
            crosswalk().actions.parse(script=action["script"])
        assert not PLACEHOLDER.search(str(refused.value))

    @pytest.mark.parametrize("action", actions(None))
    def test_a_good_action_parses(self, action):
        crosswalk().actions.parse(script=action["script"])


STORED = {"name": "faults", "actions": [{"script": action["script"]} for action in FIXTURE["actions"]]}
# The destination field `code` is required and built by no action, a fault of the whole crosswalk, with no action
UNBUILT = (None, "crosswalk-required")


def expected(*whens: str) -> list[tuple[int | None, str]]:
    return [(place, action["code"]) for place, action in enumerate(FIXTURE["actions"]) if action["when"] in whens]


def faults_source() -> qd.DataSourceDefinition:
    derived = qd.DataSourceDefinition()
    derived.derive_model(
        source=Path(__file__).resolve().parent / "data" / "crosswalk-faults" / "faults.csv", mimetype="csv"
    )
    return derived


def diagnosed(**kwargs) -> list[tuple[int | None, str]]:
    report = qd.CrosswalkDefinition().diagnose(
        crosswalk=STORED, schema_source=FIXTURE["source"], schema_destination=FIXTURE["destination"], **kwargs
    )
    return [(finding.action, finding.code) for finding in report.findings if finding.kind != "fact"]


class TestDiagnosed:
    def test_every_fault_but_the_rows_is_found_without_a_file(self):
        rows = [action for action in expected("whole") if action[1] == "row-past-end"]
        assert diagnosed() == [action for action in expected("written", "whole") if action not in rows] + [UNBUILT]

    def test_with_its_file_the_rows_are_found_too(self):
        assert diagnosed(data_source=faults_source().get) == expected("written", "whole") + [UNBUILT]

    def test_a_file_with_no_row_count_is_found_once(self):
        source = faults_source().get.model_copy(update={"index": None})
        found = diagnosed(data_source=source)
        assert found.count((None, "rows-uncounted")) == 1
        assert not [action for action in found if action[1] == "row-past-end"]

    def test_a_loaded_crosswalk_checks_itself(self):
        loaded = crosswalk()
        for action in FIXTURE["actions"]:
            if action["when"] != "written":
                loaded.actions.add(term=action["script"])
        report = loaded.diagnose()
        faults = [finding.code for finding in report.findings if finding.kind != "fact"]
        assert faults == ["field-pivoted", "crosswalk-required"]

    def test_validate_refuses_naming_how_many_and_the_first(self):
        loaded = crosswalk()
        for action in FIXTURE["actions"]:
            if action["when"] != "written":
                loaded.actions.add(term=action["script"])
        with pytest.raises(ValueError, match=r"has 3 errors\. The first, at action \d+:.*\[whyqd:field-pivoted\]$"):
            loaded.validate(data_source=faults_source().get)

    def test_validate_gives_a_lone_fault_as_it_is(self):
        loaded = crosswalk()
        loaded.actions.add(term="RENAME > 'label' < ['name']")
        with pytest.raises(ValueError, match=r"^Crosswalk `faults` has no action for.*\[whyqd:crosswalk-required\]$"):
            loaded.validate()

    def test_a_refusal_with_no_code_is_raised_not_reported(self, monkeypatch):
        def bare(self, *, script):
            raise ValueError("A refusal with no code.")

        monkeypatch.setattr(CRUDAction, "parse", bare)
        stored = {"name": "faults", "actions": [{"script": FIXTURE["actions"][0]["script"]}]}
        with pytest.raises(ValueError, match=r"^A refusal with no code\.$"):
            qd.CrosswalkDefinition().diagnose(
                crosswalk=stored, schema_source=FIXTURE["source"], schema_destination=FIXTURE["destination"]
            )


class TestMissingColumn:
    """A later file in which `group` has another name, and `q2` is gone."""

    READING = [
        "RENAME > 'label' < ['group']",
        "UNITE > 'label' < '-'::['name', 'group']",
        "SEPARATE > ['part_a', 'part_b'] < ';'::['group']",
        "SELECT > 'label' < ['name', 'group']",
        "SELECT_NEWEST > 'label' < ['group' + 'amount']",
        "CALCULATE > 'total' < [+ 'amount', - 'group']",
        "COLLATE > 'items' < ['name', [CALCULATE < [+ 'group']]]",
        "CATEGORISE > 'band'::'low' < 'group'::['x']",
        "PIVOT_CATEGORIES > 'label' < 'group'::[0]",
        "PIVOT_LONGER > ['quarter', 'value'] < ['q1', 'group']",
    ]

    @pytest.fixture
    def later(self, tmp_path) -> qd.DataSourceDefinition:
        (tmp_path / "later.csv").write_text(
            "name,joined,amount,credit,kind,Group,q1\nAda,a;b,10,1,a,x,1\nBea,c;d,20,2,b,z,3\n", encoding="utf-8"
        )
        derived = qd.DataSourceDefinition()
        derived.derive_model(source=tmp_path / "later.csv", mimetype="csv")
        return derived

    def built(self, *scripts: str) -> qd.CrosswalkDefinition:
        optional = json.loads(json.dumps(FIXTURE["destination"]))
        for field in optional["fields"]:
            field.get("constraints", {}).pop("required", None)
        made = qd.CrosswalkDefinition()
        made.set(crosswalk={"name": "faults"}, schema_source=FIXTURE["source"], schema_destination=optional)
        made.actions.add_multi(terms=list(scripts))
        return made

    @pytest.mark.parametrize("script", READING)
    def test_every_action_that_reads_it_is_an_error(self, script, later):
        made = self.built("RENAME > 'part_a' < ['kind']", script)
        says = (
            r"^Action 1 of crosswalk `faults` reads `group`, but `.*` has no such column\..*\[whyqd:column-missing\]$"
        )
        with pytest.raises(ValueError, match=says):
            made.validate(data_source=later.get)
        with pytest.raises(ValueError, match=says):
            qd.TransformDefinition(crosswalk=made, data_source=later.get).process()
        assert made.validate() and made.validate(data_source=faults_source().get)

    def test_each_action_is_reported_with_all_it_lacks(self, later):
        made = self.built(
            "RENAME > 'label' < ['name']",
            "PIVOT_LONGER > ['quarter', 'value'] < ['q1', 'q2']",
            "CATEGORISE > 'band'::'low' < 'group'::[True]",
            "CATEGORISE > 'band'::'high' < 'group'::['x']",
        )
        found = [f for f in made.diagnose(data_source=later.get).findings if f.kind == "error"]
        assert [(f.action, f.code, f.field) for f in found] == [
            (1, "column-missing", "q2"),
            (2, "column-missing", "group"),
            (3, "column-missing", "group"),
        ]

    def test_terms_are_not_sought_in_it(self, later):
        made = self.built("CATEGORISE > 'band'::'low' < 'group'::['x']")
        for sought in (made.unlisted, made.unmapped):
            with pytest.raises(ValueError, match=r"\[whyqd:column-missing\]"):
                sought(data_source=later.get)

    def test_a_column_no_action_reads_may_be_missing(self, later):
        made = self.built("RENAME > 'label' < ['name']")
        assert made.validate(data_source=later.get)
        assert not [f for f in made.diagnose(data_source=later.get).findings if f.kind == "error"]


class TestScript:
    def test_an_unknown_action_points_at_the_catalogue(self):
        with pytest.raises(ValueError, match=r"`RENAMED` is not an action\..*the action catalogue"):
            crosswalk().actions.parse(script="RENAMED > 'label' < ['name']")

    def test_a_script_with_no_marks_says_so(self):
        with pytest.raises(ValueError, match=r"has no `>` or `<`"):
            crosswalk().actions.parse(script="RENAME 'label' ['name']")

    def test_an_action_alone_is_unknown_not_unmarked(self):
        with pytest.raises(ValueError, match=r"`DEDUPED` is not an action"):
            crosswalk().actions.parse(script="DEDUPED")

    def test_an_unknown_field_is_named_as_written(self):
        with pytest.raises(ValueError, match=r"`nowhere` is not a field of either schema"):
            crosswalk().actions.parse(script="RENAME > 'label' < ['nowhere']")

    def test_a_nested_action_without_brackets_is_named(self):
        with pytest.raises(ValueError, match=r"`CALCULATE` is nested in a script without brackets"):
            crosswalk().actions.parse(script="CALCULATE > 'total' < [+ 'amount', - CALCULATE < [+ 'credit']]")

    def test_a_field_hex_is_named_in_a_refusal(self):
        source = qd.SchemaDefinition(source=FIXTURE["source"])
        hexed = f"{source.fields.get(name='name').uuid.hex} extra"
        with pytest.raises(ValueError, match=r"`name extra` is not a field of `faults-source`"):
            ScriptParser().get_schema_field(term=hexed, schema=source)


class TestMorph:
    @pytest.mark.parametrize(
        "script, says",
        [
            ("DEDUPE > ['label']", r"`DEDUPE` accepts no fields, but has some\. Remove them\."),
            ("UNITE", r"`UNITE` has no fields\. Write them after `>` or `<`"),
            ("DELETE_ROWS", r"`DELETE_ROWS` has no rows\. Write them after `<`, as `\[0, 1\]`\."),
            ("DELETE_ROWS < [[1, 2]]", r"`DELETE_ROWS` accepts one flat list, but contains a list inside another"),
            ("UNITE > 'label' < '-'::['name', ['joined']]", r"`UNITE` accepts one flat list"),
            ("UNITE > 'label' < '-'::['name'], 'joined'", r"`UNITE` has text outside its brackets"),
            ("SEPARATE > ['part_a'], 'part_b' < ';'::['joined']", r"`SEPARATE` has text outside its brackets"),
            ("DELETE_ROWS < [0], 1", r"`DELETE_ROWS` has text outside its brackets"),
        ],
    )
    def test_each_refusal_says_what_to_do(self, script, says):
        with pytest.raises(ValueError, match=says) as refused:
            crosswalk().actions.parse(script=script)
        assert not PLACEHOLDER.search(str(refused.value))


class TestCategory:
    def test_terms_nested_are_refused(self):
        with pytest.raises(ValueError, match=r"`CATEGORISE` accepts one flat list.*\[whyqd:nesting-invalid\]"):
            crosswalk().actions.parse(script="CATEGORISE > 'band'::'low' < 'group'::[['x'], 'y']")

    def test_terms_unbracketed_are_refused_as_their_form(self):
        with pytest.raises(ValueError, match=r"`CATEGORISE` has no source terms.*\[whyqd:script-form\]"):
            crosswalk().actions.parse(script="CATEGORISE > 'band'::'low' < 'group'::'x'")
