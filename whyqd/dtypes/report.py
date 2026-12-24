# SPDX-License-Identifier: BSD-3-Clause
from enum import Enum, StrEnum, nonmember


class FindingKind(str, Enum):
    """Whether a finding in a report is an error, a warning, or a fact."""

    ERROR = "error"
    FACT = "fact"
    WARNING = "warning"

    DESCRIPTIONS = nonmember(
        {
            ERROR: (
                "The file could not be opened as it is written, or something was lost in opening it. Its publisher may "
                "correct it, or a setting may resolve it."
            ),
            WARNING: "Something to check, which stops nothing.",
            FACT: (
                "Something the file contains, with no claim about what it means. What to do about it, if anything, "
                "is for the crosswalk."
            ),
        }
    )

    @property
    def describe(self) -> str:
        """What this value means."""
        return self.DESCRIPTIONS[self.value]


class ReadingKind(str, Enum):
    """The result of coercing a cell to its field's type."""

    VALUE = "value"
    BLANK = "blank"
    INVALID = "invalid"

    DESCRIPTIONS = nonmember(
        {
            VALUE: "The cell is valid for its field, and has this value.",
            BLANK: "The cell is empty or only whitespace, so it has no value.",
            INVALID: "The cell is invalid for its field, and is never coerced in another way.",
        }
    )

    @property
    def describe(self) -> str:
        """What this value means."""
        return self.DESCRIPTIONS[self.value]


class ReadingWarning(str, Enum):
    """Why whyqd warns about a cell that it coerced to its field's type.

    The cell is valid, but the field's policy does not specify something about it. For most, specify it to confirm it,
    and the warning stops.
    """

    CURRENCY = "currency-read"
    SIGN = "sign-read"
    PERCENT = "percent-read"
    MARKS = "marks-read"
    EXPONENT = "exponent-read"
    EXACT_DECIMAL = "exact-decimal"
    ROUNDED = "integer-rounded"
    SERIAL = "serial-read"
    MONTH_NAME = "month-name-read"
    DATE_ORDER = "date-order-read"
    YEAR_BELOW_1000 = "year-below-1000"
    TIME_DROPPED = "time-dropped"
    REPEATED_HOUR = "repeated-hour"
    BOOLEAN_AS_NUMBER = "boolean-as-number"
    NUMBER_AS_BOOLEAN = "number-as-boolean"

    DESCRIPTIONS = nonmember(
        {
            CURRENCY: "A currency mark was ignored, and the number preserved. Specify it in `rules.currency` to confirm it.",
            SIGN: (
                "A negative form such as `(x)` or `x-` was coerced to a negative number. Specify it in "
                "`rules.negative` to confirm it."
            ),
            PERCENT: "A percentage was coerced to a fraction, `5%` to 0.05. Specify `rules.percent` to confirm it.",
            MARKS: (
                "The cell itself determined which mark is the decimal: the last of two marks, a repeated mark being "
                "the group mark, or a lone mark without three digits after it. Specify `format` to confirm it."
            ),
            EXPONENT: (
                "A number with an exponent was coerced, `1e3` to 1000. Set `rules.exponent` to confirm it. A "
                "reference such as `12E4` belongs in a `string` field."
            ),
            EXACT_DECIMAL: (
                "The values have more digits than a `Float64` can store, so the column was coerced to exact "
                "decimals. Specify `base` as `decimal` to confirm it."
            ),
            ROUNDED: (
                "A fraction was rounded to an integer, half away from zero, `5.5` to 6. Use a `number` field to "
                "preserve it."
            ),
            SERIAL: (
                "A bare number was coerced to a date, as a serial number; text is coerced by Excel's 1900 system. "
                "Specify `rules.serial` to confirm it."
            ),
            MONTH_NAME: (
                "A month's name was coerced with no language specified, as it is the same month in every language "
                "whyqd has. Specify `rules.language` to confirm it."
            ),
            DATE_ORDER: (
                "The cell itself determined a date's order, as in `13/04/2024`, whose 13 can only be a day. Specify "
                "`format` to confirm it."
            ),
            YEAR_BELOW_1000: (
                "The cell was coerced to a year before 1000, which is more often a shortened year: `24` under `y` is "
                "the year 24. Specify a `yy` pattern with `rules.yearStart` for a shortened year."
            ),
            TIME_DROPPED: (
                "A date field's cell also has a time other than midnight, which was removed. Use a `datetime` field "
                "to preserve it."
            ),
            REPEATED_HOUR: "The clocks went back, so this time occurred twice, and it was coerced to the earlier.",
            BOOLEAN_AS_NUMBER: (
                "A boolean was coerced to a number, `true` to 1 and `false` to 0, where a boolean field maps to a "
                "number one or a workbook stores a boolean in a number field."
            ),
            NUMBER_AS_BOOLEAN: (
                "A number was coerced to a boolean, 1 to `true` and 0 to `false`, where a number field maps to a "
                "boolean one or a workbook stores a number in a boolean field; any other number is invalid."
            ),
        }
    )

    @property
    def describe(self) -> str:
        """What this value means."""
        return self.DESCRIPTIONS[self.value]


