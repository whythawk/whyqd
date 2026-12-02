# SPDX-License-Identifier: BSD-3-Clause
import operator

from whyqd.crosswalk.base import BaseDatedAction


class Action(BaseDatedAction):
    """
    Create a new field by iterating over a list of fields and selecting the newest value in the list.

    !!! tip "Script template"
        ```python
        "SELECT_NEWEST > 'destination_field' < ['source_field' + 'source_field_date', 'source_field' + 'source_field_date', etc.]"
        ```

        Where `+` links two columns together, explicitly declaring that the date in `source_field_date` is used to
        assign the order to the values in `source_field`. Unlike the `SELECT` action, `SELECT_NEWEST` takes its ordering from
        this date assignment.

    !!! example
        ```python
        "SELECT_NEWEST > 'occupation_state_date' < ['Current Relief Award Start Date' + 'Current Relief Award Start Date', 'Account Start date' + 'Account Start date']"
        ```
    """

    beats = operator.gt

    def __init__(self) -> None:
        super().__init__()
        self.name = "SELECT_NEWEST"
        self.title = "select by newest"
        self.description = "Use sparse data from a list of fields to populate a new field selecting by most recent value. Field-pairs required, with the first containing the values, and the second the dates for comparison, linked by a '+' modifier (e.g. A+dA, B+dB, C+dC, values with the most recent associated date will have precedence over other values)."
