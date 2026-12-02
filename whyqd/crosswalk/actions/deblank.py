# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphStepModel


class Action(BaseMorphAction):
    """Remove every blank row from a table. A row is judged on its values alone, never the row key, which is never blank.

    Every column stays, a blank one included, so a later step can still read it; only the destination schema's fields
    reach the output, so a blank spacer column never does.

    !!! tip "Script template"
        ```python
        "DEBLANK"
        ```
    """

    native = True

    def __init__(self) -> None:
        self.name = "DEBLANK"
        self.title = "De-blank"
        self.description = "Remove every blank row from a table."
        self.structure = []

    def transform(self, *, df: pl.DataFrame, step: MorphStepModel) -> pl.DataFrame:
        import polars as pl

        from whyqd.sources.row_key import RowKeyParser

        row_key = RowKeyParser()
        values = [c for c in df.columns if not row_key.is_part(c)]
        return df.filter(~pl.all_horizontal(pl.col(values).is_null())) if values else df
