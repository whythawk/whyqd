# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import ast
import math
from dataclasses import dataclass
from datetime import datetime, time
from decimal import Decimal
from typing import ClassVar

import polars as pl

from whyqd.dtypes import (
    CellType,
    ConformanceFinding,
    FieldFamilies,
    FieldType,
    FindingKind,
    InvalidReason,
    MimeType,
    Place,
    ReadingKind,
    TermChange,
    TermValue,
)
from whyqd.models import FieldModel, FindingModel, PolicyModel, ReportModel
from whyqd.parsers.termlist import TermListParser
from whyqd.reading.extension import BaseExtensionType
from whyqd.reading.reading import ReadingParser
from whyqd.reading.swapped import SwappedDateParser
from whyqd.sources.address import AddressParser
from whyqd.sources.cell import CellParser
from whyqd.sources.row_key import RowKeyParser


@dataclass
class InvalidCells:
    """One source field's invalid cells, kept until the actions have run, since only a surviving row fails a run."""

    field: str
    cells: pl.Series
    readings: pl.DataFrame
    rows: pl.Series


class ConformanceParser:
    """Make a table conform to its destination schema, or say why it cannot.

    A field with a declared type is read at the source. Every invalid cell is carried through the actions by the row
    key, and a destination field is then read from whatever the crosswalk built and its constraints checked. An invalid
    cell fails the transform only where the crosswalk reads it, in a row that survives. Each run finishes reading
    first, so one report holds everything found, and a transform either has a table that conforms or has none.

    Examples:
      ```python
      conformance = ConformanceParser()
      df = conformance.source(table=table, types=types, fields=fields, missing=[], inputs={})
      df = conformance.destination(df=actions(df), fields=destination, missing=[], policies={})
      conformance.report(path=path, mime=mime).findings
      ```
    """

    TEXT: ClassVar[str] = FieldType.STRING.value
    # A boolean maps to a number and back, each read with a warning, as numbers map to each other
    NUMBERS_OR_BOOLEAN: ClassVar[frozenset[str]] = FieldFamilies.NUMBERS | {FieldType.BOOLEAN.value}
    WARNINGS: ClassVar[dict[str, str]] = {
        ConformanceFinding.STORED_AS_OTHER_TYPE.value: (
            "a workbook stores these as another type, which Excel may have converted when the file was opened; "
            "check them with the publisher"
        ),
        ConformanceFinding.SEVERAL_CURRENCIES.value: (
            "the amounts are in several currencies; separate them with a crosswalk action before you calculate a total"
        ),
        ConformanceFinding.TERM_DEPRECATED.value: TermListParser.ACTIONS[TermChange.DEPRECATED],
        SwappedDateParser.CODE: SwappedDateParser.ADVICE,
        ConformanceFinding.VALUE_UNLISTED.value: (
            "none of these is one of the field's categories; assign its terms with `CATEGORISE`, or correct the action "
            "that copied these values"
        ),
        "currency-read": (
            "the numbers have a currency mark that the policy does not specify; specify it in `rules.currency` "
            "to confirm it"
        ),
        "sign-read": (
            "a negative form such as `(x)` was coerced to a negative number; specify it in `rules.negative` to "
            "confirm it"
        ),
        "percent-read": "percentages were coerced to fractions, `5%` to 0.05; specify `rules.percent` to confirm it",
        "marks-read": "the cells themselves determined which mark is the decimal; specify `format` to confirm it",
        "exponent-read": (
            "numbers with an exponent were coerced, `1e3` to 1000; set `rules.exponent` to confirm it, or use a "
            "`string` field for references"
        ),
        "exact-decimal": (
            "the values have more digits than a `Float64` can store, so they were coerced to exact decimals; "
            "specify `base` as `decimal` to confirm it"
        ),
        "integer-rounded": "numbers were rounded to integers, `5.5` to 6; use a `number` field to preserve the fraction",
        "serial-read": (
            "bare numbers were coerced to dates, as serial numbers, text by Excel's 1900 system; specify "
            "`rules.serial` to confirm it"
        ),
        "month-name-read": "month names were coerced with no language specified; specify `rules.language` to confirm it",
        "date-order-read": (
            "the cells themselves determined the order of the dates, as in `13/04/2024`; specify `format` to confirm it"
        ),
        "year-below-1000": (
            "the values were coerced to years before 1000; specify `yy` and `rules.yearStart` if the year is shortened"
        ),
        "time-dropped": "the time was removed from these dates; use a `datetime` field to preserve it",
        "repeated-hour": (
            "the clocks went back, so these times occurred twice, and were coerced to the earlier; check them if "
            "the hour matters"
        ),
        "boolean-as-number": (
            "booleans were coerced to numbers, `true` to 1 and `false` to 0; check that the destination field "
            "should be a number"
        ),
        "number-as-boolean": (
            "numbers were coerced to booleans, 1 to `true` and 0 to `false`; check that the destination field "
            "should be a boolean"
        ),
        ConformanceFinding.UNREAD_INVALID.value: (
            "no action reads this field, so it does not stop the transform; correct its type or policy, or remove it"
        ),
    }

    # Between a list's items in a text format
    SEPARATOR: ClassVar[str] = "|"
    # A list's place in its column, kept beside its items while they are read one by one, so each list is rebuilt
    PLACE: ClassVar[str] = "place"
    # The Polars types a destination field takes as they are, once an action has built them
    TYPED: ClassVar[dict[str, tuple[type[pl.DataType], ...]]] = {
        FieldType.NUMBER.value: (pl.Float64, pl.Float32),
        FieldType.BOOLEAN.value: (pl.Boolean,),
        FieldType.DATETIME.value: (pl.Datetime,),
        FieldType.TIME.value: (pl.Time,),
        FieldType.DURATION.value: (pl.Duration,),
    }

    def __init__(self) -> None:
        self.reading = ReadingParser()
        self.swapped = SwappedDateParser()
        self.cell = CellParser()
        self.row_key = RowKeyParser()
        self.invalid: list[InvalidCells] = []
        # The source schema's missing values, which a field typed only at the destination is still checked against
        self.source_missing: list[str] = []
        self.conflicted: set[str] = set()
        self.errors: list[FindingModel] = []
        self.warnings: list[FindingModel] = []
        self.places: list[int] | None = None
        self.place = Place.ROW

    def locate(self, *, places: pl.DataFrame, place: Place) -> None:
        """Name each row by where the file holds it, as a spreadsheet or a text editor shows it.

        Parameters:
          places: Where the file holds each row of the table, as `TableParser.table` gives it.
          place: What those count, a sheet's rows or a text file's lines.
        """
        self.places, self.place = places[AddressParser.FIRST].to_list(), place
        self.reading.where = self.where

    def where(self, row: int) -> str:
        """A row key as a message names it: the file's own number for it, once `locate` has said where each is."""
        return f"row {row}" if self.places is None else f"{self.place} {self.places[row]}"

    def found(self) -> list[FindingModel]:
        """Everything found, errors first, each finding's rows given by the file's numbers too."""
        every = [*self.errors, *self.warnings]
        if self.places is None:
            return every
        return [f.model_copy(update={"fileRows": [self.places[row] for row in f.rows]}) for f in every]

    def extend(self, *, types: dict[str, BaseExtensionType]) -> None:
        """Read these extension types too, as `ReadingParser.extend` does."""
        self.reading.extend(types=types)

    def missing(self, cells: pl.Series, missing: list[str]) -> pl.Series:
        """A cell the schema declares to mean nothing, as an empty one."""
        if not missing:
            return cells
        return cells.zip_with(
            ~cells.is_in(missing).fill_null(False), pl.repeat(None, cells.len(), eager=True, dtype=pl.String)
        )

    def is_declared(self, field: FieldModel) -> bool:
        """Whether a field says how to read it: a type other than text, or a policy."""
        return field.dtype not in (self.TEXT, *FieldFamilies.NOT_READ) or field.policy is not None

    def source(
        self,
        *,
        table: pl.DataFrame,
        types: pl.DataFrame,
        fields: list[FieldModel],
        missing: list[str],
        inputs: dict[str, str],
        text: set[str] | None = None,
        read_fields: set[str] | None = None,
    ) -> pl.DataFrame:
        """The table for the actions: each declared field read, the rest kept as text. `inputs` names an undeclared field
        an action reads as a type, whose invalid cells are recorded and whose text is left for that action. `text` names
        the fields used as text, the only ones where a cell stored as another type matters, and `read_fields` those an
        action reads, the only ones checked for swapped dates; every field, if not given."""
        rows = table[self.row_key.ROW]
        self.source_missing = missing
        columns = []
        for field in fields:
            if field.name not in table.columns:
                continue
            cells = self.missing(table[field.name].alias(self.reading.CELL), missing)
            tags = types[field.name] if field.name in types.columns else None
            if read_fields is None or field.name in read_fields:
                self.warn_swapped(field=field, cells=cells, types=tags, rows=rows)
            if self.is_declared(field) and field.dtype not in FieldFamilies.NOT_READ:
                read = self.reading.column(cells=cells, dtype=field.dtype, policy=field.policy, types=tags)
                self.keep(field=field.name, cells=cells, readings=read, rows=rows)
                self.warn_currencies(field=field.name, readings=read, dtype=field.dtype, policy=field.policy)
                columns.append(read[self.reading.VALUE].alias(field.name))
                continue
            columns.append(cells.alias(field.name))
            if tags is not None and (text is None or field.name in text):
                self.warn_stored(field=field.name, types=tags, rows=rows)
            if field.name in inputs:
                read = self.reading.column(cells=cells, dtype=inputs[field.name], types=tags)
                self.keep(field=field.name, cells=cells, readings=read, rows=rows)
        return table.with_columns(columns)

    def keep(self, *, field: str, cells: pl.Series, readings: pl.DataFrame, rows: pl.Series) -> None:
        """Hold a field's invalid cells until the rows that survive are known, and report what warns."""
        self.invalid.append(InvalidCells(field=field, cells=cells, readings=readings, rows=rows))
        self.warn_cells(field=field, readings=readings, rows=rows)

    def warn_currencies(self, *, field: str, readings: pl.DataFrame, dtype: str, policy: PolicyModel | None) -> None:
        """Warn where a number field reads more than one currency, with each one's count, so nobody sums them."""
        if dtype not in FieldFamilies.NUMBERS:
            return
        counts = self.reading.numbers.currencies(readings=readings, policy=policy or PolicyModel())
        if sum(1 for count in counts.values() if count) > 1:
            detail = ", ".join(f"`{mark}`: {count}" for mark, count in counts.items() if count)
            self.warn(
                code=ConformanceFinding.SEVERAL_CURRENCIES.value,
                field=field,
                says=detail,
                count=sum(counts.values()),
                first=None,
            )

    def warn(self, *, code: str, field: str, says: str, count: int, first: int | None) -> None:
        """Report a warning on `field`: what was found, how many cells, the first row where one is known, and the
        warning's text from `WARNINGS`."""
        where = "" if first is None else f", first at {self.where(first)}"
        self.warnings.append(
            FindingModel(
                code=code,
                kind=FindingKind.WARNING,
                message=f"Field `{field}`: {says}{where}: {self.WARNINGS[code]}.",
                rows=[] if first is None else [first],
                field=field,
                count=count,
            )
        )

    def warn_swapped(self, *, field: FieldModel, cells: pl.Series, types: pl.Series | None, rows: pl.Series) -> None:
        """Warn where a field's stored dates look swapped, until its policy says how stored dates are written."""
        if field.policy and field.policy.declared_rules().cellFormats:
            return
        if found := self.swapped.find(cells=cells, types=types):
            self.warn(
                code=self.swapped.CODE,
                field=field.name,
                says=self.swapped.says(found),
                count=found.stored,
                first=rows[found.first],
            )

    def warn_stored(self, *, field: str, types: pl.Series, rows: pl.Series) -> None:
        """Warn where a text field's cells are stored in a workbook as another type, by each type's count."""
        stored = self.reading.stored_types(types)
        if stored:
            first = rows.filter(types.is_in(list(stored)).fill_null(False)).min()
            says = ", ".join(
                f"{count} {CellType(tag).name.lower()} cell{'s' if count != 1 else ''}" for tag, count in stored.items()
            )
            self.warn(
                code=ConformanceFinding.STORED_AS_OTHER_TYPE.value,
                field=field,
                says=says,
                count=sum(stored.values()),
                first=first,
            )

    def warn_cells(self, *, field: str, readings: pl.DataFrame, rows: pl.Series) -> None:
        """One warning for each code a field's readings carry, with how many cells and the first row."""
        warned = readings[self.reading.WARNINGS]
        for code in warned.explode().drop_nulls().unique().sort().to_list():
            mask = warned.list.contains(code).fill_null(False)
            self.warn(
                code=code,
                field=field,
                says=f"{mask.sum()} cell{'s' if mask.sum() != 1 else ''}",
                count=mask.sum(),
                first=rows.filter(mask).min(),
            )

    def settle_source(self, *, df: pl.DataFrame, read_fields: set[str]) -> None:
        """Turn the source's invalid cells into findings: a surviving row in a field the crosswalk reads is an error,
        and an unread field only warns."""
        surviving = df[self.row_key.ROW].cast(pl.UInt32)
        for invalid in self.invalid:
            kept = invalid.rows.is_in(surviving.implode()).fill_null(False)
            readings = invalid.readings.filter(kept)
            if readings[self.reading.REASON].null_count() == readings.height:
                continue
            found = self.reading.findings(
                field=invalid.field,
                cells=invalid.cells.filter(kept),
                readings=readings,
                rows=invalid.rows.filter(kept).cast(pl.Int64),
                missing=self.source_missing,
            )
            if invalid.field in read_fields:
                self.errors += found
            else:
                count = readings[self.reading.REASON].drop_nulls().len()
                self.warn(
                    code=ConformanceFinding.UNREAD_INVALID.value,
                    field=invalid.field,
                    says=f"{count} invalid cell{'s' if count != 1 else ''}",
                    count=count,
                    first=None,
                )
        self.invalid = []

    def destination(
        self, *, df: pl.DataFrame, fields: list[FieldModel], missing: list[str], policies: dict[str, PolicyModel]
    ) -> pl.DataFrame:
        """Read each destination field from what the crosswalk built, and check what it declares. `policies` holds the
        reading of text an action built."""
        rows = df[self.row_key.ROW].cast(pl.Int64)
        for field in fields:
            if field.name not in df.columns or field.name in self.conflicted:
                continue
            column = df[field.name]
            if field.dtype in FieldFamilies.NOT_READ:
                invalid = None
                if field.dtype == FieldType.LIST.value:
                    column, invalid = self.lists(field=field, column=column, rows=rows)
                    if field.itemType not in (None, self.TEXT):
                        column = self.items(field=field, column=column, rows=rows)
                    df = df.with_columns(column)
                self.check_constraints(field=field, column=column, rows=rows, skip=invalid)
                continue
            if self.is_typed_as(column, field.dtype):
                self.check_constraints(field=field, column=column, rows=rows)
                continue
            cells, tags = self.as_cells(column)
            cells = self.missing(cells, missing)
            policy = policies.get(field.name) or field.policy
            read = self.reading.column(cells=cells, dtype=field.dtype, policy=policy, types=tags)
            self.warn_cells(field=field.name, readings=read, rows=rows)
            self.warn_currencies(field=field.name, readings=read, dtype=field.dtype, policy=policy)
            self.errors += self.reading.findings(
                field=field.name, cells=cells, readings=read, rows=rows, missing=[*self.source_missing, *missing]
            )
            # A text field keeps a whitespace-only cell as written, though it counts as blank when a value is required
            value = cells if field.dtype == self.TEXT else read[self.reading.VALUE]
            df = df.with_columns(value.alias(field.name))
            invalid = read[self.reading.KIND] == ReadingKind.INVALID.value
            self.check_constraints(field=field, column=df[field.name], rows=rows, skip=invalid)
        return df

    def lists(self, *, field: FieldModel, column: pl.Series, rows: pl.Series) -> tuple[pl.Series, pl.Series]:
        """A list field's values, each item as text; text that is no list is invalid as a cell is, at its row.

        Returns:
          The lists, and whether each value is invalid.
        """
        values = column.to_list()
        lists = [self.split(value) if isinstance(value, str) else value for value in values]
        read = zip(lists, values, strict=True)
        invalid = pl.Series([held is None and value is not None for held, value in read], dtype=pl.Boolean)
        if invalid.any():
            reason = pl.Series([InvalidReason.LIST_FORM.value if no else None for no in invalid], dtype=pl.String)
            detail = pl.repeat(None, len(values), eager=True, dtype=pl.String)
            self.errors += self.reading.findings(
                field=field.name,
                cells=pl.Series(
                    [value if no else None for value, no in zip(values, invalid, strict=True)], dtype=pl.String
                ),
                readings=pl.DataFrame({self.reading.REASON: reason, self.reading.DETAIL: detail}),
                rows=rows,
            )
        return pl.Series(field.name, [self.as_list(held) for held in lists], dtype=pl.List(pl.String)), invalid

    def split(self, text: str) -> list | None:
        """The items of a list held as text, as a CSV or `.xlsx` output has them, or as 1.x printed them; or `None`,
        where the text opens as 1.x's do but is neither."""
        if text.strip().startswith("["):
            try:
                printed = ast.literal_eval(text.strip())
            except (ValueError, SyntaxError, TypeError):
                printed = None
            if isinstance(printed, list):
                return printed
            if self.SEPARATOR not in text:
                return None
        return [item if item.strip() else None for item in text.split(self.SEPARATOR)] if text.strip() else []

    def items(self, *, field: FieldModel, column: pl.Series, rows: pl.Series) -> pl.Series:
        """A list's items, each read as its `itemType` in that type's canonical form, as Table Schema reads a list, a
        list field holding no policy; an item that cannot be read is invalid as a cell is, at its row, and kept empty.

        Returns:
          The lists, each item of its type, a missing list kept missing.
        """
        place = self.PLACE
        listed = pl.DataFrame({place: pl.int_range(0, column.len(), eager=True), self.reading.CELL: column})
        flat = listed.explode(self.reading.CELL)
        cells = flat[self.reading.CELL].cast(pl.String)
        read = self.reading.column(cells=cells, dtype=field.itemType)
        at = rows.gather(flat[place])
        self.warn_cells(field=field.name, readings=read, rows=at)
        self.errors += self.reading.findings(field=field.name, cells=cells, readings=read, rows=at)
        values = flat.with_columns(read[self.reading.VALUE].alias(self.reading.CELL))
        rebuilt = values.group_by(place, maintain_order=True).agg(pl.col(self.reading.CELL))[self.reading.CELL]
        return rebuilt.zip_with(column.is_not_null(), pl.Series([None] * column.len(), dtype=rebuilt.dtype)).alias(
            field.name
        )

    def is_typed_as(self, column: pl.Series, dtype: str) -> bool:
        """Whether a built column already holds its destination type, so it is passed on as it is: a date is a date,
        or a time-zone-free datetime at midnight in every row."""
        if dtype == FieldType.DATE.value:
            if column.dtype == pl.Date:
                return True
            values = column.drop_nulls()
            return (
                isinstance(column.dtype, pl.Datetime)
                and column.dtype.time_zone is None
                and (values == values.dt.truncate("1d")).all()
            )
        if extension := self.reading.extension(dtype):
            # Text is what every unread column holds, so a type reading to text always reads its column
            return extension.dtype != pl.String and column.dtype == extension.dtype
        typed = isinstance(column.dtype, self.TYPED.get(dtype, ()))
        # An empty time column is read like any other column, never passed on as typed
        return typed and not (dtype == FieldType.TIME.value and column.null_count() == column.len())

    def as_cells(self, column: pl.Series) -> tuple[pl.Series, pl.Series]:
        """A built column as a reader takes it: each value's text and cell type, rendered as a stored cell would be, so
        a value has one text whichever path it takes. Text, an empty one included, stays as written; an exact decimal
        and an infinity, which no cell stores, keep their own text."""
        texts, tags = [], []
        for value in column.to_list():
            if value is None or (isinstance(value, float) and math.isnan(value)):
                tag, text = CellType.STRING, None
            elif isinstance(value, str):
                tag, text = CellType.STRING, value
            elif isinstance(value, Decimal) or (isinstance(value, float) and math.isinf(value)):
                tag, text = CellType.NUMBER, str(value)
            else:
                tag, text = self.cell.render(value=value)
            texts.append(text)
            tags.append(tag.value)
        return pl.Series(self.reading.CELL, texts, dtype=pl.String), pl.Series(self.reading.CELL, tags, dtype=pl.String)

    def as_list(self, value) -> list | None:
        """A list's value, each item as text; a value that is not a list is a list of one."""
        if self.is_null(value):
            return None
        if not isinstance(value, list):
            value = [value]
        if not value:
            return None
        return [None if self.is_null(item) else self.as_item(item) for item in value]

    def is_null(self, item) -> bool:
        """Whether a list's item holds nothing: `None`, or a float that is not a number."""
        return item is None or (isinstance(item, float) and math.isnan(item))

    def as_item(self, item) -> str:
        """A list's item as text: a date read at the source as its date alone, as a date cell renders."""
        if isinstance(item, datetime) and item.time() == time(0):
            return item.date().isoformat()
        return str(item).strip()

    def check_constraints(
        self, *, field: FieldModel, column: pl.Series, rows: pl.Series, skip: pl.Series | None = None
    ) -> None:
        """Check each constraint the field applies. An invalid cell has already been reported, so it is not counted
        again."""
        limits = field.constraints
        if limits is None:
            return
        self.warn_unlisted(field=field, column=column, rows=rows)
        kept = pl.repeat(True, column.len(), eager=True) if skip is None else ~skip
        blank = column.is_null()
        if field.dtype == self.TEXT:
            blank = self.reading.is_blank(column.cast(pl.String))
        failures = {}
        if limits.required:
            failures[ConformanceFinding.CONSTRAINT_REQUIRED] = (blank & kept, "is empty, but must have a value")
        if limits.unique:
            duplicated = column.is_duplicated() & ~blank
            failures[ConformanceFinding.CONSTRAINT_UNIQUE] = (duplicated & kept, "repeats a value that must be unique")
        numeric = column.dtype.is_numeric()
        if numeric and limits.minimum is not None:
            failures[ConformanceFinding.CONSTRAINT_MINIMUM] = (
                (column < limits.minimum).fill_null(False) & kept,
                f"is below {limits.minimum}",
            )
        if numeric and limits.maximum is not None:
            failures[ConformanceFinding.CONSTRAINT_MAXIMUM] = (
                (column > limits.maximum).fill_null(False) & kept,
                f"is above {limits.maximum}",
            )
        if field.dtype == self.TEXT:
            lengths = column.cast(pl.String).str.len_chars()
            if limits.minLength is not None:
                failures[ConformanceFinding.CONSTRAINT_MIN_LENGTH] = (
                    (lengths < limits.minLength).fill_null(False) & kept,
                    f"has fewer than {limits.minLength} characters",
                )
            if limits.maxLength is not None:
                failures[ConformanceFinding.CONSTRAINT_MAX_LENGTH] = (
                    (lengths > limits.maxLength).fill_null(False) & kept,
                    f"has more than {limits.maxLength} characters",
                )
        for code, (failed, says) in failures.items():
            count = int(failed.sum())
            if count:
                first = rows.filter(failed).min()
                self.errors.append(
                    FindingModel(
                        code=code.value,
                        kind=FindingKind.ERROR,
                        message=(
                            f"Field `{field.name}`: {count} cell{'s' if count != 1 else ''}, first at {self.where(first)}, each of which {says}. Change the "
                            "constraint, or decide what to do with these cells."
                        ),
                        rows=[first],
                        field=field.name,
                        count=count,
                        setting=f"constraints of `{field.name}`",
                    )
                )

    def warn_unlisted(self, *, field: FieldModel, column: pl.Series, rows: pl.Series) -> None:
        """Warn where a field with categories contains values, or a list's items, that are none of them. A blank is no
        value."""
        listed = field.dtype == FieldType.LIST.value
        if not field.constraints.category or (field.dtype in FieldFamilies.NOT_READ and not listed):
            return
        if listed:
            flat = pl.DataFrame({self.row_key.ROW: rows, self.reading.CELL: column}).explode(self.reading.CELL)
            rows, column = flat[self.row_key.ROW], flat[self.reading.CELL]
        values = column.drop_nulls().unique()
        texts, _ = self.as_cells(values)
        unlisted = values.filter(~texts.is_in(self.terms(field).implode()) & ~self.reading.is_blank(texts))
        if unlisted.is_empty():
            return
        failed = column.is_in(unlisted.implode()).fill_null(False)
        count = int(failed.sum())
        self.warn(
            code=ConformanceFinding.VALUE_UNLISTED.value,
            field=field.name,
            says=f"{count} unlisted value{'s' if count != 1 else ''}",
            count=count,
            first=rows.filter(failed).min(),
        )

    def terms(self, field: FieldModel) -> pl.Series:
        """What a cell, or a list's item, contains for each of a field's categories and its default, as text: the term
        as `CATEGORISE` writes it, coerced to the field's type."""
        listed = field.dtype == FieldType.LIST.value
        dtype = (field.itemType or self.TEXT) if listed else field.dtype
        limits = field.constraints
        written = [
            TermListParser().written(field=field, category=category)
            for category in [*limits.category, *([limits.default] if limits.default else [])]
            # A field that writes codes cannot be assigned a term that has none
            if field.termValue != TermValue.CODE or category.code is not None
        ]
        terms, _ = self.as_cells(pl.Series([self.as_item(t) for t in written] if listed else written, dtype=pl.Object))
        if dtype == self.TEXT:
            return terms
        read = self.reading.column(cells=terms, dtype=dtype, policy=None if listed else field.policy)
        return self.as_cells(read[self.reading.VALUE])[0]

    def conflict(self, *, source: FieldModel, destination: FieldModel) -> None:
        """A source field declared as one type and mapped to another that cannot hold it, found with no cell read."""
        declared, wanted = source.dtype, destination.dtype
        if (
            declared in (self.TEXT, *FieldFamilies.NOT_READ)
            or wanted in (self.TEXT, *FieldFamilies.NOT_READ)
            or declared.lower() == wanted.lower()
        ):
            return
        if {declared, wanted} <= FieldFamilies.DATES or {declared, wanted} <= self.NUMBERS_OR_BOOLEAN:
            return
        self.conflicted.add(destination.name)
        self.errors.append(
            FindingModel(
                code=ConformanceFinding.TYPE_CONFLICT.value,
                kind=FindingKind.ERROR,
                message=(
                    f"Source field `{source.name}` is `{declared}`, and the crosswalk maps it to `{destination.name}`, "
                    f"which is `{wanted}`. Change one of the two types."
                ),
                field=source.name,
                setting=f"type of `{source.name}`",
            )
        )

    def report(self, *, path: str, mime: MimeType) -> ReportModel:
        """Everything a run found, errors first."""
        return ReportModel(path=path, mime=mime, place=self.place, findings=self.found())
