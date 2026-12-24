# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction
from whyqd.dtypes import MorphTerm

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphScriptModel


class Action(BaseMorphAction):
    """Each `int` is a row index, counted from 0 after the header.

    If you have the row numbers that a spreadsheet shows, convert them with
    [`DataSourceDefinition.row_index`](../api/datasource.md).

    A row's index does not change when other rows are deleted, so a later action uses the same one. After a
    [`PIVOT_LONGER`](pivot_longer.md), an index is for every row that its source row became.

    Examples:
      From these source data:

      | Country |
      |---|
      | Aruba |
      | Total |
      | Angola |

      These actions:

      ```text
      DELETE_ROWS < [1]
      RENAME > 'country' < ['Country']
      ```

      Produce these destination data:

      | country |
      |---|
      | Aruba |
      | Angola |
    """

    templates = ("DELETE_ROWS < [int, int, int, etc.]",)
    examples = ("DELETE_ROWS < [0, 1, 2, 3]", "DELETE_ROWS < [7, 2]")

    def __init__(self) -> None:
        self.name = "DELETE_ROWS"
        self.title = "Delete rows"
        self.description = "Delete rows by their row indexes, in any order."
        self.structure = [MorphTerm.ROWS]

    def transform(self, *, df: pl.DataFrame, script: MorphScriptModel) -> pl.DataFrame:
        """Remove each row whose index is in the script."""
        import polars as pl

        from whyqd.sources.row_key import RowKeyParser

        return df.filter(~pl.col(RowKeyParser.ROW).is_in(script.rows))
