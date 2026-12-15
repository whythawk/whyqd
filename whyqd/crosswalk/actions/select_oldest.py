# SPDX-License-Identifier: BSD-3-Clause
import operator

from whyqd.crosswalk.base import BaseDatedAction


class Action(BaseDatedAction):
    """`+` pairs a value with the field holding its date, so the dates order the values; unlike `SELECT`, the order of
    the pairs does not."""

    templates = (
        "SELECT_OLDEST > 'destination_field' < ['source_field' + 'source_field_date', 'source_field' + "
        "'source_field_date', etc.]",
    )
    examples = (
        "SELECT_OLDEST > 'occupation_state_date' < ['Current Relief Award Start Date' + 'Current Relief Award Start "
        "Date', 'Account Start date' + 'Account Start date']",
    )
    beats = operator.lt

    def __init__(self) -> None:
        super().__init__()
        self.name = "SELECT_OLDEST"
        self.title = "Select by oldest"
        self.description = (
            "Select the value with the oldest date for a destination field, from pairs of source fields, each a "
            "value and its date."
        )
