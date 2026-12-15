# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar

import polars as pl

from whyqd.models import PolicyModel
from whyqd.reading.reader import BaseReadingParser


class BaseExtensionType(BaseReadingParser):
    """What a field type whyqd does not include implements, so it reads as whyqd's own types do: each cell a value, a
    blank, or invalid with its reason, by the field's declared policy, never by another cell.

    A package provides one in the entry point group `whyqd.types`, named `ext_…`, and a schema declares it in
    `extensions` before a field names it as its `type`. Its reader returns `outcome`'s five columns, as every reader of
    `ReadingParser` does, so whyqd reports its invalid cells and warnings with the rest. It pairs with text and with
    itself only: a source of another type mapped onto it is a conflict.

    Attributes:
      dtype: The Polars type it reads to. A column an action built already of this type passes unread, unless it is
        text, which every column not yet read holds, so a type reading to text reads every cell.
      reads: The parts of a policy it reads: `format`, and any of `RulesModel`'s rules; a field declaring another is
        an error.
      advice: For each reason it finds a cell invalid, what such a cell holds and the one thing to do, as `ADVICE` holds
        whyqd's own.

    Examples:
      ```python
      import polars as pl

      from whyqd.reading.extension import BaseExtensionType


      class Postcode(BaseExtensionType):
          dtype = pl.String
          advice = {"ext-not-a-postcode": ("is not a postcode", "correct the file, or delete the row")}

          def read(self, *, cells, types, policy):
              text = self.steps(cells).str.to_uppercase()
              read = pl.DataFrame({self.BLANK: self.is_blank(cells), self.TYPE: types})
              fits = text.str.contains(r"^[A-Z]{1,2}[0-9][A-Z0-9]? ?[0-9][A-Z]{2}$")
              invalid = self.invalid(((pl.col(self.BLANK) | fits, None), (pl.lit(True), "ext-not-a-postcode")))
              return self.outcome(read.with_columns(invalid), text)
      ```
    """

    dtype: ClassVar[type[pl.DataType] | pl.DataType] = pl.String
    reads: ClassVar[frozenset[str]] = frozenset()
    advice: ClassVar[dict[str, tuple[str, str]]] = {}

    def read(self, *, cells: pl.Series, types: pl.Series, policy: PolicyModel) -> pl.DataFrame:
        """Each cell's reading, one row to a cell, as `outcome` gives it.

        Parameters:
          cells: Each cell's text as stored, null where empty.
          types: Each cell's `CellType` tag.
          policy: The field's declaration; with none, an empty one.
        """
        raise NotImplementedError(f"`{type(self).__name__}` reads no cells. Its package must define `read`.")

    def write(self, values: pl.Series) -> pl.Series:
        """Its values as the text a CSV or a workbook holds; by default, Polars' own text."""
        return values.cast(pl.String)

    def data(self) -> str | None:
        """What the type reads with apart from its code, as a transform records it: a trained model's or a lookup
        table's checksum or version. `None` where it has none."""
        return None
