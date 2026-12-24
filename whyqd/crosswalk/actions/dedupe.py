# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphScriptModel


class Action(BaseMorphAction):
    """A row is a duplicate if it has the same value as another in every column.

    Every source column is compared, whether or not your destination schema needs it, so two rows that differ in any of
    them are both preserved.

    Examples:
      From these source data:

      | Country | Population |
      |---|---|
      | Aruba | 27526 |
      | Aruba | 27526 |
      | Aruba | 28141 |

      These actions:

      ```text
      DEDUPE
      RENAME > 'country' < ['Country']
      RENAME > 'population' < ['Population']
      ```

      Produce these destination data:

      | country | population |
      |---|---|
      | Aruba | 27526 |
      | Aruba | 28141 |
    """

    templates = ("DEDUPE",)
    examples = templates

    def __init__(self) -> None:
        self.name = "DEDUPE"
        self.title = "Deduplicate"
        self.description = "Remove every duplicate row from a table, preserving the first of each."
        self.structure = []

    def transform(self, *, df: pl.DataFrame, script: MorphScriptModel) -> pl.DataFrame:
        """Remove each row whose values, other than its row index, are those of an earlier row."""
        from whyqd.sources.row_key import RowKeyParser

        row_key = RowKeyParser()
        values = [c for c in df.columns if not row_key.is_part(c)]
        return df.unique(subset=values, keep="first", maintain_order=True) if values else df
