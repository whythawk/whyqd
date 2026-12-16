# SPDX-License-Identifier: BSD-3-Clause
import operator

from whyqd.crosswalk.base import BaseDatedAction


class Action(BaseDatedAction):
    """`+` pairs a value with the field holding its date, so the dates order the values; unlike `SELECT`, the order of
    the pairs does not."""

    templates = (
        "SELECT_NEWEST > 'destination_field' < ['source_field' + 'source_field_date', 'source_field' + "
        "'source_field_date', etc.]",
    )
    examples = (
        "SELECT_NEWEST > 'occupation_state_date' < ['Current Relief Award Start Date' + 'Current Relief Award Start "
        "Date', 'Account Start date' + 'Account Start date']",
    )
    beats = operator.gt

    def __init__(self) -> None:
        super().__init__()
        self.name = "SELECT_NEWEST"
        self.title = "Select by newest"
        self.description = (
            "Select the value with the newest date for a destination field, from pairs of source fields, each a "
            "value and its date."
        )
