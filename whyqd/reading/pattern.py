# SPDX-License-Identifier: BSD-3-Clause
from typing import ClassVar

from whyqd.config.patterns import PythonPatterns
from whyqd.config.settings import settings
from whyqd.dtypes import FieldFamilies, FieldType


class PatternParser:
    """A date, time, or duration pattern as Unicode's [UAX 35](https://unicode.org/reports/tr35/tr35-dates.html#Date_Field_Symbol_Table)
    writes it, which CSV on the Web reads, however it was typed: Excel's spelling and `strptime`'s are translated.

    A policy's pattern is translated when it is declared, and a stored cell's format when it is read, so both read by
    one grammar. Pure Python, so a definition loads without the engine.

    Examples:
      ```python
      PatternParser().standard_pattern("DD/MM/YYYY", "date")   # "dd/MM/yyyy"
      ```
    """

    ANY_YEAR: ClassVar[str] = "y"
    SHORT_YEAR: ClassVar[str] = "yy"
    FULL_YEAR: ClassVar[str] = "yyyy"
    QUARTER: ClassVar[str] = "Q"
    MONTH: ClassVar[str] = "M"
    DAY: ClassVar[str] = "d"
    WEEKDAY: ClassVar[str] = "E"
    SHORT_WEEKDAY: ClassVar[str] = "EEE"
    LONG_WEEKDAY: ClassVar[str] = "EEEE"
    PERIOD: ClassVar[str] = "a"
    HOUR: ClassVar[str] = "H"
    HOUR_12: ClassVar[str] = "h"
    MINUTE: ClassVar[str] = "m"
    SECOND: ClassVar[str] = "s"
    FRACTION: ClassVar[str] = "S"
    # Excel's letters for a field, either case meaning the same
    EXCEL_HOUR: ClassVar[str] = "hH"
    EXCEL_SECOND: ClassVar[str] = "sS"
    EXCEL_PERIOD: ClassVar[str] = "aA"
    # How long each time field's unit is: the units a duration's ISO 8601 form holds, in the order it is written
    MICROSECONDS: ClassVar[dict[str, int]] = {
        DAY: 86_400_000_000,
        HOUR: 3_600_000_000,
        MINUTE: 60_000_000,
        SECOND: 1_000_000,
    }
    YEAR_FIELDS: ClassVar[frozenset[str]] = frozenset({ANY_YEAR, SHORT_YEAR, FULL_YEAR})
    MONTH_NAMES: ClassVar[frozenset[str]] = frozenset({"MMM", "MMMM"})
    MONTH_FIELDS: ClassVar[frozenset[str]] = frozenset({MONTH, "MM"}) | MONTH_NAMES
    WEEKDAY_FIELDS: ClassVar[frozenset[str]] = frozenset({WEEKDAY, SHORT_WEEKDAY, LONG_WEEKDAY})
    NAME_FIELDS: ClassVar[frozenset[str]] = MONTH_NAMES | WEEKDAY_FIELDS
    DATE_FIELDS: ClassVar[frozenset[str]] = YEAR_FIELDS | MONTH_FIELDS | {DAY, "dd"} | WEEKDAY_FIELDS
    TIME_FIELDS: ClassVar[frozenset[str]] = frozenset(
        {HOUR, "HH", HOUR_12, "hh", PERIOD, MINUTE, "mm", SECOND, "ss", FRACTION}
    )
    READABLE: ClassVar[dict[str, frozenset[str]]] = {
        FieldType.DATE.value: DATE_FIELDS,
        FieldType.USDATE.value: DATE_FIELDS,
        FieldType.TIME.value: TIME_FIELDS,
        FieldType.DATETIME.value: DATE_FIELDS | TIME_FIELDS,
        FieldType.MONTH.value: YEAR_FIELDS | MONTH_FIELDS,
        FieldType.QUARTER.value: YEAR_FIELDS | MONTH_FIELDS | {QUARTER},
        FieldType.YEAR.value: YEAR_FIELDS,
        FieldType.DURATION.value: frozenset({DAY, "dd", HOUR, "HH", MINUTE, "mm", SECOND, "ss", FRACTION}),
    }
    NEEDED: ClassVar[dict[str, frozenset[str]]] = {
        FieldType.DATE.value: frozenset({ANY_YEAR, MONTH, DAY}),
        FieldType.USDATE.value: frozenset({ANY_YEAR, MONTH, DAY}),
        FieldType.TIME.value: frozenset({HOUR}),
        FieldType.DATETIME.value: frozenset({ANY_YEAR, MONTH, DAY, HOUR}),
        FieldType.MONTH.value: frozenset({ANY_YEAR, MONTH}),
        FieldType.QUARTER.value: frozenset({ANY_YEAR, MONTH}),
        FieldType.YEAR.value: frozenset({ANY_YEAR}),
    }
    # The widest a field may be: a year's digits have no limit
    UNBOUNDED: ClassVar[int] = 99
    # How many digits or characters a field reads, a number's width saying nothing of its meaning: `dd` reads `1`
    WIDTHS: ClassVar[dict[str, tuple[int, int]]] = {
        ANY_YEAR: (1, UNBOUNDED),
        FULL_YEAR: (4, UNBOUNDED),
        SHORT_YEAR: (2, 2),
        QUARTER: (1, 1),
        MONTH: (1, 2),
        "MM": (1, 2),
        DAY: (1, 2),
        "dd": (1, 2),
        HOUR: (1, 2),
        "HH": (1, 2),
        HOUR_12: (1, 2),
        "hh": (1, 2),
        MINUTE: (1, 2),
        "mm": (1, 2),
        SECOND: (1, 2),
        "ss": (1, 2),
    }
    # `strptime`'s directives, each with the UAX 35 field it means
    STRPTIME: ClassVar[dict[str, str]] = {
        "d": "dd",
        "e": DAY,
        "m": "MM",
        "Y": FULL_YEAR,
        "y": SHORT_YEAR,
        "H": "HH",
        "I": "hh",
        "M": "mm",
        "S": "ss",
        "f": FRACTION,
        "b": "MMM",
        "B": "MMMM",
        "a": SHORT_WEEKDAY,
        "A": LONG_WEEKDAY,
        "p": PERIOD,
        "z": "X",
    }
    OFFSET_FIELDS: ClassVar[frozenset[str]] = frozenset("XxZO")

    def __init__(self) -> None:
        self.patterns = PythonPatterns()

    def standard_pattern(self, typed: str, dtype: str) -> str:
        """A pattern as UAX 35 writes it, from Excel's or `strptime`'s spelling.

        A letter's case means nothing in Excel, so `DD` and `YYYY` read as day and year, as they were meant, and `m` is
        minutes beside an hour or a second and otherwise a month, by Excel's own rule. An offset is not part of a
        pattern, a datetime's cell reading one wherever it holds one.
        """
        p = self.patterns
        text = p.STRPTIME.sub(lambda match: self.STRPTIME.get(match.group(1), match.group()), typed)
        text = p.EXCEL_DROPPED.sub("", text)
        text = p.EXCEL_ELAPSED.sub(lambda match: match.group(1), text)
        text = p.EXCEL_DAY_PERIOD.sub(self.PERIOD, text)
        text = p.EXCEL_QUOTED.sub(lambda match: f"'{match.group(1)}'", text)
        text = p.EXCEL_ESCAPED.sub(lambda match: f"'{match.group(1)}'", text)
        text = p.EXCEL_FRACTION.sub(f".{self.FRACTION}", text)
        parts = self.parts(text)
        fields = [part for is_field, part in parts if is_field]
        twelve_hour = any(field[0] in self.EXCEL_PERIOD for field in fields)
        written = []
        for index, (is_field, part) in enumerate(parts):
            if not is_field:
                dropped = part == settings.UTC_DESIGNATOR and dtype == FieldType.DATETIME.value
                written.append("" if dropped else f"'{part}'" if any(c.isalpha() for c in part) else part)
                continue
            before = next((f for is_f, f in reversed(parts[:index]) if is_f), "")
            after = next((f for is_f, f in parts[index + 1 :] if is_f), "")
            written.append(self.standard_field(part, dtype, before, after, twelve_hour))
        return "".join(written).rstrip()

    def standard_field(self, field: str, dtype: str, before: str, after: str, twelve_hour: bool) -> str:
        """One field of a pattern as UAX 35 writes it, read beside the fields before and after it."""
        letter, length = field[0], len(field)
        if letter in "yY":
            for year in (self.SHORT_YEAR, self.FULL_YEAR):
                if length == len(year):
                    return year
            return self.ANY_YEAR
        if letter in "dD":
            return {3: self.SHORT_WEEKDAY, 4: self.LONG_WEEKDAY}.get(length, self.DAY * min(length, 2))
        if letter in "mM":
            if length > 2:
                return self.MONTH * length
            minutes = (
                before[:1] in tuple(self.EXCEL_HOUR)
                or after[:1] in tuple(self.EXCEL_SECOND)
                or (letter == self.MINUTE and dtype in FieldFamilies.QUANTITIES)
            )
            return (self.MINUTE if minutes else self.MONTH) * length
        if letter in self.EXCEL_HOUR:
            return (self.HOUR_12 if twelve_hour else self.HOUR) * min(length, 2)
        if letter in self.EXCEL_SECOND:
            return self.FRACTION if before[:1] in tuple(self.EXCEL_SECOND) else self.SECOND * min(length, 2)
        if letter in self.EXCEL_PERIOD:
            return self.PERIOD
        if letter in "qQ":
            return self.QUARTER
        if letter == "T":
            return "'T'"
        if letter in self.OFFSET_FIELDS and dtype == FieldType.DATETIME.value:
            return ""
        return field

    def parts(self, pattern: str) -> list[tuple[bool, str]]:
        """A date pattern's parts in order, each `(is_field, text)`; a quoted literal without its quotes."""
        found = []
        for match in self.patterns.PATTERN_PART.finditer(pattern):
            text = match.group()
            found.append((bool(match.group(1)), text[1:-1] if text.startswith("'") else text))
        return found

    def two_readings(self, first: str, second: str) -> bool:
        """Whether one cell could fit both patterns and read differently: the same literals, widths that meet, and a
        position that means something else. `d/M/yyyy` and `dd/MM/yyyy` read alike, and `MM/dd/yyyy` does not."""
        ones, others = self.parts(first), self.parts(second)
        if len(ones) != len(others):
            return False
        differs = False
        for (one_field, one), (other_field, other) in zip(ones, others, strict=True):
            if one_field != other_field or (not one_field and one != other):
                return False
            if one_field:
                low_one, high_one = self.WIDTHS.get(one, (1, self.UNBOUNDED))
                low_other, high_other = self.WIDTHS.get(other, (1, self.UNBOUNDED))
                if max(low_one, low_other) > min(high_one, high_other):
                    return False
                meaning = [field if field == self.SHORT_YEAR else field[0] for field in (one, other)]
                differs = differs or meaning[0] != meaning[1]
        return differs
