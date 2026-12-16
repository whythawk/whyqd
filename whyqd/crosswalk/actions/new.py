# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.dtypes import TextOutput

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaScriptModel


class Action(BaseSchemaAction):
    """Useful where files form a series, each transformed and then joined into one larger table: the value marks which
    file a row came from. The value is the action's alone: the destination field keeps what its schema declares."""

    templates = ("NEW > 'destination_field' < ['value']",)
    examples = ("NEW > 'la_code' < ['E06000044']",)
    outputs = TextOutput.ONE
    takes_value = True

    def __init__(self) -> None:
        super().__init__()
        self.name = "NEW"
        self.title = "New"
        self.description = "Create a destination field with the same value in every row."
        self.structure = ["value"]

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        import polars as pl

        return df.with_columns(pl.lit(script.value).alias(script.destination.name))
