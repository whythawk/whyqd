# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.models import FieldModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaScriptModel


class Action(BaseSchemaAction):
    """`name_field` holds each source field's name, and `value_field` its value in that row. Its source fields become
    rows, so a later action cannot read them; read them before the pivot."""

    templates = ("PIVOT_LONGER > ['name_field', 'value_field'] < ['source_field', 'source_field', etc.]",)
    examples = ("PIVOT_LONGER > ['year', 'values'] < ['1990', '1991', '1992', '1993']",)
    melts = True

    def __init__(self):
        super().__init__()
        self.name = "PIVOT_LONGER"
        self.title = "Pivot longer"
        self.description = (
            "Pivot source fields into rows, from wide to long: their names into one destination field, their "
            "values into another."
        )
        self.structure = [FieldModel]

    def validate(self, *, destination: list[FieldModel] | FieldModel, source: list) -> bool:
        """Whether the script fits the action: two destinations, then the structure's.

        Raises:
          ValueError: If it names any count of destinations but two, or its sources do not fit the structure.
        """
        count = len(destination) if isinstance(destination, list) else 1
        if count != 2:
            raise ValueError(
                (
                    f"`PIVOT_LONGER` has {count} destination field{'s' if count > 1 else ''}, but needs two: one for the "
                    "column names, one for their values. Write two. [whyqd:action-structure]"
                )
            )
        return super().validate(destination=destination, source=source)

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        """The named columns melted into rows, the other columns kept in the table's order. Each row takes the next
        part of the row key, its column's place among those melted in the table's column order, not the script's, and
        the rows are sorted by every part, so each source row's melted rows sit together. Where the melted columns hold
        more than one type, each value is text, as a list holds it.
        """
        import polars as pl

        from whyqd.reading.conformance import ConformanceParser
        from whyqd.sources.row_key import RowKeyParser

        row_key = RowKeyParser()
        named = {field.name for field in script.source}
        melted = [c for c in df.columns if c in named]
        kept = [c for c in df.columns if c not in named]
        name, value = script.destination[0].name, script.destination[1].name
        part = row_key.next_part(columns=df.columns)
        if len({df[c].dtype for c in melted}) > 1:
            listed = ConformanceParser()
            df = df.with_columns(
                pl.col(c).map_elements(listed.as_item, return_dtype=pl.String)
                for c in melted
                if df[c].dtype != pl.String
            )
        place = {column: i for i, column in enumerate(melted)}
        long = df.unpivot(on=melted, index=kept, variable_name=name, value_name=value)
        long = long.with_columns(pl.col(name).replace_strict(place, return_dtype=pl.UInt32).alias(part))
        return long.sort(row_key.parts(columns=long.columns))
