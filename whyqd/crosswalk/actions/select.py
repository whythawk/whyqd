# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.models import FieldModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaScriptModel


class Action(BaseSchemaAction):
    """Each source has priority over those before it: for sources A, B, and C, a row takes C's value, else B's where C
    is empty, else A's. So in the example, a relief's start date wins, and the account's start date fills each row
    that has none."""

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
        import polars as pl

        destination = script.destination.name
        # The last source holding a value wins, then the earlier ones, then what the destination already held
        ranked = [pl.col(field.name) for field in reversed(script.source)]
        if destination in df.columns:
            ranked.append(pl.col(destination))
        return df.with_columns(pl.coalesce(ranked).alias(destination))
