# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar, TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction
from whyqd.dtypes import MorphTerm, TextOutput

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphScriptModel


class Action(BaseMorphAction):
    """Write the separator as `'by'`, or leave it out to use a comma and a space.

    It can be any text except `::`, which is part of the script. A value that is empty, or only spaces, is left out,
    along with its separator.

    Examples:
      From these source data:

      | Street | Town |
      |---|---|
      | 1 High Street | Portsmouth |
      | | Basildon |

      This action:

      ```text
      UNITE > 'address' < ['Street', 'Town']
      ```

      Produces these destination data:

      | address |
      |---|
      | 1 High Street, Portsmouth |
      | Basildon |
    """

    templates = (
        "UNITE > 'destination_field' < 'by'::['source_field', 'source_field', etc.]",
        "UNITE > 'destination_field' < ['source_field', 'source_field', etc.]",
    )
    examples = (
        "UNITE > 'reference' < ' - '::['Reference 1', 'Reference 2', 'Reference 3']",
        "UNITE > 'reference' < ['Reference 1', 'Reference 2']",
    )
    outputs = TextOutput.ONE
    destinations = 1
    BY: ClassVar[str] = ", "

    def __init__(self) -> None:
        super().__init__()
        self.name = "UNITE"
        self.title = "Unite"
        self.description = "Join the text of source fields into one destination field, with a separator."
        self.structure = [MorphTerm.FIELDS]

    def transform(self, *, df: pl.DataFrame, script: MorphScriptModel) -> pl.DataFrame:
        """Add a column with each row's values joined, without spaces at either end, or empty if every value is."""
        import polars as pl

        by = self.BY if script.source_param is None else script.source_param
        texts = [self.text(df[field.name]) for field in script.source]
        united = pl.concat_str(texts, separator=by, ignore_nulls=True).str.strip_chars()
        return df.with_columns(pl.when(united != "").then(united).alias(script.destination[0].name))

    def text(self, values: pl.Series) -> pl.Series:
        """Return a source field's values as text, with a null for each that is blank."""
        import polars as pl

        from whyqd.reading.conformance import ConformanceParser
        from whyqd.reading.reading import ReadingParser

        if values.dtype != pl.String:
            values = values.map_elements(ConformanceParser().as_item, return_dtype=pl.String)
        return values.set(ReadingParser().is_blank(values), None)
