# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphStepModel


class Action(BaseMorphAction):
    """Delete rows provided in a list. They don't have to be contiguous.

    !!! tip "Script template"
        ```python
        "DELETE_ROWS < [int, int, int, etc.]"
        ```

        Where each `int` is a row key, which never changes, so a later step names the same rows. After `PIVOT_LONGER`,
        a key names every row its source row became.

    !!! example
        ```python
        "DELETE_ROWS < [0, 1, 2, 3]"
        ```
    """

    native = True

    def __init__(self) -> None:
        self.name = "DELETE_ROWS"
        self.title = "Delete rows"
        self.description = "Delete rows provided in a list. They don't have to be contiguous."
        self.structure = ["rows"]

    def transform(self, *, df: pl.DataFrame, step: MorphStepModel) -> pl.DataFrame:
        """The table without the rows whose row key the script names, a row past the table's end naming none."""
        import polars as pl

        from whyqd.sources.row_key import RowKeyParser

        return df.filter(~pl.col(RowKeyParser.ROW).is_in(step.rows))