class InvalidReason(str, Enum):
    """Why a cell cannot be coerced to its field's type, and so is invalid."""

    NO_NUMBER = "no-number"
    TWO_NUMBERS = "two-numbers"
    NUMBER_FORM = "number-form-character"
    MIXED_DIGITS = "mixed-digits"
    UNDECLARED_CHARACTER = "undeclared-character"
    UNDECLARED_SIGN = "undeclared-sign"
    UNDECLARED_EXPONENT = "undeclared-exponent"
    UNDECLARED_NON_FINITE = "undeclared-non-finite"
    GROUPING = "grouping-mismatch"
    TOO_MANY_DIGITS = "too-many-digits"
    NOT_IN_FORMAT = "not-in-format"
    TWO_READINGS = "two-readings"
    NO_ZONE = "no-zone"
    IMPOSSIBLE_DATE = "impossible-date"
    ERROR_CELL = "error-cell"
    MISSING_SPACES = "missing-spaces"
    LIST_FORM = "list-form"

    DESCRIPTIONS = nonmember(
        {
            NO_NUMBER: "A number field's cell contains no number.",
            TWO_NUMBERS: "A number field's cell contains two numbers, for a crosswalk action to separate.",
            NUMBER_FORM: (
                "The cell contains a character such as `¹`, `①`, or `½`, which normalising would change to a digit "
                "of its number: `43.40¹` would become 43.401."
            ),
            MIXED_DIGITS: "The cell's digits are from more than one script, such as `٣4`.",
            UNDECLARED_CHARACTER: "Something beside the number that the field does not specify, such as `£` or `<`.",
            UNDECLARED_SIGN: "A negative form the field does not specify, which is never coerced to a positive number.",
            UNDECLARED_EXPONENT: "An exponent the field does not specify, so a reference such as `12E4` is not coerced to a number.",
            UNDECLARED_NON_FINITE: "`NaN` or `INF`, which the field does not specify.",
            GROUPING: "Group marks that do not match the specified group sizes, such as `1,23`.",
            TOO_MANY_DIGITS: "More digits than the type can store: 38 for an exact decimal, or 18 for an integer.",
            NOT_IN_FORMAT: (
                "The cell matches neither the specified format nor, if none is specified, any form with only one "
                "meaning."
            ),
            TWO_READINGS: (
                "The cell has two possible meanings: two specified patterns, or with none specified two orders, as "
                "`01/02/2024`, or a month's name meaning different months in different languages."
            ),
            NO_ZONE: "The cell has no offset, although other cells do, and the field specifies no zone.",
            IMPOSSIBLE_DATE: "The cell matches the pattern, but its date or time does not exist, such as 31 April.",
            ERROR_CELL: "A workbook's error cell, such as `#N/A`, which has no value of any type.",
            MISSING_SPACES: (
                "The cell differs from one of the schema's missing values only by the spaces around it, and a missing "
                "value matches a whole cell exactly."
            ),
            LIST_FORM: "A list field's text starts with `[`, but is not a list, such as `[small and retail]`.",
        }
    )

    @property
    def describe(self) -> str:
        """What this value means."""
        return self.DESCRIPTIONS[self.value]


