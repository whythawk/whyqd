# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import unicodedata
from typing import ClassVar, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, field_validator

from whyqd.config.names import NameTables
from whyqd.config.patterns import PolarsPatterns
from whyqd.dtypes import CellType, FieldFamilies, FieldType, SerialDate
from whyqd.reading.pattern import PatternParser


class NumberFormatModel(BaseModel):
    """How a number is written: its decimal mark, its grouping mark, and its pattern.

    It is the number format of a CSV on the Web derived datatype
    ([Metadata Vocabulary for Tabular Data, section 5.11.2](https://www.w3.org/TR/tabular-metadata/#derived-datatypes)).
    """

    decimalChar: Optional[str] = Field(None, description="The decimal mark, such as `.` or `,`.")
    groupChar: Optional[str] = Field(None, description="The grouping mark, such as `,` in `1,000`.")
    pattern: Optional[str] = Field(
        None,
        description=(
            "A number pattern using the specified marks, such as `#,##0.00`. Its commas specify the group sizes, "
            "so `#,##,##0` is lakh grouping."
        ),
    )
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class RulesModel(BaseModel):
    """The rules of a policy that CSV on the Web has no way to specify.

    Specify only what you know of the source data. A rule with a name whyqd does not recognise is an error.
    """

    NUMBER: ClassVar[frozenset[str]] = frozenset(
        {"currency", "marks", "negative", "percent", "perMille", "exponent", "nonFinite"}
    )
    UNWHOLE: ClassVar[frozenset[str]] = frozenset({"percent", "perMille", "nonFinite"})
    TEMPORAL: ClassVar[frozenset[str]] = frozenset(
        {"yearStart", "language", "monthNames", "dayPeriods", "zone", "serial"}
    )
    PATTERNED: ClassVar[frozenset[str]] = frozenset({"alternateFormats"})
    MONTHS: ClassVar[int] = 12
    DAY_PERIODS: ClassVar[int] = 2
    NUMBER_PLACE: ClassVar[str] = "x"
    NORMAL: ClassVar[str] = "NFKC"

    currency: list[str] = Field(
        [],
        description=(
            "The currency marks a number may have, such as `£`, `CHF`, or `¬£`. By default, any mark in "
            "Unicode's currency category, or `¬£`, is accepted with a warning. If any is specified, every other "
            "is invalid."
        ),
    )
    marks: list[str] = Field(
        [], description="Other marks a number may have, such as `#`, which have no meaning and are ignored."
    )
    negative: list[str] = Field(
        [],
        description=(
            "Forms of a negative number other than a leading `-`, with `x` for the number: `(x)`, `x-`, or `x "
            "CR`. By default, `(x)` and `x-` are accepted with a warning. If any is specified, every other is "
            "invalid, and never coerced to a positive number."
        ),
    )
    percent: Optional[str] = Field(
        None,
        description="The percent mark, such as `٪`. `5%` is coerced to 0.05, with a warning if no mark is specified.",
    )
    perMille: Optional[str] = Field(None, description="The per mille mark, such as `‰`. `5‰` is coerced to 0.005.")
    exponent: Optional[bool] = Field(
        None,
        description=(
            "Whether a number may have an exponent, such as `1E3`. By default, it is accepted with a warning. If "
            "`false`, it is invalid, so that a reference such as `12E4` is not coerced to a number."
        ),
    )
    nonFinite: bool = Field(False, description="Whether `NaN`, `INF`, and `-INF` are coerced to numbers.")
    alternateFormats: list[str] = Field(
        [],
        description=(
            "Further date patterns or boolean pairs, if no cell could match two: `yyyy-MM-dd` beside "
            "`dd/MM/yyyy`, or `Yes|No` beside `Y|N`."
        ),
    )
    yearStart: Optional[int] = Field(
        None,
        ge=1000,
        le=9999,
        description="The first of the 100 years a `yy` pattern may mean: with `1950`, `49` is 2049 and `50` is 1950.",
    )
    language: Optional[str] = Field(
        None,
        description=(
            "The language of month and weekday names, by its tag, such as `de`. Any spelling and any case are accepted."
        ),
    )
    monthNames: list[Union[str, list[str]]] = Field(
        [],
        description=(
            "Twelve entries from January, each a name or a list of names, accepted as well as any of `language`'s."
        ),
    )
    dayPeriods: list[Union[str, list[str]]] = Field(
        [],
        description="Two entries, morning first, each a name or a list, accepted as well as `AM`, `PM`, and `language`'s.",
    )
    zone: Optional[str] = Field(
        None,
        description="The IANA time zone of a datetime that has no offset, such as `Europe/London`.",
    )
    serial: Optional[SerialDate] = Field(
        None,
        description=(
            "Coerce a bare number to a date, as a serial number in Excel's `excel-1900` or `excel-1904` system, "
            "or as `unix` seconds, as well as any patterns: `45295` is 2024-01-04 under `excel-1900`. By "
            "default, a bare number is coerced by `excel-1900`, with a warning."
        ),
    )
    cellFormats: dict[CellType, str] = Field(
        {},
        description=(
            "For a date, time, or period field, the pattern by which a workbook's stored date cells (`d`) are "
            "coerced, if it differs from their text's: `{'d': 'yyyy-dd-MM'}` for a column of date cells whose "
            "day and month Excel swapped."
        ),
    )
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    @staticmethod
    def spellings(entry: str | list[str]) -> list[str]:
        """Return an entry of `monthNames` or `dayPeriods` as a list of spellings."""
        return [entry] if isinstance(entry, str) else entry

    @classmethod
    def normalised(cls, text: str) -> str:
        """Return text without bidirectional marks, and in Unicode's NFKC form.

        A cell's text is changed in the same way before it is coerced, so a mark such as U+202F or `￥` matches its
        cell.
        """
        return unicodedata.normalize(
            cls.NORMAL, text.translate({ord(mark): None for mark in PolarsPatterns.BIDI_MARKS})
        )

    @classmethod
    def name_key(cls, name: str) -> str:
        """Return a name as it is compared with a cell's: normalised, in lower case, and without one closing `.`.

        `Jan.` and `jan` are one name, and `Jan..` is another.
        """
        return cls.normalised(name).lower().removesuffix(".")

    @field_validator("negative")
    @classmethod
    def holds_the_number(cls, v: list[str]) -> list[str]:
        """Raise an error for a negative form without exactly one `x`."""
        for form in v:
            if form.count(cls.NUMBER_PLACE) != 1:
                raise ValueError(
                    (
                        f"The negative form `{form}` does not have a single `x` for its number. Write it as `(x)` or `x CR`. "
                        "[whyqd:policy-negative-form]"
                    )
                )
        return v

    @field_validator("language")
    @classmethod
    def known_language(cls, v: Optional[str]) -> Optional[str]:
        """Raise an error for a language whose names whyqd does not have."""
        if v is not None and NameTables.language(v) is None:
            raise ValueError(
                (
                    f"whyqd has no names for `{v}`. Specify a tag such as `de`, or `rules.monthNames`. "
                    "[whyqd:policy-names]"
                )
            )
        return v

    @field_validator("monthNames", "dayPeriods")
    @classmethod
    def one_for_each(cls, v: list, info) -> list:
        """Raise an error for too few or too many entries, or a name in two of them."""
        wanted = cls.MONTHS if info.field_name == "monthNames" else cls.DAY_PERIODS
        spelled = [cls.name_key(name) for entry in v for name in cls.spellings(entry)]
        if v and (len(v) != wanted or len(spelled) != len(set(spelled))):
            raise ValueError(
                f"`rules.{info.field_name}` needs {wanted} entries, in order, with no name in two of them. "
                "[whyqd:policy-names]"
            )
        return v

    @field_validator("zone")
    @classmethod
    def known_zone(cls, v: Optional[str]) -> Optional[str]:
        """Raise an error for a zone that is not in the IANA time zone database."""
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        try:
            if v is not None:
                ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError, OSError) as error:
            raise ValueError(
                f"`{v}` is not an IANA time zone. Specify one such as `Europe/London`. [whyqd:policy-zone]"
            ) from error
        return v


