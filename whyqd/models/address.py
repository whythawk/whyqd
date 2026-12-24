# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

from whyqd.dtypes import Place


class SpanModel(BaseModel):
    """A range of rows, the first and last included. It prints as a spreadsheet writes one: `5:268`."""

    first: int = Field(..., ge=0, description="The first row of the range.")
    last: int = Field(..., ge=0, description="The last row of the range.")

    def __str__(self) -> str:
        """Return the range as a spreadsheet writes it."""
        return f"{self.first}:{self.last}"


class LettersModel(BaseModel):
    """A range of columns by their letters, the first and last included. It prints as a spreadsheet writes one: `A:BL`."""

    first: str = Field(..., description="The first column's letters.")
    last: str = Field(..., description="The last column's letters.")

    def __str__(self) -> str:
        """Return the range as a spreadsheet writes it."""
        return f"{self.first}:{self.last}"


class DataStructureModel(BaseModel):
    """The structure of a file, or of one sheet: where its header, rows, and columns are.

    Compare it with what a spreadsheet or a text editor shows you of the same file. It is not saved in a definition.
    """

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
    """One row of a data source, with its row number in the file and its row index."""

    rows: SpanModel = Field(..., description="Its row number in the file, from 1: one, or several for one record.")
    index: int = Field(..., ge=0, description="Its row index in a crosswalk action, from 0.")
    cells: list[Optional[str]] = Field(..., description="Each cell's text, `null` where empty.")


class ShownModel(BaseModel):
    """The rows you ask to see of a data source, as whyqd opens them. They are not saved in a definition."""

    name: str = Field(..., description="The data source's name.")
    place: Place = Field(..., description="What the file's rows count: a text file's `line`, a sheet's `row`.")
    letters: list[str] = Field(..., description="Each column's letters, as a spreadsheet shows them.")
    columns: list[str] = Field(..., description="Each column's name, beside its letters.")
    rows: list[ShownRowModel] = Field([], description="The rows requested, in the order requested.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)
