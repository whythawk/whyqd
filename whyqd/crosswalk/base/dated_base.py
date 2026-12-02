# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Callable
from typing import ClassVar, TYPE_CHECKING

from whyqd.crosswalk.base.action_base import BaseSchemaAction
from whyqd.dtypes import FieldType
from whyqd.models import FieldModel, ModifierModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaStepModel


class BaseDatedAction(BaseSchemaAction):
    """An action choosing, row by row, among pairs of a value and its date, linked by `LINKS`. The pairs are read in
    order: a later pair's value replaces the one chosen so far unless that value is empty, or the date chosen so far
    `beats` its own; an empty date never wins. A value that is its own date is chosen as the date.

    Each action sets `beats`, the comparison, and its own words.

    Examples:
      ```python
      class Action(BaseDatedAction):
          beats = operator.gt
      ```
    """

    reads_as = FieldType.DATE
    dated = True
    maps_directly = True
    native = True
    LINKS: ClassVar[str] = "+"
    beats: ClassVar[Callable[[pl.Series, pl.Series], pl.Series]]

    def __init__(self) -> None:
        super().__init__()
        self.structure = [FieldModel, ModifierModel, FieldModel]

    @property
    def modifiers(self) -> list[ModifierModel]:
        return [ModifierModel(**{"name": self.LINKS, "title": "Links"})]

    def transform(self, *, df: pl.DataFrame, step: SchemaStepModel) -> pl.DataFrame:
        """The value of the pair whose date wins in each row, its sources left as read."""
        chosen = latest = None
        for value, _, date in self.chunks(lst=step.source, n=len(self.structure)):
            dates = self.date(df[date.name], date)
            values = dates if value.name == date.name else df[value.name]
            if chosen is None:
                chosen, latest = values, dates
                continue
            kept = dates.is_null() | self.beats(latest, dates).fill_null(False)
            chosen = self.choose(kept, chosen, values)
            latest = self.choose(kept, latest, dates)
        return df.with_columns(chosen.alias(step.destination.name))

    def date(self, values: pl.Series, field: FieldModel) -> pl.Series:
        """A source's dates: as it is where it holds them, else its text read by the field's declaration, a cell that
        cannot be read left empty, since the transform has already recorded its refusal."""
        import polars as pl

        if isinstance(values.dtype, (pl.Date, pl.Datetime)):
            return values
        return self.read(values, field)

    def choose(self, kept: pl.Series, held: pl.Series, offered: pl.Series) -> pl.Series:
        """`held` where `kept`, else `offered`, each falling back on the other where it is empty."""
        import polars as pl

        return pl.select(
            pl.when(kept).then(pl.coalesce(held, offered)).otherwise(pl.coalesce(offered, held))
        ).to_series()
