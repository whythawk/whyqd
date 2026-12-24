# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphScriptModel


class Action(BaseMorphAction):
    """A row is blank if it has no value in any column.

    It does not remove blank columns. There is no need to, as your output has only the destination schema's fields.

    Examples:
      From these source data:

      | Country | Population |
      |---|---|
      | Aruba | 27526 |
      | | |
      | Angola | |

      These actions:

      ```text
      DEBLANK
      RENAME > 'country' < ['Country']
      RENAME > 'population' < ['Population']
      ```

      Produce these destination data:

      | country | population |
      |---|---|
      | Aruba | 27526 |
      | Angola | |
    """

    templates = ("DEBLANK",)
    examples = templates

    def __init__(self) -> None:
        self.name = "DEBLANK"
        self.title = "De-blank"
        self.description = "Remove every blank row from a table."
        self.structure = []

    def transform(self, *, df: pl.DataFrame, script: MorphScriptModel) -> pl.DataFrame:
        """Remove each row without a value, other than its row index."""
        import polars as pl

        from whyqd.sources.row_key import RowKeyParser

        row_key = RowKeyParser()
        values = [c for c in df.columns if not row_key.is_part(c)]
        return df.filter(~pl.all_horizontal(pl.col(values).is_null())) if values else df
