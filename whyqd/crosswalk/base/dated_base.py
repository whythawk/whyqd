# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Callable
from typing import ClassVar, TYPE_CHECKING

from whyqd.crosswalk.base.action_base import BaseSchemaAction
from whyqd.dtypes import FieldType
from whyqd.models import FieldModel, ModifierModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaScriptModel


class BaseDatedAction(BaseSchemaAction):
    """The base of an action that selects one value in each row by its date, from pairs of a value and a date.

    Each action defines `beats`, which compares two dates, and its `name`, `title`, and `description`. A later pair
    replaces the one selected so far, unless its value or its date is empty, or the earlier date `beats` its own.

    Examples:
      ```python
      class Action(BaseDatedAction):
          beats = operator.gt
      ```
    """

    reads_as = FieldType.DATE
    dated = True
    maps_directly = True
    LINKS: ClassVar[str] = "+"
    beats: ClassVar[Callable[[pl.Series, pl.Series], pl.Series]]

    def __init__(self) -> None:
        super().__init__()
        self.structure = [FieldModel, ModifierModel, FieldModel]

    @property
    def modifiers(self) -> list[ModifierModel]:
        """The modifier `+`, which joins a value to its date."""
        return [ModifierModel(**{"name": self.LINKS, "title": "Links"})]

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        """Add a column with the value selected in each row."""
        chosen = latest = None
        for value, _, date in self.chunks(lst=script.source, n=len(self.structure)):
            dates = self.date(df[date.name], date)
            values = dates if value.name == date.name else df[value.name]
            if chosen is None:
                chosen, latest = values, dates
                continue
            kept = dates.is_null() | self.beats(latest, dates).fill_null(False)
            chosen = self.choose(kept, chosen, values)
            latest = self.choose(kept, latest, dates)
        return df.with_columns(chosen.alias(script.destination.name))

    def date(self, values: pl.Series, field: FieldModel) -> pl.Series:
        """Return a source field's values as dates, coerced by its policy if they are text."""
        import polars as pl

        if isinstance(values.dtype, (pl.Date, pl.Datetime)):
            return values
        return self.read(values, field)

    def choose(self, kept: pl.Series, held: pl.Series, offered: pl.Series) -> pl.Series:
        """Return `held` in each row that is `kept`, and `offered` in the rest, or the other if that is empty."""
        import polars as pl

        return pl.select(
            pl.when(kept).then(pl.coalesce(held, offered)).otherwise(pl.coalesce(offered, held))
        ).to_series()
