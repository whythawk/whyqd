# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar, NamedTuple

import polars as pl

from whyqd.config.patterns import PolarsPatterns
from whyqd.dtypes import CellType, ConformanceFinding, FieldType, ReadingKind
from whyqd.models import PolicyModel, ProposalModel
from whyqd.reading.reading import ReadingParser


class SwappedDates(NamedTuple):
    """How many dates a column stores, how many it has as text, the position of the first stored, and the pattern of its
    text dates, which is formatted with their separator."""

    stored: int
    text: int
    first: int
    pattern: str


class SwappedDateParser:
    """Whether Excel swapped the day and month of a column's stored dates, and the policy that corrects it.

    Excel, opening day-first text under a month-first locale, stores each date it can read month first, and leaves the
    rest as text. It does the same to month-first text under a day-first locale. So no stored date has a day above 12,
    and every text date has. One cell cannot show it. A column with no text dates cannot either, so it is never found
    here, and nor is one whose text dates are written in both orders.

    Examples:
      ```python
      import polars as pl

      from whyqd.reading.swapped import SwappedDateParser

      cells = pl.Series(["2024-01-04", "13/04/2024"])
      SwappedDateParser().find(cells=cells, types=pl.Series(["d", "s"]))   # 1 stored date, and 1 as text
      ```
    """

    CODE: ClassVar[str] = ConformanceFinding.DATES_SWAPPED.value
    # No month is above 12, so where Excel expects the month and finds a higher day, it leaves the date as text
    MONTHS: ClassVar[int] = 12
    DAYS: ClassVar[int] = 31
    # A stored date's rendering, its day and month exchanged
    STORED: ClassVar[str] = "yyyy-dd-MM"
    # By which of a text date's two numbers is its day
    PATTERNS: ClassVar[dict[str, str]] = {"first": "dd{0}MM{0}yyyy", "second": "MM{0}dd{0}yyyy"}
    ADVICE: ClassVar[str] = (
        "Excel may have exchanged the day and month of each stored date when the file was opened; check one with the "
        f"publisher, and if it is swapped, specify `rules.cellFormats` as `{{'{CellType.DATE.value}': '{STORED}'}}`"
    )

    def __init__(self) -> None:
        self.patterns = PolarsPatterns()
        self.reader = ReadingParser()

    def stored_days(self, cells: pl.Series, types: pl.Series) -> pl.Series:
        """Each stored date's day, null for any other cell, a time alone included."""
        days = cells.str.extract(self.patterns.STORED_DAY).cast(pl.Int64)
        return days.zip_with(types == CellType.DATE.value, pl.repeat(None, cells.len(), eager=True, dtype=pl.Int64))

    def text_dates(self, cells: pl.Series, types: pl.Series) -> pl.DataFrame:
        """Each cell's date as text of two numbers and a year: both numbers, its separator, and its year, each null for
        a cell that is no such date."""
        parts = cells.str.extract_groups(self.patterns.DATE_AND_TIME).struct.unnest()
        first, second = (pl.col(name).cast(pl.Int64, strict=False) for name in ("first", "second"))
        is_date = (
            (pl.col("separator") == pl.col("again"))
            & first.is_between(1, self.DAYS)
            & second.is_between(1, self.DAYS)
            # One of the two is the month, so house numbers such as `14/15/16` are no date
            & ((first <= self.MONTHS) | (second <= self.MONTHS))
            & (types == CellType.STRING.value)
        )
        return parts.select(
            pl.when(is_date).then(column).alias(name)
            for name, column in (
                ("first", first),
                ("second", second),
                ("separator", pl.col("separator")),
                ("year", pl.col("year")),
            )
        )

    def find(self, *, cells: pl.Series, types: pl.Series | None) -> SwappedDates | None:
        """A column's swapped dates, counted, or `None` where its cells do not show a swap.

        Parameters:
          cells: Each cell's text as stored, null where empty.
          types: Each cell's `CellType` tag, for a file that stores them.
        """
        if types is None or not (types == CellType.DATE.value).any():
            return None
        stored = self.stored_days(cells, types)
        if stored.null_count() == stored.len() or (stored > self.MONTHS).any():
            return None
        text = self.text_dates(cells, types).drop_nulls()
        if text.is_empty():
            return None
        pattern = next((p for number, p in self.PATTERNS.items() if (text[number] > self.MONTHS).all()), None)
        if pattern is None:
            return None
        return SwappedDates(
            stored=stored.len() - stored.null_count(),
            text=text.height,
            first=stored.is_not_null().arg_true()[0],
            pattern=pattern,
        )

    def says(self, found: SwappedDates) -> str:
        """What was found, in counts, for a warning."""
        return (
            f"each of its {found.text} text dates has a day above {self.MONTHS}, and none of its {found.stored} stored "
            "dates has"
        )

    def propose(
        self,
        *,
        field: str,
        cells: pl.Series,
        types: pl.Series | None,
        dtype: str | None = None,
        policy: PolicyModel | None = None,
    ) -> ProposalModel | None:
        """The policy that corrects a column's swapped dates, or `None` if none is swapped, or no one format is valid
        for them all. None is proposed for a year of two digits, as no cell shows its century.

        Parameters:
          field: The column's field, named in the proposal.
          cells: Each cell's text as stored, null where empty.
          types: Each cell's `CellType` tag, for a file that stores them.
          dtype: The type the column is coerced to, if any. The policy is for a `datetime` where it is one, else a
            `date`.
          policy: The policy the field has already, whose other parts are preserved.
        """
        found = self.find(cells=cells, types=types)
        if found is None:
            return None
        if dtype != FieldType.DATETIME.value:
            dtype = FieldType.DATE.value
        text = self.text_dates(cells, types)
        declared = policy.model_dump(mode="json", by_alias=True, exclude_unset=True) if policy else {}
        if not declared.get("format"):
            written = text.drop_nulls().select("separator", pl.col("year").str.len_chars()).unique().rows()
            if len(written) != 1 or written[0][1] != len("yyyy"):
                return None
            declared["format"] = found.pattern.format(written[0][0])
        declared["rules"] = (declared.get("rules") or {}) | {"cellFormats": {CellType.DATE.value: self.STORED}}
        corrected = PolicyModel(**declared)
        dated = self.stored_days(cells, types).is_not_null() | text["first"].is_not_null()
        read = self.reader.column(cells=cells.filter(dated), types=types.filter(dated), dtype=dtype, policy=corrected)
        if not (read[self.reader.KIND] == ReadingKind.VALUE.value).all():
            return None
        return ProposalModel(
            setting="policy",
            field=field,
            value=corrected,
            type=dtype,
            evidence=(
                f"As type `{dtype}`, it coerces all {found.stored + found.text} dates, exchanging the day and month of the "
                f"{found.stored} stored: {self.says(found)}."
            ),
        )