class ConformanceFinding(str, Enum):
    """What a transform reports about a field, rather than about how one of its cells was coerced."""

    TYPE_CONFLICT = "type-conflict"
    CONSTRAINT_REQUIRED = "constraint-required"
    CONSTRAINT_UNIQUE = "constraint-unique"
    CONSTRAINT_MINIMUM = "constraint-minimum"
    CONSTRAINT_MAXIMUM = "constraint-maximum"
    CONSTRAINT_MIN_LENGTH = "constraint-min-length"
    CONSTRAINT_MAX_LENGTH = "constraint-max-length"
    STORED_AS_OTHER_TYPE = "stored-as-other-type"
    SEVERAL_CURRENCIES = "several-currencies"
    UNREAD_INVALID = "unread-invalid"
    TERM_DEPRECATED = "term-deprecated"
    DATES_SWAPPED = "dates-swapped"
    VALUE_UNLISTED = "value-unlisted"
    TERM_UNLISTED = "term-unlisted"

    DESCRIPTIONS = nonmember(
        {
            TYPE_CONFLICT: "A source field's type cannot be coerced to its destination's, found before any cell is read.",
            CONSTRAINT_REQUIRED: "A destination field requires a value, and these cells have none.",
            CONSTRAINT_UNIQUE: "A destination field's values must be unique, and these are repeated.",
            CONSTRAINT_MINIMUM: "These values are below the destination field's minimum.",
            CONSTRAINT_MAXIMUM: "These values are above the destination field's maximum.",
            CONSTRAINT_MIN_LENGTH: "These texts have fewer characters than the destination field allows.",
            CONSTRAINT_MAX_LENGTH: "These texts have more characters than the destination field allows.",
            STORED_AS_OTHER_TYPE: (
                "Cells used as text that a workbook stores as another type, which Excel may have converted when the "
                "file was opened, the original being lost."
            ),
            SEVERAL_CURRENCIES: "A number field's amounts are in more than one currency, which the numbers alone do not show.",
            UNREAD_INVALID: "A field's cells were invalid, but no action reads the field, so the transform continues.",
            TERM_DEPRECATED: (
                "An action assigns a term its field's term list has retired, which the version referenced still "
                "contains."
            ),
            DATES_SWAPPED: (
                "Each of a column's text dates has a day above 12, and none of its stored dates has. Excel divides a "
                "column so when it opens day-first dates as month-first, or month-first dates as day-first, exchanging "
                "the day and month of each date it stores."
            ),
            VALUE_UNLISTED: (
                "A destination field contains values that are none of its categories, copied there from the source."
            ),
            TERM_UNLISTED: (
                "A source field that `CATEGORISE` reads contains terms that its schema does not list, so no action can "
                "assign them."
            ),
        }
    )

    @property
    def describe(self) -> str:
        """What this value means."""
        return self.DESCRIPTIONS[self.value]


class Place(StrEnum):
    """What a report's row numbers count.

    - `line`: the lines of a text file.
    - `row`: the rows of a sheet.
    """

    # A `StrEnum`, so that a message prints `line`
    LINE = "line"
    ROW = "row"


class SettingSource(str, Enum):
    """Where the value of a setting came from, when a file was opened."""

    DECLARED = "declared"
    DEFAULT = "default"
    FILE = "file"

    DESCRIPTIONS = nonmember(
        {
            DECLARED: "You specified it.",
            DEFAULT: "You did not specify it, so it has its default, which is always the same.",
            FILE: (
                "Determined by the file's contents, by a rule that never depends on anything else, such as an "
                "encoding's."
            ),
        }
    )

    @property
    def describe(self) -> str:
        """What this value means."""
        return self.DESCRIPTIONS[self.value]
