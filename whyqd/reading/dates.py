# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from datetime import datetime, timedelta
from typing import ClassVar, NamedTuple

import polars as pl

from whyqd.config.names import NameTables
from whyqd.config.settings import settings
from whyqd.dtypes import CellType, FieldFamilies, FieldType, ReadingWarning, RefusalReason, SerialDate
from whyqd.models import PolicyModel, RulesModel
from whyqd.reading.pattern import PatternParser
from whyqd.reading.reader import BaseReadingParser


class Zoned(NamedTuple):
    """A datetime column read in its zone: the values, whether each fell in an hour the clocks repeated, and whether
    each states neither an offset nor a zone to read it in."""

    value: pl.Series
    repeated: pl.Series
    no_zone: pl.Series


class DateParser(BaseReadingParser):
    """Read a date, time, datetime, month, quarter, or year field's cells by its declared patterns, or with none its
    canonical form."""

    # A type's canonical patterns, which also read a stored cell's rendering, as `CellType.describe` states it
    CANONICAL: ClassVar[dict[str, list[str]]] = {
        FieldType.DATE: ["yyyy-MM-dd"],
        FieldType.TIME: ["HH:mm:ss", "HH:mm:ss.S", "HH:mm"],
        FieldType.DATETIME: [
            "yyyy-MM-dd'T'HH:mm:ss",
            "yyyy-MM-dd'T'HH:mm:ss.S",
            "yyyy-MM-dd'T'HH:mm",
            "yyyy-MM-dd HH:mm:ss",
            "yyyy-MM-dd HH:mm:ss.S",
            "yyyy-MM-dd HH:mm",
        ],
        FieldType.MONTH: ["yyyy-MM"],
        FieldType.QUARTER: ["yyyy-MM"],
        FieldType.YEAR: [PatternParser.FULL_YEAR],
    }
    # A period names no day, and a year no month, so its date is first read at the period's start
    DEFAULTS: ClassVar[dict[str, str]] = {PatternParser.MONTH: "1", PatternParser.DAY: "1"}
    QUARTER_MONTHS: ClassVar[int] = 3
    HALF_DAY: ClassVar[int] = 12
    NO_HOUR: ClassVar[str] = "99"
    EPOCH_1900: ClassVar[datetime] = datetime(1899, 12, 30)
    EPOCH_1900_EARLY: ClassVar[datetime] = datetime(1899, 12, 31)
    EPOCH_1904: ClassVar[datetime] = datetime(1904, 1, 1)
    EPOCH_UNIX: ClassVar[datetime] = datetime(1970, 1, 1)
    PHANTOM_LEAP_DAY: ClassVar[int] = 60
    LAST_SERIAL_1900: ClassVar[int] = 2_958_465
    LAST_SERIAL_1904: ClassVar[int] = 2_957_003
    MILLISECONDS_A_DAY: ClassVar[int] = 86_400_000
    EARLY_YEAR: ClassVar[int] = 1000
    UTC: ClassVar[str] = "UTC"
    STORED_DATETIME_MIDNIGHT: ClassVar[str] = "yyyy-MM-dd"
    # Each type's text for Polars to check, once the declared rules have read a cell: never Polars' own `%y` or `%b`,
    # which take a fixed century and the machine's month names
    ISO: ClassVar[dict[str, tuple[str, str, str]]] = {
        FieldType.DATE: ("{}-{}-{}", "yMd", "%Y-%m-%d"),
        FieldType.TIME: ("{}:{}:{}.{}", "HmsS", "%H:%M:%S%.f"),
        FieldType.DATETIME: ("{}-{}-{} {}:{}:{}.{}", "yMdHmsS", "%Y-%m-%d %H:%M:%S%.f"),
    }
    YEAR_WIDTH: ClassVar[int] = 4
    FIELD_WIDTH: ClassVar[int] = 2
    ISO_WIDTHS: ClassVar[dict[str, int]] = {PatternParser.ANY_YEAR: YEAR_WIDTH, PatternParser.FRACTION: 1}
    CENTURY: ClassVar[int] = 100
    TIME_UNIT: ClassVar[str] = "us"
    MINUTES_AN_HOUR: ClassVar[int] = 60
    # A temporal reading's own columns: two patterns reading a cell differently, a cell naming a real date or time,
    # and a cell with no offset beside those with one
    TWICE: ClassVar[str] = "twice"
    NAMED: ClassVar[str] = "named"
    NO_ZONE: ClassVar[str] = "no_zone"
    # The day periods read in every language, with whether each is the afternoon
    DAY_PERIODS: ClassVar[dict[str, bool]] = {"am": False, "a.m.": False, "pm": True, "p.m.": True}
    meanings: ClassVar[dict[str, set[int]] | None] = None

    def __init__(self) -> None:
        super().__init__()
        self.pattern = PatternParser()

    def pattern_regex(
        self, pattern: str, rules: RulesModel, *, quantities: bool = False, tail: bool = False
    ) -> tuple[str, list[str]]:
        """A declared pattern as a regular expression capturing each field, and those fields in order. A number's width
        says nothing of its meaning, so `dd` reads `1`, unless digits run together, as in `yyyyMMdd`. On a duration the
        first field is a quantity of any length: `H:mm` reads `100:30`. With `tail`, a date's cell may also hold a
        time."""
        p, regex, fields = self.patterns, [], []
        written = self.pattern.parts(RulesModel.normalised(pattern))
        for index, (is_field, text) in enumerate(written):
            if not is_field:
                regex.append(p.literal(text))
                continue
            beside = [written[i][0] for i in (index - 1, index + 1) if 0 <= i < len(written)]
            if text in self.pattern.MONTH_NAMES:
                captured = p.names(list(self.month_names(rules)))
            elif text[0] == self.pattern.WEEKDAY:
                captured = p.names(self.weekday_names(rules))
            elif text == self.pattern.PERIOD:
                captured = p.names(list(self.day_period_names(rules)))
            elif (quantities and not fields) or text == self.pattern.FRACTION:
                captured = p.DIGIT_RUN
            elif any(beside):
                short = text == self.pattern.SHORT_YEAR
                captured = p.digits(self.YEAR_WIDTH if text[0] == self.pattern.ANY_YEAR and not short else len(text))
            else:
                captured = p.digits(*self.pattern.WIDTHS[text])
            regex.append(p.captured(captured))
            fields.append(text)
        return p.whole_cell("".join(regex) + (p.TIME_TAIL if tail else "")), fields

    def name_keys(self, cells: pl.Series) -> pl.Series:
        """Each cell's name as `RulesModel.name_key` writes a declared one, the cells having had their fixed steps."""
        return cells.str.to_lowercase().str.replace(self.patterns.TRAILING_DOT, "")

    def month_names(self, rules: RulesModel) -> dict[str, str]:
        """Every spelling a field reads for a month, with the month's number."""
        table = NameTables.language(rules.language) if rules.language else None
        names = {}
        for index, entries in enumerate(table[NameTables.MONTHS] if table else []):
            names |= {RulesModel.name_key(entry): f"{index + 1:02d}" for entry in entries}
        for index, entry in enumerate(rules.monthNames):
            names |= {RulesModel.name_key(name): f"{index + 1:02d}" for name in RulesModel.spellings(entry)}
        return names

    @classmethod
    def month_meanings(cls) -> dict[str, set[int]]:
        """Every month name in every language whyqd holds, keyed as `RulesModel.name_key` keys a declared one, with each
        month it means: `listopad` is October in Croatian and November in Czech."""
        if cls.meanings is None:
            cls.meanings = {}
            for entry in NameTables.languages().values():
                for month, names in enumerate(entry[NameTables.MONTHS], 1):
                    for name in names:
                        cls.meanings.setdefault(RulesModel.name_key(name), set()).add(month)
        return cls.meanings

    def weekday_names(self, rules: RulesModel) -> list[str]:
        """Every spelling of a weekday in the field's language, keyed as a cell's is; a weekday is read past."""
        return [RulesModel.name_key(name) for name in NameTables.language(rules.language)["weekdays"]]

    def period_key(self, name: str) -> str:
        """A declared day period as a cell's may be compared with it: without case, dots, or spaces, so `p. m.` is
        `pm`. `period_keys` is the same rule for a column of cells."""
        return "".join(char for char in RulesModel.normalised(name).lower() if char != "." and not char.isspace())

    def period_keys(self, cells: pl.Series) -> pl.Series:
        """Each cell's day period as `period_key` writes a declared one, the cells having had their fixed steps."""
        return cells.str.to_lowercase().str.replace_all(self.patterns.DOT_OR_SPACE, "")

    def day_period_names(self, rules: RulesModel) -> dict[str, bool]:
        """Every spelling a field reads for a day period, with whether it is the afternoon: `AM` and `PM` always."""
        table = NameTables.language(rules.language) if rules.language else None
        spelled = dict(self.DAY_PERIODS)
        for afternoon, key in ((False, "morning"), (True, "afternoon")):
            spelled |= {RulesModel.normalised(name).lower(): afternoon for name in (table[key] if table else [])}
        for afternoon, entry in zip((False, True), rules.dayPeriods, strict=False):
            spelled |= {RulesModel.normalised(name).lower(): afternoon for name in RulesModel.spellings(entry)}
        return spelled | {self.period_key(name): afternoon for name, afternoon in spelled.items()}

    def pattern_value(
        self, *, text: pl.Series, pattern: str, rules: RulesModel, dtype: str, tail: bool = False
    ) -> tuple[pl.Series, pl.Series]:
        """Whether each cell fits `pattern`, and its value, null for a cell that fits and names no such date."""
        regex, fields = self.pattern_regex(pattern, rules, tail=tail)
        found = text.str.extract_groups(regex).struct.unnest()
        parts = {}
        for index, field in enumerate(fields):
            column = found[str(index + 1)].alias(self.CELL)
            if field in self.pattern.MONTH_NAMES:
                keys = self.name_keys(column)
                column = keys.replace_strict(self.month_names(rules), default=None, return_dtype=pl.String)
            if field == self.pattern.SHORT_YEAR:
                column = (rules.yearStart + ((column.cast(pl.Int64) - rules.yearStart) % self.CENTURY)).cast(pl.String)
            parts[field[0]] = column
        grammar = self.pattern
        if grammar.QUARTER in parts:
            months = parts[grammar.QUARTER].cast(pl.Int64) * self.QUARTER_MONTHS - (self.QUARTER_MONTHS - 1)
            parts[grammar.MONTH] = months.cast(pl.String)
        if grammar.HOUR_12 in parts:
            hours = parts[grammar.HOUR_12]
            parts[grammar.HOUR] = self.twenty_four_hour(hours=hours, periods=parts[grammar.PERIOD], rules=rules)
        written, letters, form = self.ISO[dtype]
        frame = pl.DataFrame(
            {
                letter: parts.get(letter, pl.repeat(self.DEFAULTS.get(letter, "0"), text.len(), eager=True))
                for letter in letters
            }
        )
        columns = [pl.col(letter).str.zfill(self.ISO_WIDTHS.get(letter, self.FIELD_WIDTH)) for letter in letters]
        joined = frame.select(pl.format(written, *columns).alias(self.CELL))[self.CELL]
        if dtype == FieldType.DATE.value:
            value = joined.str.to_date(form, strict=False)
        elif dtype == FieldType.TIME.value:
            value = joined.str.to_time(form, strict=False)
        else:
            value = joined.str.to_datetime(form, strict=False, time_unit=self.TIME_UNIT)
        return found["1"].is_not_null().alias(self.CELL), value.alias(self.CELL)

    def twenty_four_hour(self, *, hours: pl.Series, periods: pl.Series, rules: RulesModel) -> pl.Series:
        """A 12-hour clock's hour and day period as a 24-hour hour; one outside 1 to 12 reads as no such time."""
        hour = hours.cast(pl.Int64)
        keys = self.period_keys(periods)
        afternoon = keys.replace_strict(self.day_period_names(rules), default=False, return_dtype=pl.Boolean)
        written = (hour % self.HALF_DAY + afternoon.cast(pl.Int64) * self.HALF_DAY).cast(pl.String)
        valid = ((hour >= 1) & (hour <= self.HALF_DAY)).fill_null(False)
        return written.zip_with(valid, pl.repeat(self.NO_HOUR, hours.len(), eager=True))

    def period_end(self, value: pl.Series, dtype: str) -> pl.Series:
        """A month, quarter, or year as the date it ends on, as its `FieldType` states."""
        if dtype == FieldType.MONTH.value:
            return value.dt.month_end()
        every = {FieldType.QUARTER.value: "1q", FieldType.YEAR.value: "1y"}[dtype]
        return value.dt.truncate(every).dt.offset_by(every).dt.offset_by("-1d")

    def read_temporal(self, *, dtype: str, cells: pl.Series, types: pl.Series, policy: PolicyModel) -> pl.DataFrame:
        """A date, time, datetime, or period by its declared patterns, or with none its canonical form. A stored date
        cell is already a value, so it reads by its rendering, or by the pattern `rules.cellFormats` gives that
        rendering. A period reads as the date it ends on. A datetime's own offset is read wherever a cell has one, and
        `rules.zone` states the zone of a clock that has none. What is read with something worth checking warns."""
        rules = policy.declared_rules()
        declared = [self.pattern.standard_pattern(pattern, dtype) for pattern in policy.declared_patterns()]
        text, mixed = self.prepared(cells)
        offsets = None
        if dtype == FieldType.DATETIME.value:
            text, offsets = self.offsets(text, zone=rules.zone)
        period = dtype in FieldFamilies.PERIODS
        parsed = FieldType.DATE.value if period else dtype
        read = self.patterns_read(text=text, patterns=declared or self.CANONICAL[dtype], rules=rules, dtype=parsed)
        warned = {}
        if dtype == FieldType.DATE.value and not declared:
            read, warned = self.undeclared_dates(text=text, read=read, rules=rules)
        is_stored = types == CellType.DATE.value
        if is_stored.any():
            rendered = self.stored_read(text=text, rules=rules, dtype=dtype, parsed=parsed)
            read = tuple(one.zip_with(is_stored, other) for one, other in zip(rendered, read, strict=True))
            warned = {code: flag & ~is_stored for code, flag in warned.items()}
        fits, twice, value = read
        serial_time = pl.repeat(False, cells.len(), eager=True)
        # A pattern of digits alone, as `yyyyMMdd`, already says what a bare number is
        digits_only = any(all(is_field for is_field, _ in self.pattern.parts(pattern)) for pattern in declared)
        if rules.serial or not (dtype in FieldFamilies.NO_SERIAL or digits_only):
            system = SerialDate(rules.serial or SerialDate.EXCEL_1900)
            fits, value, serial_time, types, serial = self.serials(
                text=text, types=types, fits=fits, value=value, system=system
            )
            if not rules.serial:
                warned[ReadingWarning.SERIAL] = serial
        no_zone = pl.repeat(False, cells.len(), eager=True)
        if dtype in (FieldType.DATE.value, FieldType.DATETIME.value) or period:
            warned[ReadingWarning.YEAR_BELOW_1000] = (value.dt.year() < self.EARLY_YEAR).fill_null(False)
        if dtype == FieldType.DATE.value:
            at_end = text.str.extract(self.patterns.TIME_AT_END, 1)
            warned[ReadingWarning.TIME_DROPPED] = (
                at_end.str.contains(self.patterns.NOT_ZERO).fill_null(False) | serial_time
            )
        if period:
            value = self.period_end(value, dtype).alias(self.CELL)
        if offsets is not None:
            zoned = self.zoned(value=value, offsets=offsets, zone=rules.zone)
            value, warned[ReadingWarning.REPEATED_HOUR], no_zone = zoned.value, zoned.repeated, zoned.no_zone
        frame = self.temporal_frame(
            cells=cells,
            types=types,
            mixed=mixed,
            fits=fits,
            twice=twice,
            named=value.is_not_null() | no_zone,
            no_zone=no_zone,
            warned=warned,
        )
        return self.outcome(frame, value)

    def undeclared_dates(
        self, *, text: pl.Series, read: tuple[pl.Series, pl.Series, pl.Series], rules: RulesModel
    ) -> tuple[tuple[pl.Series, pl.Series, pl.Series], dict[ReadingWarning, pl.Series]]:
        """Read, where a date field declares no pattern, each cell with one reading the canonical form did not: day and
        month as numbers in either order with one separator used twice, `yyyyMMdd`, or a day, a month's name, and a
        year. Two orders reading different days, or a name meaning different months, fit twice. A name reads by
        `rules.language` or `rules.monthNames` where declared, and otherwise wherever it means one month in every
        language whyqd holds."""
        p = self.patterns
        fits, twice, value = read
        order = text.str.extract_groups(p.DATE_ORDER).struct.unnest()
        same = (order["separator"] == order["again"]).fill_null(False)
        day_first = self.iso_date(year=order["year"], month=order["second"], day=order["first"])
        month_first = self.iso_date(year=order["year"], month=order["first"], day=order["second"])
        two_days = (day_first != month_first).fill_null(False)
        ordered = day_first.fill_null(month_first)
        run = text.str.extract_groups(p.DATE_RUN).struct.unnest()
        joined = self.iso_date(year=run["year"], month=run["month"], day=run["day"])
        spaced = text.str.replace_all(p.COMMA, " ", literal=True)
        day_name = spaced.str.extract_groups(p.DAY_NAME).struct.unnest()
        name_day = spaced.str.extract_groups(p.NAME_DAY).struct.unnest()
        first = day_name["day"].is_not_null()
        name = self.name_keys(day_name["name"].zip_with(first, name_day["name"]))
        day = day_name["day"].zip_with(first, name_day["day"])
        year = day_name["year"].zip_with(first, name_day["year"])
        declared = rules.language or rules.monthNames
        meanings = (
            {key: {int(month)} for key, month in self.month_names(rules).items()} if declared else self.month_meanings()
        )
        present = name.drop_nulls().unique().to_list()
        months = {key: len(meanings.get(RulesModel.name_key(key), ())) for key in present}
        month = {
            key: str(next(iter(meanings[RulesModel.name_key(key)]))) for key, count in months.items() if count == 1
        }
        count = name.replace_strict(months, default=0, return_dtype=pl.Int64).fill_null(0)
        dated = self.iso_date(
            year=year, month=name.replace_strict(month, default=None, return_dtype=pl.String), day=day
        )
        shapes = (
            (order["first"].is_not_null() & same, two_days, ordered, ReadingWarning.DATE_ORDER),
            (run["year"].is_not_null(), None, joined, ReadingWarning.DATE_ORDER),
            (count > 0, count > 1, dated, ReadingWarning.MONTH_NAME),
        )
        nothing = pl.repeat(False, text.len(), eager=True)
        warned = {ReadingWarning.DATE_ORDER: nothing, ReadingWarning.MONTH_NAME: nothing}
        for matched, ambiguous, read_as, code in shapes:
            new = matched.fill_null(False) & ~fits
            if ambiguous is not None:
                twice = twice | (new & ambiguous)
            value = read_as.alias(self.CELL).zip_with(new, value)
            warned[code] = warned[code] | new
            fits = fits | new
        if declared:
            warned.pop(ReadingWarning.MONTH_NAME)
        return (fits, twice, value), warned

    def iso_date(self, *, year: pl.Series, month: pl.Series, day: pl.Series) -> pl.Series:
        """A date from its year, month, and day as text, null where no such day exists."""
        written, _, form = self.ISO[FieldType.DATE]
        grammar = self.pattern
        frame = pl.DataFrame({grammar.ANY_YEAR: year, grammar.MONTH: month, grammar.DAY: day})
        width = self.FIELD_WIDTH
        columns = [
            pl.col(grammar.ANY_YEAR),
            pl.col(grammar.MONTH).str.zfill(width),
            pl.col(grammar.DAY).str.zfill(width),
        ]
        joined = frame.select(pl.format(written, *columns).alias(self.CELL))[self.CELL]
        return joined.str.to_date(form, strict=False)

    def serial_date(self, serial: str, system: SerialDate) -> datetime | None:
        """A date serial as a moment, or `None` for a serial its system has no date for. Excel's 1900 system counts a
        29 February 1900 that never happened, so serials after it are a day ahead of the calendar."""
        days = float(serial)
        whole = int(days)
        if system == SerialDate.UNIX:
            return self.EPOCH_UNIX + timedelta(seconds=days)
        if system == SerialDate.EXCEL_1904:
            epoch, last = self.EPOCH_1904, self.LAST_SERIAL_1904
        elif whole in (0, self.PHANTOM_LEAP_DAY):
            return None
        else:
            epoch, last = (
                (self.EPOCH_1900 if whole > self.PHANTOM_LEAP_DAY else self.EPOCH_1900_EARLY),
                self.LAST_SERIAL_1900,
            )
        if whole > last:
            return None
        return epoch + timedelta(days=whole, milliseconds=round((days - whole) * self.MILLISECONDS_A_DAY))

    def serials(
        self, *, text: pl.Series, types: pl.Series, fits: pl.Series, value: pl.Series, system: SerialDate
    ) -> tuple[pl.Series, pl.Series, pl.Series, pl.Series]:
        """Read each cell no pattern fitted that is a bare number as a serial, whether text or a stored number. Returns
        what fits, the values, whether a serial held a time, the cell types, a serial then being read, and which cells
        were serials."""
        readable = types.is_in([CellType.STRING.value, CellType.NUMBER.value])
        shape = self.patterns.UNIX_SERIAL if system == SerialDate.UNIX else self.patterns.SERIAL
        serial = (text.str.contains(shape).fill_null(False) & ~fits & readable).alias(self.CELL)
        if not serial.any():
            return fits, value, pl.repeat(False, text.len(), eager=True), types, serial
        moments = {cell: self.serial_date(cell, system) for cell in text.filter(serial).unique().to_list()}
        read = [moments.get(cell) for cell in text.to_list()]
        held_time = [moment is not None and (moment.hour or moment.minute or moment.second) for moment in read]
        written = pl.Series(self.CELL, read, dtype=pl.Datetime(self.TIME_UNIT)).cast(value.dtype)
        tags = pl.repeat(CellType.STRING.value, text.len(), eager=True).zip_with(serial, types)
        held = pl.Series(self.CELL, [bool(held) for held in held_time], dtype=pl.Boolean) & serial
        return fits | serial, written.zip_with(serial, value), held, tags, serial

    def offsets(self, text: pl.Series, *, zone: str | None) -> tuple[pl.Series, pl.Series | None]:
        """Each datetime cell's text without its offset, and the offsets, where any cell states one or a zone is
        declared, so the column is read in a zone."""
        found = text.str.extract_groups(self.patterns.OFFSET).struct.unnest()
        stated = found["offset"].alias(self.CELL)
        text = found["clock"].alias(self.CELL).zip_with(stated.is_not_null(), text)
        return text, stated if stated.is_not_null().any() or zone else None

    def stored_read(
        self, *, text: pl.Series, rules: RulesModel, dtype: str, parsed: str
    ) -> tuple[pl.Series, pl.Series, pl.Series]:
        """Each stored date cell's rendering read, by the pattern `rules.cellFormats` gives it, or with none by what the
        rendering may be for `dtype`, as `patterns_read` returns it."""
        stored = rules.cellFormats.get(CellType.DATE)
        patterns = [self.pattern.standard_pattern(stored, dtype)] if stored else self.stored_patterns(dtype)
        return self.patterns_read(text=text, patterns=patterns, rules=rules, dtype=parsed)

    def zoned(self, *, value: pl.Series, offsets: pl.Series, zone: str | None) -> Zoned:
        """A datetime in its zone or, with none declared, UTC, from each cell's own offset or its declared clock, with
        whether the clocks repeated each time, read as the earlier, and whether a cell has neither offset nor zone."""
        target = zone or self.UTC
        stated = offsets.is_not_null()
        unchanged = pl.repeat(False, value.len(), eager=True)
        minutes = {cell: self.offset_minutes(cell) for cell in offsets.drop_nulls().unique().to_list()}
        shift = pl.Series(self.CELL, [minutes.get(o, 0) for o in offsets.to_list()], dtype=pl.Int64)
        minute = self.pattern.MICROSECONDS[self.pattern.MINUTE]
        utc = value.dt.replace_time_zone(self.UTC) - shift.cast(pl.Duration(self.TIME_UNIT)) * minute
        from_offset = utc.dt.convert_time_zone(target).alias(self.CELL)
        if zone is None:
            nothing = pl.repeat(None, value.len(), eager=True, dtype=from_offset.dtype).alias(self.CELL)
            return Zoned(from_offset.zip_with(stated, nothing), unchanged, ~stated & value.is_not_null())
        earlier = value.dt.replace_time_zone(target, ambiguous="earliest", non_existent="null").alias(self.CELL)
        later = value.dt.replace_time_zone(target, ambiguous="latest", non_existent="null").alias(self.CELL)
        repeated = (~stated & (earlier != later)).fill_null(False)
        return Zoned(from_offset.zip_with(stated, earlier), repeated, unchanged)

    def offset_minutes(self, offset: str) -> int:
        """A cell's offset from UTC, in minutes: `Z`, `+01`, `+0100`, or `-05:30`."""
        if offset == settings.UTC_DESIGNATOR:
            return 0
        digits = offset[1:].replace(":", "")
        minutes = int(digits[:2]) * self.MINUTES_AN_HOUR + int(digits[2:] or 0)
        return -minutes if offset[0] == "-" else minutes

    def temporal_frame(
        self,
        *,
        cells: pl.Series,
        types: pl.Series,
        mixed: pl.Series,
        fits: pl.Series,
        twice: pl.Series,
        named: pl.Series,
        no_zone: pl.Series | None = None,
        warned: dict[ReadingWarning, pl.Series] | None = None,
    ) -> pl.DataFrame:
        """A date's, time's, or duration's working frame: what each cell is and how it fitted, a column for each
        warning, and the reason a cell is refused."""
        length = cells.len()
        frame = pl.DataFrame(
            {
                self.BLANK: self.is_blank(cells),
                self.TYPE: types,
                self.FORM: cells.str.contains(self.patterns.NUMBER_FORM).fill_null(False),
                self.MIXED: mixed,
                self.FITS: fits,
                self.TWICE: twice,
                self.NAMED: named,
                self.NO_ZONE: pl.repeat(False, length, eager=True) if no_zone is None else no_zone,
                **{code.value: flag.fill_null(False) for code, flag in (warned or {}).items()},
            }
        )
        return frame.with_columns(self.temporal_reason())

    def stored_patterns(self, dtype: str) -> list[str]:
        """What a stored date cell's rendering may be, for a type: a datetime at midnight renders as a date, and a
        period is whichever date the cell holds."""
        if dtype in FieldFamilies.PERIODS:
            return [self.STORED_DATETIME_MIDNIGHT]
        canonical = self.CANONICAL[dtype]
        return [*canonical, self.STORED_DATETIME_MIDNIGHT] if dtype == FieldType.DATETIME.value else canonical

    def patterns_read(
        self, *, text: pl.Series, patterns: list[str], rules: RulesModel, dtype: str
    ) -> tuple[pl.Series, pl.Series, pl.Series]:
        """Whether each cell fits any pattern, whether two read it differently, and its value by the first that fits."""
        fits, twice, value = None, None, None
        for pattern in patterns:
            written = self.pattern_dtype(pattern, dtype)
            tail = dtype == FieldType.DATE.value
            fit, read = self.pattern_value(text=text, pattern=pattern, rules=rules, dtype=written, tail=tail)
            read = read if written == dtype else read.cast(pl.Datetime(self.TIME_UNIT)).alias(self.CELL)
            if fits is None:
                fits, twice, value = fit, pl.repeat(False, text.len(), eager=True).alias(self.CELL), read
                continue
            twice = twice | (fits & fit & (value != read).fill_null(False))
            value = value.zip_with(fits, read)
            fits = fits | fit
        return fits, twice, value

    def pattern_dtype(self, pattern: str, dtype: str) -> str:
        """The type a pattern alone can state: a datetime's stored midnight states only a date."""
        return (
            FieldType.DATE.value
            if pattern == self.STORED_DATETIME_MIDNIGHT and dtype != FieldType.DATE.value
            else dtype
        )

    def temporal_reason(self) -> pl.Expr:
        """Why a date, time, or duration cell is refused, the first of these that holds."""
        refusals = (
            (pl.col(self.TYPE) == CellType.ERROR.value, RefusalReason.ERROR_CELL),
            (~pl.col(self.TYPE).is_in([CellType.STRING.value, CellType.DATE.value]), RefusalReason.NOT_IN_FORMAT),
            (pl.col(self.BLANK), None),
            (pl.col(self.FORM), RefusalReason.NUMBER_FORM),
            (pl.col(self.MIXED), RefusalReason.MIXED_DIGITS),
            (~pl.col(self.FITS), RefusalReason.NOT_IN_FORMAT),
            (pl.col(self.TWICE), RefusalReason.TWO_READINGS),
            (pl.col(self.NO_ZONE), RefusalReason.NO_ZONE),
            (~pl.col(self.NAMED), RefusalReason.IMPOSSIBLE_DATE),
        )
        return self.refusal(refusals)
