# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.models import FieldModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaScriptModel


class Action(BaseSchemaAction):
    """Each source field becomes a row, with its name in `name_field` and its value in `value_field`.

    Every other field is repeated in each of those rows. A later action cannot use the source fields, as they are no
    longer columns, so write any action that needs one of them first.

    Examples:
      From these source data:

      | Country | 1960 | 1961 |
      |---|---|---|
      | Aruba | 27526 | 28141 |
      | Angola | 569222 | 597288 |

      These actions:

      ```text
      RENAME > 'country' < ['Country']
      PIVOT_LONGER > ['year', 'population'] < ['1960', '1961']
      ```

      Produce these destination data:

      | country | year | population |
      |---|---|---|
      | Aruba | 1960 | 27526 |
      | Aruba | 1961 | 28141 |
      | Angola | 1960 | 569222 |
      | Angola | 1961 | 597288 |
    """

    templates = ("PIVOT_LONGER > ['name_field', 'value_field'] < ['source_field', 'source_field', etc.]",)
    examples = ("PIVOT_LONGER > ['year', 'values'] < ['1990', '1991', '1992', '1993']",)
    melts = True
    destinations = 2

    def __init__(self):
        super().__init__()
        self.name = "PIVOT_LONGER"
        self.title = "Pivot longer"
        self.description = (
            "Pivot source fields into rows, from wide to long: their names into one destination field, their "
            "values into another."
        )
        self.structure = [FieldModel]

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        """Pivot the source fields into rows, with the rows from each source row together.

        They are in the order of the columns in the source data, not in the script, and each has a second part to its
        row index for its position there. If the source fields have different types, every value becomes text.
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
