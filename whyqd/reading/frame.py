# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import math
from typing import ClassVar

import pandas as pd
import polars as pl
from pyarrow import ArrowException

from whyqd.dtypes import FieldType
from whyqd.models import PolicyModel
from whyqd.reading.reading import ReadingParser


class FrameParser:
    """What crosses between the actions' pandas frames and Polars, until the actions are written in Polars: the frame
    into the actions and back, a conformed table as the pandas callers have it, and a pandas column read as a type.

    Examples:
      ```python
      frame = FrameParser()
      df = frame.from_actions(df=actions(frame.to_actions(df=df, fields=fields)))
      frame.values(column=df["amount"], dtype="number", policy=policy)
      ```
    """

    TEXT: ClassVar[str] = FieldType.STRING.value
    PANDAS: ClassVar[dict[str, str]] = {
        FieldType.NUMBER.value: "Float64",
        FieldType.INTEGER.value: "Int64",
        FieldType.BOOLEAN.value: "boolean",
        FieldType.STRING.value: "string",
    }

    def __init__(self) -> None:
        self.reading = ReadingParser()

    def cells(self, column: pd.Series) -> pl.Series:
        """A pandas column's values as text cells, null where missing."""
        texts = [None if pd.isna(value) else str(value) for value in column.astype(object).tolist()]
        return pl.Series(self.reading.CELL, texts, dtype=pl.String)

    def without_blanks(self, *, column: pd.Series) -> pd.Series:
        """A text column with each blank cell, empty or only whitespace, as an empty one: a blank is never a value."""
        return column.where(~self.reading.is_blank(self.cells(column)).to_numpy(), None)

    def is_usable_as(self, column: pd.Series, dtype: str) -> bool:
        """Whether an action can use a column's values as they are, as a number or a date."""
        kind = str(column.dtype).lower()
        if dtype == FieldType.NUMBER.value:
            return kind in ("float64", "int64")
        return dtype == FieldType.DATE.value and "datetime64" in kind

    def values(self, *, column: pd.Series, dtype: str, policy: PolicyModel | None = None) -> pd.Series:
        """A column an action reads as `dtype`: as it is if already typed, or read by its field's declaration, with a
        cell that cannot be read left empty, since the transform has already recorded its refusal."""
        if self.is_usable_as(column, dtype):
            if dtype == FieldType.NUMBER.value:
                return pd.Series(column.to_numpy(dtype="float64", na_value=float("nan")), index=column.index)
            return column
        read = self.reading.column(cells=self.cells(column), dtype=dtype, policy=policy)
        if dtype == FieldType.NUMBER.value:
            return pd.Series(read[self.reading.VALUE].to_list(), index=column.index, dtype="Float64").astype("float64")
        return pd.Series(pd.to_datetime(read[self.reading.VALUE].to_list(), errors="coerce"), index=column.index)

    def pandas(self, value: pl.Series, dtype: str, index: pd.Index) -> pd.Series:
        """A read column for the pandas frame."""
        if nullable := self.PANDAS.get(dtype):
            return pd.Series(value.to_list(), dtype=nullable if value.dtype != pl.Decimal else object, index=index)
        return pd.Series(value.to_pandas().to_numpy(), index=index)

    def strings(self, cells: pl.Series, index: pd.Index) -> pd.Series:
        """A column kept as text for the pandas frame, null where empty."""
        return (
            cells.to_pandas()
            .astype(self.PANDAS[self.TEXT])
            .set_axis(index)
            .astype(object)
            .where(cells.is_not_null().to_numpy(), None)
        )

    def to_actions(self, *, df: pl.DataFrame, fields: dict[str, str | None]) -> pd.DataFrame:
        """The Polars frame as the actions take it: each field read as a type in its pandas form; text as text with
        nulls; a list or a column of mixed types as Python objects; every other column as it converts."""
        index = pd.RangeIndex(df.height)
        columns = {}
        for name in df.columns:
            column = df[name]
            if fields.get(name) is not None:
                columns[name] = self.pandas(column, fields[name], index)
            elif column.dtype == pl.String:
                columns[name] = self.strings(column, index)
            elif isinstance(column.dtype, (pl.List, pl.Object)):
                columns[name] = pd.Series(column.to_list(), index=index, dtype=object)
            else:
                columns[name] = column.to_pandas().set_axis(index)
        return pd.DataFrame(columns, index=index)

    def from_actions(self, *, df: pd.DataFrame) -> pl.DataFrame:
        """What the actions built, as Polars: a column Polars cannot hold as one type, such as a list mixing text and
        numbers, kept as Python objects, its nulls as `None`, so it reads as it did."""
        columns = []
        for name in df.columns:
            try:
                columns.append(pl.from_pandas(df[name]).alias(str(name)))
            except (pl.exceptions.PolarsError, ValueError, TypeError, ArrowException):
                columns.append(
                    pl.Series(str(name), [self.plain(value) for value in df[name].tolist()], dtype=pl.Object)
                )
        return pl.DataFrame(columns)

    def plain(self, value):
        """A value with pandas' nulls as `None`, inside a list too."""
        if isinstance(value, list):
            return [self.plain(item) for item in value]
        if value is pd.NA or value is pd.NaT or (isinstance(value, float) and math.isnan(value)):
            return None
        return value

    def to_output(self, *, df: pl.DataFrame, fields: dict[str, str]) -> pd.DataFrame:
        """A conformed table as pandas, each field in the form its type has always had there, an array's items as
        lists."""
        index = pd.RangeIndex(df.height)
        columns = {
            name: (
                pd.Series(df[name].to_list(), index=index, dtype=object)
                if isinstance(df[name].dtype, (pl.List, pl.Object))
                else self.pandas(df[name], dtype, index)
            )
            for name, dtype in fields.items()
        }
        return pd.DataFrame(columns, index=index)
