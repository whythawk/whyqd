# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar, TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.dtypes import FieldType
from whyqd.models import ModifierModel, FieldModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaScriptModel


class Action(BaseSchemaAction):
    """Each source takes a modifier, the first included: `+` adds it, `-` subtracts it. To change a sum's sign before
    it is added, nest a `CALCULATE` in place of a field, as the second template shows.

    !!! warning
        This is still very rudimentary. Enhancements should stick to basic `reverse Polish notation` arithmetic.
    """

    templates = (
        "CALCULATE > 'destination_field' < [modifier 'source_field', modifier 'source_field', etc.]",
        "CALCULATE > 'destination_field' < [modifier 'source_field', modifier [CALCULATE < [- 'source_field']]]",
    )
    examples = (
        "CALCULATE > 'total' < [+ 'income', - 'expenses']",
        "CALCULATE > 'total' < [+ 'income', + [CALCULATE < [- 'expenses']]]",
    )
    reads_as = FieldType.NUMBER
    ADD: ClassVar[str] = "+"
    SUBTRACT: ClassVar[str] = "-"

    def __init__(self) -> None:
        super().__init__()
        self.name = "CALCULATE"
        self.title = "Calculate"
        self.description = (
            "Add and subtract the values of source fields, each coerced to a number, to produce a destination "
            "field; empty where every source field is."
        )
        self.structure = [ModifierModel, FieldModel]

    @property
    def modifiers(self) -> list[ModifierModel]:
        return [
            ModifierModel(**{"name": self.ADD, "title": "Add"}),
            ModifierModel(**{"name": self.SUBTRACT, "title": "Subtract"}),
        ]

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        """The sum of the added sources less the sum of the subtracted, each read as a number, an empty term counting
        as nothing; empty where every term is."""
        import polars as pl

        pairs = self.chunks(lst=script.source, n=len(self.structure))
        terms = [(modifier.name, self.number(df[field.name], field)) for modifier, field in pairs]
        present = pl.any_horizontal([values.is_not_null() for _, values in terms])
        added = [values.fill_null(0.0) for sign, values in terms if sign == self.ADD]
        taken = [values.fill_null(0.0) for sign, values in terms if sign == self.SUBTRACT]
        total = pl.sum_horizontal([pl.lit(0.0), *added]) - pl.sum_horizontal([pl.lit(0.0), *taken])
        return df.with_columns(pl.when(present).then(total).otherwise(None).alias(script.destination.name))

    def number(self, values: pl.Series, field: FieldModel) -> pl.Series:
        """A source as numbers: as it is where it holds them, else its text read by the field's declaration, a cell
        that cannot be read left empty, since the transform has already recorded it as invalid."""
        import polars as pl

        if values.dtype.is_numeric():
            return values.cast(pl.Float64)
        return self.read(values, field).cast(pl.Float64)
