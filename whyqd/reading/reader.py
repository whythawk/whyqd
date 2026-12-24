# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import unicodedata
from typing import ClassVar

import polars as pl

from whyqd.config.patterns import PolarsPatterns
from whyqd.dtypes import CellType, FindingKind, ReadingKind, ReadingWarning, InvalidReason
from whyqd.models import FindingModel, PolicyModel, RulesModel


class BaseReadingParser:
    """What every type's reader shares: a cell's fixed steps, its digits, a reading's five columns, and how invalid
    cells are reported. Each type's reader inherits it."""

    CELL: ClassVar[str] = "cell"
    NORMAL: ClassVar[str] = RulesModel.NORMAL
    # What an invalid cell's shape writes for each digit, so cells differing only in their digits group together
    SHAPE_DIGIT: ClassVar[str] = "9"
    # A boolean's text for `true`, in any case: a stored boolean renders `TRUE`
    TRUE: ClassVar[str] = "true"
    WARNING_CODES: ClassVar[list[str]] = [warning.value for warning in ReadingWarning]
    # A reading's columns, and those every type's working frame holds
    KIND: ClassVar[str] = "kind"
    VALUE: ClassVar[str] = "value"
    REASON: ClassVar[str] = "reason"
    DETAIL: ClassVar[str] = "detail"
    WARNINGS: ClassVar[str] = "warnings"
    # A number's reading keeps each cell's currency marks too, so they are counted without stepping its cells again
    MARKS: ClassVar[str] = "marks"
    BLANK: ClassVar[str] = "blank"
    TYPE: ClassVar[str] = "type"
    FORM: ClassVar[str] = "form"
    MIXED: ClassVar[str] = "mixed"
    FITS: ClassVar[str] = "fits"
    SHAPE: ClassVar[str] = "shape"
    ROW: ClassVar[str] = "row"
    COUNT: ClassVar[str] = "count"
    FIRST: ClassVar[str] = "first"
    ADVICE: ClassVar[dict[str, tuple[str, str]]] = {
        "no-number": ("contains no number", "specify it in the schema's `missingValues`"),
        "two-numbers": ("contains two numbers", "separate them with a crosswalk action"),
        "number-form-character": ("contains a character such as `¹` or `½`", "correct the file, or delete the row"),
        "mixed-digits": ("has digits from different scripts", "correct the file, or delete the row"),
        "undeclared-character": (
            "contains something the policy does not specify",
            "specify it in the field's `policy`",
        ),
        "undeclared-sign": ("has a negative form the policy does not specify", "specify it in `rules.negative`"),
        "undeclared-exponent": (
            "has an exponent the policy does not specify",
            "set `rules.exponent`, if it is a number",
        ),
        "undeclared-non-finite": ("is `NaN` or `INF`", "set `rules.nonFinite`, or use `missingValues`"),
        "grouping-mismatch": ("does not match the specified marks", "correct `format`'s `decimalChar` and `groupChar`"),
        "too-many-digits": ("has more digits than its type can store", "use a `string` field"),
        "not-in-format": ("does not match the format", "correct `format`, or add to `rules.alternateFormats`"),
        "two-readings": ("has two possible meanings", "specify `format`"),
        "no-zone": ("has no offset, although others do", "specify `rules.zone`"),
        "impossible-date": ("is a date or time that does not exist", "correct `format`, or delete the row"),
        "error-cell": ("is a workbook's error cell", "use `missingValues`, or delete the row"),
        "missing-spaces": (
            "is one of the schema's `missingValues`, but with spaces around it",
            "add it to `missingValues` with its spaces, or strip them from every cell with the data source's `trim`",
        ),
        "list-form": (
            "starts with `[`, but is not a list",
            "correct the file, or separate its items with `|`",
        ),
    }

    def __init__(self) -> None:
        self.patterns = PolarsPatterns()
        # What each extension type's invalid cells hold and the thing to do, beside `ADVICE`, as `extend` gives them
        self.advised: dict[str, tuple[str, str]] = {}

    def where(self, row: int) -> str:
        """A row as a finding's message names it."""
        return f"row {row}"

    def is_blank(self, cells: pl.Series) -> pl.Series:
        """Empty or only whitespace: typing's blank, never a value. Load holds such a cell as written."""
        return (cells.is_null() | cells.str.contains(self.patterns.WHITESPACE) | (cells == "")).fill_null(True)

    def steps(self, cells: pl.Series) -> pl.Series:
        """A cell's fixed steps, whatever the field declares: bidirectional marks, NFKC, minus-like characters, ends."""
        p = self.patterns
        text = cells.str.replace_all(p.BIDI, "").str.normalize(self.NORMAL)
        return text.str.replace_all(p.MINUS, "-").str.strip_chars()

    def prepared(self, cells: pl.Series) -> tuple[pl.Series, pl.Series]:
        """A cell's text after its fixed steps, with other scripts' digits as `0` to `9`, and whether each mixed
        scripts."""
        return self.digits(self.steps(cells))

    def latin_digits(self, text: str) -> str | None:
        """A digit of any script as its value from Unicode's data, or `None` for a cell mixing scripts."""
        zeros = set()
        written = []
        for char in text:
            value = unicodedata.decimal(char, None)
            if value is not None:
                zeros.add(ord(char) - value)
            written.append(char if value is None else str(value))
        return "".join(written) if len(zeros) < 2 else None

    def digits(self, text: pl.Series) -> tuple[pl.Series, pl.Series]:
        """Other scripts' digits read as `0` to `9`, and whether each cell mixed scripts. Few cells hold any."""
        other = text.str.contains(self.patterns.OTHER_DIGIT).fill_null(False)
        if not other.any():
            return text, pl.repeat(False, text.len(), eager=True)
        latin = {cell: self.latin_digits(cell) for cell in text.filter(other).unique().to_list()}
        written = pl.Series(self.CELL, [latin.get(cell, cell) for cell in text.to_list()], dtype=pl.String)
        return written.fill_null(""), written.is_null() & text.is_not_null()

    def invalid(self, reasons: tuple[tuple[pl.Expr, InvalidReason | str | None], ...]) -> pl.Expr:
        """Why a cell is invalid: the reason of the first condition that holds, `None` meaning it reads; an extension
        type's reasons are its own text."""
        reason = pl.lit(None, dtype=pl.String)
        for condition, given in reversed(reasons):
            text = given.value if isinstance(given, InvalidReason) else given
            written = pl.lit(None, dtype=pl.String) if given is None else pl.lit(text)
            reason = pl.when(condition).then(written).otherwise(reason)
        return reason.alias(self.REASON)

    def outcome(self, read: pl.DataFrame, value: pl.Series) -> pl.DataFrame:
        """The five columns of a reading, from each cell's reason and value, and a column of its own for each warning a
        reader found, so a value's warnings are a list and an invalid cell or a blank has none; and a number's marks,
        where its reader kept them."""
        invalid = pl.col(self.REASON).is_not_null()
        blank = pl.col(self.BLANK) & (pl.col(self.TYPE) == CellType.STRING.value)
        undeclared = pl.col(self.REASON) == InvalidReason.UNDECLARED_CHARACTER.value
        empty = pl.lit(None, dtype=pl.String)
        detail = pl.when(undeclared).then(self.DETAIL) if self.DETAIL in read.columns else empty
        listed = pl.List(pl.String)
        warnings = pl.when(invalid | blank).then(pl.lit([], dtype=listed)).otherwise(self.warned(read))
        return read.with_columns(value.alias(self.VALUE)).select(
            pl.when(invalid)
            .then(pl.lit(ReadingKind.INVALID.value))
            .when(blank)
            .then(pl.lit(ReadingKind.BLANK.value))
            .otherwise(pl.lit(ReadingKind.VALUE.value))
            .alias(self.KIND),
            pl.when(invalid | blank).then(None).otherwise(self.VALUE).alias(self.VALUE),
            pl.col(self.REASON),
            detail.alias(self.DETAIL),
            warnings.alias(self.WARNINGS),
            *[pl.col(self.MARKS)] * (self.MARKS in read.columns),
        )

    def warned(self, read: pl.DataFrame) -> pl.Series:
        """Each cell's warnings, in `WARNING_CODES`' order, from a column of its own for each warning a reader found.
        Cells share few combinations, so each combination's list is written once and given to every cell holding it."""
        codes = [code for code in self.WARNING_CODES if code in read.columns]
        if not codes:
            return pl.repeat([], read.height, eager=True, dtype=pl.List(pl.String))
        combination = read.select(
            pl.sum_horizontal(pl.col(code).cast(pl.UInt32) * (1 << place) for place, code in enumerate(codes))
        ).to_series()
        lists = {
            key: [code for place, code in enumerate(codes) if key >> place & 1]
            for key in combination.unique().to_list()
        }
        return combination.replace_strict(lists, return_dtype=pl.List(pl.String))

    def read_string(self, *, cells: pl.Series, types: pl.Series, policy: PolicyModel) -> pl.DataFrame:
        """A text field keeps a cell exactly as written. A blank is a blank, and nothing can be invalid."""
        read = pl.DataFrame({self.BLANK: self.is_blank(cells) & (types == CellType.STRING.value), self.TYPE: types})
        return self.outcome(read.with_columns(pl.lit(None, dtype=pl.String).alias(self.REASON)), cells)

    def stored_types(self, types: pl.Series) -> dict[str, int]:
        """How many of a text field's cells a workbook stored as another type, which Excel may have converted on
        opening. Only what is stored can be shown, since the original is gone."""
        found = types.alias(self.CELL).drop_nulls().value_counts().iter_rows()
        return {tag: count for tag, count in found if tag not in (CellType.STRING.value, CellType.ERROR.value)}

    def findings(
        self,
        *,
        field: str,
        cells: pl.Series,
        readings: pl.DataFrame,
        rows: pl.Series | None = None,
        missing: list[str] | None = None,
    ) -> list[FindingModel]:
        """A column's invalid cells grouped by reason and shape, digits written as `9`, so ten thousand exceptions
        become a handful of decisions: `#-9999.99`, 365 cells, first at row 12. A cell that differs from one of the
        schema's `missing` values only by the spaces around it has that as its reason, whatever its type's reader
        gave."""
        rows = pl.int_range(1, cells.len() + 1, eager=True) if rows is None else rows
        stripped = cells.str.strip_chars()
        spaced = (stripped.is_in(missing or []) & (stripped != cells)).fill_null(False)
        spaced = spaced & readings[self.REASON].is_not_null()
        reason = pl.repeat(InvalidReason.MISSING_SPACES.value, cells.len(), eager=True, dtype=pl.String)
        invalid = pl.DataFrame(
            {
                self.SHAPE: cells.alias(self.CELL).str.replace_all(self.patterns.ANY_DIGIT, self.SHAPE_DIGIT),
                self.REASON: reason.zip_with(spaced, readings[self.REASON]),
                self.DETAIL: readings[self.DETAIL].set(spaced, None),
                self.ROW: rows.alias(self.CELL),
            }
        ).filter(pl.col(self.REASON).is_not_null())
        grouped = invalid.group_by(self.REASON, self.SHAPE).agg(
            pl.len().alias(self.COUNT), pl.col(self.ROW).min().alias(self.FIRST), pl.col(self.DETAIL).first()
        )
        ordered = grouped.sort(self.COUNT, self.REASON, self.SHAPE, descending=[True, False, False])
        return [self.finding(field=field, **row) for row in ordered.iter_rows(named=True)]

    def finding(
        self, *, field: str, reason: str, shape: str, count: int, first: int, detail: str | None
    ) -> FindingModel:
        """One group of a column's invalid cells as a finding: the field, how many cells of this shape, the first row,
        what they hold, and the one thing to do."""
        says, does = (self.ADVICE | self.advised)[reason]
        if reason == InvalidReason.NOT_IN_FORMAT.value and not shape.strip(f"{self.SHAPE_DIGIT}."):
            does = "set `rules.serial`, if these are Excel date serials"
        cells = (
            f"1 cell of shape `{shape}`, at {self.where(first)},"
            if count == 1
            else f"{count} cells of shape `{shape}`, first at {self.where(first)}, each of which"
        )
        named = f" (`{detail}`)" if detail else ""
        settings = {InvalidReason.MISSING_SPACES.value: "missingValues", InvalidReason.LIST_FORM.value: None}
        return FindingModel(
            code=reason,
            kind=FindingKind.ERROR,
            message=f"Field `{field}`: {cells} {says}{named}. {does[0].upper()}{does[1:]}.",
            rows=[first],
            field=field,
            shape=shape,
            count=count,
            unspecified=detail or None,
            setting=settings.get(reason, f"policy of `{field}`"),
        )
