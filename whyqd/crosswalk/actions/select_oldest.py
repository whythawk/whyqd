# SPDX-License-Identifier: BSD-3-Clause
import operator

from whyqd.crosswalk.base import BaseDatedAction


class Action(BaseDatedAction):
    """Write each source field with the field that contains its date, joined by `+`.

    A value without a date is selected only if there is no other value in the row. If two values have the same date, the
    later one in the script is selected. To select the oldest date itself, write its field as both the value and the
    date.

    Examples:
      From these source data:

      | Tenant | Moved in | Owner | Bought |
      |---|---|---|---|
      | Ada | 2021-03-01 | Grace | 2018-07-20 |
      | Alan | 2015-01-10 | Edith | 2022-11-05 |

      This action:

      ```text
      SELECT_OLDEST > 'occupant' < ['Tenant' + 'Moved in', 'Owner' + 'Bought']
      ```

      Produces these destination data:

      | occupant |
      |---|
      | Grace |
      | Alan |
    """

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
