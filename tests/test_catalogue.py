# SPDX-License-Identifier: BSD-3-Clause
import pytest

import whyqd as qd
from whyqd.crosswalk.actions import actions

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
            "Additional Relief Amount",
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
        }
    ],
}
DESTINATION = {
    "name": "examples-destination",
    "fields": [
        {"name": "total", "type": "number"},
        {"name": "laReliefExemptionAmount", "type": "array"},
        {"name": "la_code", "type": "string"},
        {"name": "NewField", "type": "string"},
        {"name": "year", "type": "string"},
        {"name": "values", "type": "string"},
        {"name": "occupant_name", "type": "string"},
        {"name": "occupation_state_date", "type": "date"},
        {"name": "new_1", "type": "string"},
        {"name": "new_2", "type": "string"},
        {"name": "new_3", "type": "string"},
        {"name": "new_4", "type": "string"},
        {"name": "reference", "type": "string"},
        {
            "name": "occupation_state_reliefs",
            "type": "string",
            "constraints": {"category": [{"name": "other"}]},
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