class PolicyModel(BaseModel):
    """The rules by which a field's text is coerced to its type.

    `base` and `format` are those of a CSV on the Web derived datatype
    ([Metadata Vocabulary for Tabular Data, section 5.11.2](https://www.w3.org/TR/tabular-metadata/#derived-datatypes)),
    and `rules` are whyqd's own.

    Write a date pattern as Excel, Python's `strptime`, or [UAX 35](
    https://www.unicode.org/reports/tr35/tr35-dates.html#Date_Field_Symbol_Table) does. It is saved in UAX 35's form,
    which CSV on the Web uses, so `dd/mm/yyyy` is saved as `dd/MM/yyyy`.

    A source field without a policy stays text.

    Examples:
      ```python
      {"format": {"decimalChar": ",", "groupChar": "."}, "rules": {"currency": ["€"], "negative": ["x-"]}}
      {"format": "dd/mm/yy", "rules": {"yearStart": 1950}}
      {"format": "d MMMM yyyy", "rules": {"language": "de"}}
      {"format": "Y|N", "rules": {"alternateFormats": ["Yes|No"]}}
      ```
    """

    EXACT: ClassVar[str] = "decimal"
    PAIR: ClassVar[str] = "|"
    # What a 1.x `usdate` stated: month first, with any of its separators
    USDATE: ClassVar[dict] = {"format": "MM/dd/yyyy", "rules": {"alternateFormats": ["MM-dd-yyyy", "MM.dd.yyyy"]}}
    PATTERN: ClassVar[PatternParser] = PatternParser()

    base: Optional[str] = Field(
        None,
        description="The datatype to which the text is coerced: the field's type, or `decimal` for an exact number.",
    )
    format: Optional[Union[str, NumberFormatModel]] = Field(
        None,
        description="How the text is written: a number's format; a boolean's `true|false` pair, such as `Y|N`; or a "
        "date's pattern, such as `dd.MM.yyyy`.",
    )
    rules: Optional[RulesModel] = Field(None, description="whyqd's own rules for coercion, beyond `base` and `format`.")
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    def declared_rules(self) -> RulesModel:
        """Return the policy's `rules`, or an empty set if it has none."""
        return self.rules or RulesModel()

    def declared_patterns(self) -> list[str]:
        """Return a date's patterns or a boolean's pairs: `format`, then `rules.alternateFormats`."""
        return [self.format] * isinstance(self.format, str) + self.declared_rules().alternateFormats

    def is_temporal(self, dtype: str) -> bool:
        """Return whether a field of type `dtype` is coerced by a date or time pattern."""
        return not (
            dtype in FieldFamilies.NUMBERS or dtype == FieldType.BOOLEAN.value or dtype in FieldFamilies.NO_POLICY
        )

    def check(self, *, name: str, dtype: str) -> None:
        """Validate the policy against a field's type. Run `standardise` first, as date patterns are checked in its form.

        Parameters:
          name: The field's name, for the error.
          dtype: The field's type.

        Raises:
          ValueError: If any part of the policy does not fit the type.
        """
        rules = self.declared_rules()
        declared = rules.model_fields_set
        number, boolean = dtype in FieldFamilies.NUMBERS, dtype == FieldType.BOOLEAN.value
        temporal = self.is_temporal(dtype)
        exact = number and self.base == self.EXACT and dtype == FieldType.NUMBER.value
        unfit = [f"`base` {self.base}"] if self.base not in (None, dtype) and not exact else []
        if dtype in FieldFamilies.NO_POLICY and (self.format is not None or declared):
            unfit.append("`format` or `rules`")
        if isinstance(self.format, NumberFormatModel) != number and self.format is not None:
            unfit.append(f"`format` {self.format}")
        unfit += [f"`rules.{rule}`" for rule in declared & RulesModel.NUMBER if not number]
        unfit += [f"`rules.{rule}`" for rule in declared & RulesModel.UNWHOLE if dtype == FieldType.INTEGER.value]
        unfit += [f"`rules.{rule}`" for rule in declared & RulesModel.TEMPORAL if not temporal]
        unfit += [f"`rules.{rule}`" for rule in declared & RulesModel.PATTERNED if number]
        if "zone" in declared and dtype != FieldType.DATETIME.value:
            unfit.append("`rules.zone`")
        if "serial" in declared and dtype in FieldFamilies.QUANTITIES:
            unfit.append("`rules.serial`")
        if "cellFormats" in declared and (not temporal or dtype == FieldType.DURATION.value):
            unfit.append("`rules.cellFormats`")
        elif "cellFormats" in declared:
            unfit += [
                f"`rules.cellFormats` for `{tag.value}` cells" for tag in rules.cellFormats if tag != CellType.DATE
            ]
        patterns = self.declared_patterns()
        if boolean:
            unfit += [f"`{pair}`, not one `true|false` pair" for pair in patterns if pair.count(self.PAIR) != 1]
        if unfit:
            raise ValueError(
                (
                    f"Field `{name}` is `{dtype}`, so its policy cannot contain {', '.join(unfit)}. Change the field's "
                    "type or remove them. [whyqd:policy-conflict]"
                )
            )
        if temporal:
            self.check_patterns(name=name, dtype=dtype, patterns=patterns, rules=rules)

    def standardise(self, *, dtype: str) -> None:
        """Change each date pattern to UAX 35's form, if a field of type `dtype` is coerced by one."""
        if not self.is_temporal(dtype):
            return
        pattern, rules = self.PATTERN, self.declared_rules()
        if isinstance(self.format, str):
            self.format = pattern.standard_pattern(self.format, dtype)
        if rules.alternateFormats:
            rules.alternateFormats = [pattern.standard_pattern(typed, dtype) for typed in rules.alternateFormats]
        if rules.cellFormats:
            rules.cellFormats = {tag: pattern.standard_pattern(p, dtype) for tag, p in rules.cellFormats.items()}

    def check_patterns(self, *, name: str, dtype: str, patterns: list[str], rules: RulesModel) -> None:
        """Validate a field's date patterns, each alone and against the others.

        Raises:
          ValueError: If a pattern contains a part its type cannot use, or lacks one it needs; if it needs a rule that
            is not specified; or if one cell could match two patterns with different meanings.
        """
        grammar = self.PATTERN
        fields = [{text for is_field, text in grammar.parts(pattern) if is_field} for pattern in patterns]
        for pattern, held in zip(patterns, fields, strict=True):
            needed = grammar.NEEDED.get(dtype, frozenset())
            letters = {
                field[0].replace(grammar.HOUR_12, grammar.HOUR).replace(grammar.QUARTER, grammar.MONTH)
                for field in held
            }
            if (
                held - grammar.READABLE[dtype]
                or not needed <= letters
                or (dtype == FieldType.DURATION.value and not held)
            ):
                raise ValueError(
                    (
                        f"Field `{name}` is `{dtype}`, and its pattern `{pattern}` contains a part it cannot use, or lacks "
                        f"one it needs ({', '.join(sorted(needed)) or 'any'}). Correct the pattern, or specify the field as "
                        "`string`. [whyqd:policy-pattern]"
                    )
                )
        every = set().union(*fields) if fields else set()
        if (PatternParser.SHORT_YEAR in every) != (rules.yearStart is not None):
            raise ValueError(
                (
                    f"Field `{name}` needs `rules.yearStart` with a `yy` pattern, and only then: `yy` does not specify "
                    "the century. Specify both, or neither. [whyqd:policy-year-start]"
                )
            )
        if (
            every & grammar.NAME_FIELDS
            and not rules.language
            and not (rules.monthNames and grammar.WEEKDAY not in str(every))
        ):
            raise ValueError(
                (
                    f"Field `{name}` has names in its pattern, so it needs `rules.language`, such as `de`, to specify "
                    "their language. [whyqd:policy-names]"
                )
            )
        for index, first in enumerate(patterns):
            for second in patterns[index + 1 :]:
                if grammar.two_readings(first, second):
                    raise ValueError(
                        (
                            f"Field `{name}`: a cell could match both `{first}` and `{second}`, with different meanings. Specify "
                            "only the one the file uses. [whyqd:policy-two-readings]"
                        )
                    )
