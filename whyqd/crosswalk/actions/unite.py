# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar, TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction
from whyqd.dtypes import TextOutput

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphStepModel


class Action(BaseMorphAction):
    """
    Unite a list of columns with a selected `string` (i.e. concatenating text in multiple fields).

    !!! tip "Script template"
        ```python
        "UNITE > 'destination_field' < 'by'::['source_field', 'source_field', etc.]"
        ```

        Or:
        ```python
        "UNITE > 'destination_field' < ['source_field', 'source_field', etc.]"
        ```

        Where `'by'` can be any `string` with one **MAJOR** caveat. Since `::` is used in the query, you **cannot** use it
        for joining. By default this will be `', '` and so, alternatively, you can leave the `'by'` term out.

    !!! example
        ```python
        "UNITE > 'reference' < ', '::['Reference 1', 'Reference 2', 'Reference 3']"
        ```
    """

    outputs = TextOutput.ONE
    native = True
    BY: ClassVar[str] = ", "

    def __init__(self) -> None:
        super().__init__()
        self.name = "UNITE"
        self.title = "Unite"
        self.description = "Unite values in different fields to create a new concatenated value. Each value will be converted to a string (e.g. A: 'Word 1' B: 'Word 2' => 'Word 1 Word 2')."
        self.structure = ["fields"]

    def transform(self, *, df: pl.DataFrame, step: MorphStepModel) -> pl.DataFrame:
        """Each row's values that are not empty, joined by `by` and their ends trimmed; empty text where every source
        is empty."""
        import polars as pl

        by = self.BY if step.source_param is None else step.source_param
        texts = [self.text(df[field.name]) for field in step.source]
        united = pl.select(pl.concat_str(texts, separator=by, ignore_nulls=True).str.strip_chars()).to_series()
        return df.with_columns(united.alias(step.destination[0].name))

    def text(self, values: pl.Series) -> pl.Series:
        """A source as text: as it is where it holds text, else each value as a destination array holds it."""
        import polars as pl

        from whyqd.reading.conformance import ConformanceParser

        if values.dtype == pl.String:
            return values
        return values.map_elements(ConformanceParser().as_item, return_dtype=pl.String)
