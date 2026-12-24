# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Literal, Optional, Union
from pydantic import BaseModel, ConfigDict, Field

from whyqd.config.settings import settings
from whyqd.dtypes import EncodingMethod


class DialectModel(BaseModel):
    """How a file is written: its delimiter, quoting, header, and encoding.

    The names and defaults are those of CSV on the Web
    ([Metadata Vocabulary for Tabular Data, section 5.9](https://www.w3.org/TR/tabular-metadata/#dialect-descriptions)),
    with one exception: whyqd leaves the spaces around a cell's text, as `trim` is `False` by default. whyqd adds
    `encodingMethod`, `rowsPerRecord`, `sheet`, and, for a PDF, `cells`, `pages`, and `columns`.
    """

    encoding: str = Field(
        settings.ENCODING_DEFAULT, description="The file's encoding, as the WHATWG Encoding Standard names it."
    )
    encodingMethod: Optional[EncodingMethod] = Field(None, description="How the encoding was determined.")
    delimiter: str = Field(",", description="The character between cells.")
    quoteChar: Optional[str] = Field('"', description="The character that quotes a cell; `null` for none.")
    doubleQuote: bool = Field(True, description="A quote inside a quoted cell is doubled; if false, escaped by `\\`.")
    skipRows: int = Field(0, ge=0, description="Rows before the header, or before the data where there is no header.")
    headerRowCount: int = Field(1, ge=0, description="Header rows; `0` if the file has none.")
    skipBlankRows: bool = Field(False, description="Leave out blank rows. By default a blank row is a row.")
    trim: Union[bool, Literal["start", "end"]] = Field(False, description="Strip whitespace around each cell.")
    rowsPerRecord: Optional[list[int]] = Field(
        None,
        description=(
            "The fields in each row of one record, header included, if a record spans several rows: `[47, 1]` is "
            "47 fields on the first row and 1 on the next. Absent if a record is one row."
        ),
    )
    sheet: Optional[str] = Field(None, description="The spreadsheet's sheet, if the file has several.")
    cells: Optional[Literal["lines", "text"]] = Field(
        None,
        description=(
            "How a PDF's cells are found: by its ruled lines (`lines`), or by the position of its text (`text`). "
            "By default, `lines` if its ruled lines form a table, else `text`."
        ),
    )
    pages: Optional[str] = Field(
        None,
        description="The PDF pages that contain the table, counted from 1: `5-7`, or `1,3,5-7`. Absent for every page.",
    )
    columns: Optional[list[float]] = Field(
        None,
        description=(
            "The left edge of each of a PDF table's columns, in points from the page's left, if its cells are "
            "found by `text` and the words do not show the columns."
        ),
    )
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)
