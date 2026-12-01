# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar, TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.dtypes import FieldType
from whyqd.models import ModifierModel, FieldModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaStepModel


class Action(BaseSchemaAction):
    """Calculate the value of a field derived from the values of other fields. Requires a `MODIFIER` indicating whether
    the fields should be added or subtracted from the current total.

    !!! tip "Script template"
        ```python
        "CALCULATE > 'destination_field' < [modifier 'source_field', modifier 'source_field', etc]"
        ```

        Where the `modifier` is either of `+` or `-`. If you want to change the sign of the values in a column,
        *before* further arithmatic, you'll need to do this sort of script:

        ```python
        "CALCULATE > 'destination_field' < [modifier 'source_field', modifier CALCULATE < [- 'source_field']"
        ```

    !!! example
        ```python
        "CALCULATE > 'total' < [+ 'income', - 'expenses']"
        ```

    !!! warning
        This is still very rudimentary. Enhancements should stick to basic `reverse Polish notation` arithmetic.
    """

    reads_as = FieldType.NUMBER
    native = True
    ADD: ClassVar[str] = "+"
    SUBTRACT: ClassVar[str] = "-"

    def __init__(self) -> None:
        super().__init__()
        self.name = "CALCULATE"
        self.title = "Calculate"
        self.description = "Derive a calculation from a list of fields. Each field must have a modifier, including the first (e.g. +A -B +C)."
        self.structure = [ModifierModel, FieldModel]

    @property
    def modifiers(self) -> list[ModifierModel]:
        return [
            ModifierModel(**{"name": self.ADD, "title": "Add"}),
            ModifierModel(**{"name": self.SUBTRACT, "title": "Subtract"}),
        ]

    def transform(self, *, df: pl.DataFrame, step: SchemaStepModel) -> pl.DataFrame:
        """The sum of the added sources less the sum of the subtracted, each read as a number, an empty term counting
        as nothing; empty where every term is."""
        import polars as pl

        pairs = self.chunks(lst=step.source, n=len(self.structure))
        terms = [(modifier.name, self.number(df[field.name], field)) for modifier, field in pairs]
        present = pl.any_horizontal([values.is_not_null() for _, values in terms])
        added = [values.fill_null(0.0) for sign, values in terms if sign == self.ADD]
        taken = [values.fill_null(0.0) for sign, values in terms if sign == self.SUBTRACT]
        total = pl.sum_horizontal([pl.lit(0.0), *added]) - pl.sum_horizontal([pl.lit(0.0), *taken])
        return df.with_columns(pl.when(present).then(total).otherwise(None).alias(step.destination.name))

    def number(self, values: pl.Series, field: FieldModel) -> pl.Series:
        """A source as numbers: as it is where it holds them, else its text read by the field's declaration, a cell
        that cannot be read left empty, since the transform has already recorded its refusal."""
        import polars as pl

        from whyqd.reading.reading import ReadingParser

        if values.dtype.is_numeric():
            return values.cast(pl.Float64)
        reading = ReadingParser()
        cells = values.cast(pl.String).alias(reading.CELL)
        return reading.column(cells=cells, dtype=self.reads_as.value, policy=field.policy)[reading.VALUE].cast(
            pl.Float64
        )
