# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar, TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction
from whyqd.dtypes import MorphTerm, TextOutput

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphScriptModel


class Action(BaseMorphAction):
    """`'by'` can be any text but `::`, which the script itself uses; left out, it is `', '`. Each value is joined as
    its text, one that is empty or only spaces left out, and the result is empty where every one is."""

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
        """Each row's values that are not blank, joined by `by` and their ends trimmed; a null where every source is
        blank."""
        import polars as pl

        by = self.BY if script.source_param is None else script.source_param
        texts = [self.text(df[field.name]) for field in script.source]
        united = pl.concat_str(texts, separator=by, ignore_nulls=True).str.strip_chars()
        return df.with_columns(pl.when(united != "").then(united).alias(script.destination[0].name))

    def text(self, values: pl.Series) -> pl.Series:
        """A source as text: as it is where it contains text, else each value as a destination list stores it; a null
        where it is blank."""
        import polars as pl

        from whyqd.reading.conformance import ConformanceParser
        from whyqd.reading.reading import ReadingParser

        if values.dtype != pl.String:
            values = values.map_elements(ConformanceParser().as_item, return_dtype=pl.String)
        return values.set(ReadingParser().is_blank(values), None)
