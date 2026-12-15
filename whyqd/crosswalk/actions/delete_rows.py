# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction
from whyqd.dtypes import MorphTerm

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphScriptModel


class Action(BaseMorphAction):
    """Each `int` is a row index, which never changes, so a later action names the same rows. After `PIVOT_LONGER`, an
    index names every row its source row became."""

    templates = ("DELETE_ROWS < [int, int, int, etc.]",)
    examples = ("DELETE_ROWS < [0, 1, 2, 3]", "DELETE_ROWS < [7, 2]")

    def __init__(self) -> None:
        self.name = "DELETE_ROWS"
        self.title = "Delete rows"
        self.description = "Delete the rows a list names by their row indexes, in any order."
        self.structure = [MorphTerm.ROWS]

    def transform(self, *, df: pl.DataFrame, script: MorphScriptModel) -> pl.DataFrame:
        """The table without the rows whose row index the script names, a row past the table's end naming none."""
        import polars as pl

        from whyqd.sources.row_key import RowKeyParser

        return df.filter(~pl.col(RowKeyParser.ROW).is_in(script.rows))
