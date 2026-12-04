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


def steps(when: str | None) -> list:
    return [pytest.param(step, id=step["script"]) for step in FIXTURE["steps"] if step["when"] == when]


def crosswalk() -> qd.CrosswalkDefinition:
    built = qd.CrosswalkDefinition()
    built.set(crosswalk={"name": "faults"}, schema_source=FIXTURE["source"], schema_destination=FIXTURE["destination"])
    return built


class TestWritten:
    @pytest.mark.parametrize("step", steps("written"))
    def test_a_fault_is_refused_with_its_code(self, step):
        with pytest.raises(ValueError, match=re.escape(f"[whyqd:{step['code']}]")) as refused:
            crosswalk().actions.parse(script=step["script"])
        assert not PLACEHOLDER.search(str(refused.value))

    @pytest.mark.parametrize("step", steps(None))
    def test_a_good_step_parses(self, step):
        crosswalk().actions.parse(script=step["script"])


class TestDiagnosed:
    def test_each_fault_written_is_found_by_its_code_at_its_step(self):
        stored = {"name": "faults", "actions": [{"script": step["script"]} for step in FIXTURE["steps"]]}
        report = qd.CrosswalkDefinition().diagnose(
            crosswalk=stored, schema_source=FIXTURE["source"], schema_destination=FIXTURE["destination"]
        )
        expected = [(place, step["code"]) for place, step in enumerate(FIXTURE["steps"]) if step["when"] == "written"]
        assert [(finding.step, finding.code) for finding in report.findings] == expected

    def test_a_refusal_with_no_code_is_raised_not_reported(self, monkeypatch):
        def bare(self, *, script):
            raise ValueError("A refusal with no code.")

        monkeypatch.setattr(CRUDAction, "parse", bare)
        stored = {"name": "faults", "actions": [{"script": FIXTURE["steps"][0]["script"]}]}
        with pytest.raises(ValueError, match=r"^A refusal with no code\.$"):
            qd.CrosswalkDefinition().diagnose(
                crosswalk=stored, schema_source=FIXTURE["source"], schema_destination=FIXTURE["destination"]
            )


class TestScript:
    def test_an_unknown_action_points_at_the_catalogue(self):
        with pytest.raises(ValueError, match=r"`RENAMED` is not an action\..*catalogue\(\)"):
            crosswalk().actions.parse(script="RENAMED > 'label' < ['name']")

    def test_a_script_with_no_marks_says_so(self):
        with pytest.raises(ValueError, match=r"has no `>` or `<`"):
            crosswalk().actions.parse(script="RENAME 'label' ['name']")

    def test_an_action_alone_is_unknown_not_unmarked(self):
        with pytest.raises(ValueError, match=r"`DEDUPED` is not an action"):
            crosswalk().actions.parse(script="DEDUPED")

    def test_an_unknown_field_is_named_as_written(self):
        with pytest.raises(ValueError, match=r"`nowhere` is a field of neither schema"):
            crosswalk().actions.parse(script="RENAME > 'label' < ['nowhere']")

    def test_a_nested_step_without_brackets_is_named(self):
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
            ("DEDUPE > ['label']", r"`DEDUPE` takes no fields, but names some\. Remove them\."),
            ("UNITE", r"`UNITE` names no fields\. Write them after `>` or `<`"),
            ("DELETE_ROWS", r"`DELETE_ROWS` names no rows\. Write them after `<`, as `\[0, 1\]`\."),
            ("DELETE_ROWS < [[1, 2]]", r"`DELETE_ROWS` reads one flat list, but finds one inside another"),
            ("UNITE > 'label' < '-'::['name', ['joined']]", r"`UNITE` reads one flat list"),
        ],
    )
    def test_each_refusal_says_what_to_do(self, script, says):
        with pytest.raises(ValueError, match=says) as refused:
            crosswalk().actions.parse(script=script)
        assert not PLACEHOLDER.search(str(refused.value))


class TestCategory:
    def test_terms_nested_are_refused(self):
        with pytest.raises(ValueError, match=r"`CATEGORISE` reads one flat list.*\[whyqd:nesting-refused\]"):
            crosswalk().actions.parse(script="CATEGORISE > 'band'::'low' < 'group'::[['x'], 'y']")

    def test_terms_unbracketed_are_refused_as_their_form(self):
        with pytest.raises(ValueError, match=r"`CATEGORISE` lists no source terms.*\[whyqd:script-form\]"):
            crosswalk().actions.parse(script="CATEGORISE > 'band'::'low' < 'group'::'x'")
