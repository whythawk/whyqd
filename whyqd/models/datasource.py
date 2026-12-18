# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Annotated, Any, ClassVar, Dict, List, Optional
from pydantic import StringConstraints, field_validator, ConfigDict, BaseModel, Field, ValidationInfo, RootModel
import string

from whyqd.dtypes import MimeType
from whyqd.models.checksum import ChecksumModel
from whyqd.models.citation import CitationModel
from whyqd.models.column import ColumnModel
from whyqd.models.dialect import DialectModel
from whyqd.models.identifier import Identifier
from whyqd.models.text import Text


class DataSourceAttributeModel(RootModel):
    """The pandas settings a 1.x data source was read with, preserved so that its 1.x checksum can be validated.

    whyqd opens a file by its `dialect`, so opening a data source that has any of these is an error.
    """

    # https://docs.pydantic.dev/latest/concepts/models/#rootmodel-and-custom-root-types
    root: Dict[str, Any]

    @property
    def terms(self):
        """The settings, by name."""
        return self.root


class DataSourceModel(BaseModel):
    """The definition of one source: its path, format, dialect, columns, and checksums.

    A workbook has one data source for each sheet.
    """

    SHEET_JOIN: ClassVar[str] = "::"

    uuid: Identifier = Field(description="Automatically generated unique identity for the data source.")
    title: Optional[Text] = Field(None, description="A descriptive name for the data source.")
    description: Optional[Text] = Field(
        None,
        description="A complete description of the data source. Depending on how complex your work becomes, try and be as helpful as possible to 'future-you'. You'll thank yourself later.",
    )
    path: Annotated[str, StringConstraints(strip_whitespace=True)] = Field(
        ..., description="The path to the source data file, or its URL."
    )
    mime: MimeType = Field(..., description="The file's format.")
    header: Optional[int] = Field(
        0, description="A 1.x data source's header row, counted from 0, preserved to validate its 1.x checksum."
    )
    sheet_name: Optional[str] = Field(
        None, description="A 1.x data source's sheet. From 2.0, the sheet is the dialect's `sheet`."
    )
    names: Optional[List[str]] = Field(
        [],
        description="The columns' names, in order, if the source data have no header row, or to replace those in it.",
    )
    columns: List[ColumnModel] = Field(..., description="The source data's columns, in order.")
    preserve: Optional[List[str]] = Field(
        [],
        description=(
            "The columns that 1.x read as text, without guessing their types, preserved to validate its checksum. "
            "From 2.0, every value is opened as text."
        ),
    )
    key: Optional[List[str]] = Field(
        [], description="The columns by which to merge several data sources. whyqd does not yet use it."
    )
    dialect: Optional[DialectModel] = Field(None, description="How the file is written, so that it can be opened.")
    hidden: Optional[bool] = Field(
        None,
        description="The publisher hid this sheet of the workbook; it is opened like any other. Absent if visible.",
    )
    attributes: Optional[DataSourceAttributeModel] = Field(
        {},
        description="The pandas settings a 1.x data source was read with, such as `quoting`.",
    )
    checksums: List[ChecksumModel] = Field(
        ...,
        description=(
            "Checksums that validate the source data, each specifying what it is of: the table as 1.x read it, "
            "or the file's bytes."
        ),
    )
    index: Optional[int] = Field(None, description="How many rows the source data have, without the header.")
    citation: Optional[CitationModel] = Field(None, description="The source data's citation.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)

    @field_validator("preserve", "key")
    @classmethod
    def in_columns(cls, v: Optional[List[str]], info: ValidationInfo):
        """Raise an error for a name that is not one of the columns."""
        columns = info.data["columns"]
        absent = set(v).difference(c.name for c in columns or [])
        if not columns or absent:
            named = ", ".join(f"`{name}`" for name in sorted(absent or v))
            raise ValueError(
                (
                    f"Data source `{info.data.get('path')}`: `{info.field_name}` contains {named}, not among its columns. "
                    f"Correct `{info.field_name}`. [whyqd:columns-unknown]"
                )
            )
        return v

    def get_checksum(self, content: str) -> str | None:
        """Return the value of one of the data source's checksums.

        Parameters:
          content: What was hashed, such as `bytes` or `fp0`.

        Returns:
          The value, or `None` if the data source has no checksum of that content.
        """
        return next((c.checksumValue for c in self.checksums if c.content == content), None)

    @property
    def name(self) -> str:
        """The file's name, followed by `::` and the sheet's name if it has one."""
        root = "".join(c for c in self.path.split("/")[-1] if c in f"-_. {string.ascii_letters}{string.digits}")
        sheet = self.sheet_name or (self.dialect.sheet if self.dialect else None)
        if sheet:
            return f"{root}{self.SHEET_JOIN}{sheet}"
        return root
