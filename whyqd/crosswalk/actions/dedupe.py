# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphScriptModel


class Action(BaseMorphAction):
    """A row is judged on its values alone, never the row key, which makes every row unique."""

    templates = ("DEDUPE",)
    examples = templates

    def __init__(self) -> None:
        self.name = "DEDUPE"
        self.title = "Deduplicate"
        self.description = "Remove every duplicate row from a table, preserving the first of each."
        self.structure = []

    def transform(self, *, df: pl.DataFrame, script: MorphScriptModel) -> pl.DataFrame:
        from whyqd.sources.row_key import RowKeyParser

        row_key = RowKeyParser()
        values = [c for c in df.columns if not row_key.is_part(c)]
        return df.unique(subset=values, keep="first", maintain_order=True) if values else df
