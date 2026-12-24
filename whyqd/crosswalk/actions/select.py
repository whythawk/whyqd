# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.models import FieldModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaScriptModel


class Action(BaseSchemaAction):
    """Write the source fields in order, with the one you prefer last.

    For the fields A, B, and C, each row has the value of C. If C is empty it has the value of B, and if that is empty
    too, the value of A.

    Examples:
      Prefer the date a relief starts, and use the date the account starts if there is none. From these source data:

      | Account start | Relief start |
      |---|---|
      | 2019-04-01 | 2021-06-15 |
      | 2020-04-01 | |

      This action:

      ```text
      SELECT > 'start' < ['Account start', 'Relief start']
      ```

      Produces these destination data:

      | start |
      |---|
      | 2021-06-15 |
      | 2020-04-01 |
    """

    templates = ("SELECT > 'destination_field' < ['source_field', 'source_field', etc.]",)
    examples = ("SELECT > 'occupation_state_date' < ['Account Start date', 'Current Relief Award Start Date']",)
    maps_directly = True

    def __init__(self) -> None:
        super().__init__()
        self.name = "SELECT"
        self.title = "Select"
        self.description = (
            "Select the value for a destination field from the last of a list of source fields that has one."
        )
        self.structure = [FieldModel]

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        """Add a column with the last value in each row, or any the destination already has from an earlier action."""
        import polars as pl

        destination = script.destination.name
        ranked = [pl.col(field.name) for field in reversed(script.source)]
        if destination in df.columns:
            ranked.append(pl.col(destination))
        return df.with_columns(pl.coalesce(ranked).alias(destination))
