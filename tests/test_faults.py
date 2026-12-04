# SPDX-License-Identifier: BSD-3-Clause
import json
import re
from pathlib import Path

import pytest

import whyqd as qd
from whyqd.parsers.script import ScriptParser

FIXTURE = json.loads(
    (Path(__file__).resolve().parent / "data" / "crosswalk-faults" / "crosswalk-faults.json").read_text(
        encoding="utf-8"
    )
)
# A placeholder a parser gives a name while it splits a script, which no message may show
PLACEHOLDER = re.compile(r"[0-9a-f]{32}")
# Steps whose refusal is not yet coded, or a good step still refused: each leaves once that is fixed
PENDING = {
    "DEDUPE > ['label']",
    "DELETE_ROWS",
    "DELETE_ROWS < [[1, 2]]",
    "UNITE > 'label' < '-'::['name', [CALCULATE < [+ 'amount']]]",
    "COLLATE > 'items' < ['name', [CALCULATE < [+ 'amount']]]",
    "SEPARATE > ['part_a', 'part_b'] < ';'::['name', 'joined']",
}


def steps(when: str | None) -> list:
    return [
        pytest.param(
            step,
            id=step["script"],
            marks=pytest.mark.xfail(strict=True) if step["script"] in PENDING else (),
        )
        for step in FIXTURE["steps"]
        if step["when"] == when
    ]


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
