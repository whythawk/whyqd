# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

from whyqd.dtypes import Place


class SpanModel(BaseModel):
    """A run of rows, both ends included, as a spreadsheet writes one: `5:268`."""

    first: int = Field(..., ge=0, description="The first row of the run.")
    last: int = Field(..., ge=0, description="The last row of the run.")

    def __str__(self) -> str:
        return f"{self.first}:{self.last}"


class LettersModel(BaseModel):
    """A run of columns by their letters, both ends included: `A:BL`."""

    first: str = Field(..., description="The first column's letters.")
    last: str = Field(..., description="The last column's letters.")

    def __str__(self) -> str:
        return f"{self.first}:{self.last}"


class DataStructureModel(BaseModel):
    """What can be addressed in a file, or in one sheet of a workbook, to compare with another application showing the
    same file. Computed when asked, never stored on a definition."""

    name: str = Field(..., description="The data source's name.")
    sheet: Optional[str] = Field(None, description="The sheet, in a workbook.")
    place: Place = Field(..., description="What the file's rows count: a text file's `line`, a sheet's `row`.")
    header: Optional[SpanModel] = Field(
        None, description="The header's row numbers, as the file numbers them, from 1; absent if it has none."
    )
    rows: Optional[SpanModel] = Field(
        None, description="The table's row numbers, as the file numbers them, from 1; absent if it has no rows."
    )
    index: Optional[SpanModel] = Field(
        None,
        description="The row indexes of the same rows, as a crosswalk action uses them, from 0; absent if it has no rows.",
    )
    letters: Optional[LettersModel] = Field(None, description="The columns' letters, as a spreadsheet shows them.")
    columns: list[str] = Field([], description="Each column's name, in table order.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)


class ShownRowModel(BaseModel):
    """One row of a table, with both its numbers."""

    rows: SpanModel = Field(..., description="Its row number in the file, from 1: one, or several for one record.")
    index: int = Field(..., ge=0, description="Its row index in a crosswalk action, from 0.")
    cells: list[Optional[str]] = Field(..., description="Each cell's text, `null` where empty.")


class ShownModel(BaseModel):
    """Rows of a data source, as whyqd reads them. Computed when asked, never stored on a definition."""

    name: str = Field(..., description="The data source's name.")
    place: Place = Field(..., description="What the file's rows count: a text file's `line`, a sheet's `row`.")
    letters: list[str] = Field(..., description="Each column's letters, as a spreadsheet shows them.")
    columns: list[str] = Field(..., description="Each column's name, beside its letters.")
    rows: list[ShownRowModel] = Field([], description="The rows requested, in the order requested.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)
