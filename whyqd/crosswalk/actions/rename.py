# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.models import FieldModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaScriptModel


class Action(BaseSchemaAction):
    """The source stays as read, for any later action, and only the first source is used. The most common action, since
    many source and destination fields mean the same thing under different names."""

    templates = ("RENAME > 'destination_field' < ['source_field']",)
    examples = ("RENAME > 'occupant_name' < ['Primary Liable party name']",)
    maps_directly = True

    def __init__(self) -> None:
        super().__init__()
        self.name = "RENAME"
        self.title = "Rename"
        self.description = "Rename a source field as a destination field, with its values unchanged."
        self.structure = [FieldModel]

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        import polars as pl

        return df.with_columns(pl.col(script.source[0].name).alias(script.destination.name))
