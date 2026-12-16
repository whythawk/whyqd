# SPDX-License-Identifier: BSD-3-Clause
from enum import Enum, nonmember
from typing import ClassVar


class FieldType(str, Enum):
    """A field's type, as a schema declares it. What each holds: `describe`."""

    STRING = "string"
    NUMBER = "number"
    INTEGER = "integer"
    BOOLEAN = "boolean"
    LIST = "list"
    TIME = "time"
    DURATION = "duration"
    USDATE = "usdate"
    DATE = "date"
    DATETIME = "datetime"
    MONTH = "month"
    QUARTER = "quarter"
    YEAR = "year"
    ANY = "any"

    DESCRIPTIONS = nonmember(
        {
            STRING: "Any text-based string.",
            NUMBER: "Any number-based value, including integers and floats.",
            INTEGER: "Any integer-based value.",
            BOOLEAN: "A boolean [true, false] value. Can set category constraints to fix term used.",
            LIST: "An ordered list of values of one type, its `itemType`; text by default.",
            TIME: "A time of day, in ISO 8601 format, hh:mm:ss.",
            DURATION: "A length of time, as ISO 8601 days, hours, minutes, and seconds, such as PT25M. Years and months are invalid, having no fixed length.",
            USDATE: "A 1.x type, coerced as a `date` whose patterns have the month first, with any separator.",
            DATE: "Any date without a time, written as ISO 8601, YYYY-MM-DD; a specified pattern accepts other forms.",
            DATETIME: (
                "Any date with a time, written as ISO 8601. A cell's own offset is used; `rules.zone` specifies the "
                "zone of a cell with none; with neither, the time has no zone."
            ),
            MONTH: "Any month, as month end frequency, formatted as YYYY-MM",
            QUARTER: "Any quarter, as quarter end frequency, formatted as YYYY-MM.",
            YEAR: "Any year, as year end frequency, formatted as YYYY.",
            ANY: "Any valid JSON data.",
        }
    )

    @property
    def describe(self) -> str:
        """What a field of this type holds."""
        return self.DESCRIPTIONS[self.value]


class FieldFamilies:
    """Field types grouped by how they read, each rule asking one question of one set."""

    NUMBERS: ClassVar[frozenset[str]] = frozenset({FieldType.NUMBER.value, FieldType.INTEGER.value})
    # Read as a date, any of which can hold another's
    DATES: ClassVar[frozenset[str]] = frozenset(
        {
            FieldType.DATE.value,
            FieldType.DATETIME.value,
            FieldType.USDATE.value,
            FieldType.MONTH.value,
            FieldType.QUARTER.value,
            FieldType.YEAR.value,
        }
    )
    PERIODS: ClassVar[frozenset[str]] = frozenset(
        {FieldType.MONTH.value, FieldType.QUARTER.value, FieldType.YEAR.value}
    )
    # A length of time, or a time of day, each read from hours, minutes, and seconds
    QUANTITIES: ClassVar[frozenset[str]] = frozenset({FieldType.TIME.value, FieldType.DURATION.value})
    # A time of day is no date, and a year's own number is a year, so neither reads a bare number as a serial undeclared
    NO_SERIAL: ClassVar[frozenset[str]] = frozenset({FieldType.TIME.value, FieldType.YEAR.value})
    # A reading policy has nothing to declare for these
    NO_POLICY: ClassVar[frozenset[str]] = frozenset({FieldType.STRING.value, FieldType.LIST.value, FieldType.ANY.value})
    # Never read cell by cell, being structures rather than values
    NOT_READ: ClassVar[frozenset[str]] = frozenset({FieldType.LIST.value, FieldType.ANY.value})
    # Coerced to a value that is not text, so how a workbook stores it loses nothing that the text had
    CONVERTED: ClassVar[frozenset[str]] = frozenset(dtype.value for dtype in FieldType) - NO_POLICY
    # What a list's items may be, the item types Table Schema v2 allows a `list`
    ITEMS: ClassVar[frozenset[str]] = frozenset(
        {
            FieldType.STRING.value,
            FieldType.INTEGER.value,
            FieldType.NUMBER.value,
            FieldType.BOOLEAN.value,
            FieldType.DATE.value,
            FieldType.DATETIME.value,
            FieldType.TIME.value,
        }
    )
    # 1.x's name for a list, which a current definition may not use: Table Schema's `array` is a JSON array
    ARRAY: ClassVar[str] = "array"
