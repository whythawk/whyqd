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
    """Write a modifier before every source field, including the first: `+` to add it, or `-` to subtract it.

    An empty value counts as zero, unless every value in the row is empty. To add or subtract the result of several
    fields, nest another `CALCULATE` in place of a field, as in the second template.

    !!! warning
        This is still very rudimentary, as it only adds and subtracts.

    Examples:
      From these source data:

      | Income | Expenses |
      |---|---|
      | 100 | 40 |
      | 80 | |

      This action:

      ```text
      CALCULATE > 'balance' < [+ 'Income', - 'Expenses']
      ```

      Produces these destination data:

      | balance |
      |---|
      | 60.0 |
      | 80.0 |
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
            "field; null where every source field is empty."
        )
        self.structure = [ModifierModel, FieldModel]

    @property
    def modifiers(self) -> list[ModifierModel]:
        """The modifiers `+` and `-`."""
        return [
            ModifierModel(**{"name": self.ADD, "title": "Add"}),
            ModifierModel(**{"name": self.SUBTRACT, "title": "Subtract"}),
        ]

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        """Add a column with the result in each row, which is empty if every source value is."""
        import polars as pl

        pairs = self.chunks(lst=script.source, n=len(self.structure))
        terms = [(modifier.name, self.number(df[field.name], field)) for modifier, field in pairs]
        present = pl.any_horizontal([values.is_not_null() for _, values in terms])
        added = [values.fill_null(0.0) for sign, values in terms if sign == self.ADD]
        taken = [values.fill_null(0.0) for sign, values in terms if sign == self.SUBTRACT]
        total = pl.sum_horizontal([pl.lit(0.0), *added]) - pl.sum_horizontal([pl.lit(0.0), *taken])
        return df.with_columns(pl.when(present).then(total).otherwise(None).alias(script.destination.name))

    def number(self, values: pl.Series, field: FieldModel) -> pl.Series:
        """Return a source field's values as numbers, coerced by its policy if they are text."""
        import polars as pl

        if values.dtype.is_numeric():
            return values.cast(pl.Float64)
        return self.read(values, field).cast(pl.Float64)
