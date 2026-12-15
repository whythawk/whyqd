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
    """1.x's pandas reading keywords, kept so a 1.x data source loads, with an error by name: 2.0 reads by `dialect`."""

    # https://docs.pydantic.dev/latest/concepts/models/#rootmodel-and-custom-root-types
    root: Dict[str, Any]

    @property
    def terms(self):
        return self.root


class DataSourceModel(BaseModel):
    """A source file as whyqd reads it: where it is, its format and how it is written, its columns as read, and the
    checksums that validate it is the file."""

    SHEET_JOIN: ClassVar[str] = "::"

    uuid: Identifier = Field(description="Automatically generated unique identity for the data source.")
    title: Optional[Text] = Field(None, description="A descriptive name for the data source.")
    description: Optional[Text] = Field(
        None,
        description="A complete description of the data source. Depending on how complex your work becomes, try and be as helpful as possible to 'future-you'. You'll thank yourself later.",
    )
    path: Annotated[str, StringConstraints(strip_whitespace=True)] = Field(
        ..., description="Full path to valid source data file."
    )
    mime: MimeType = Field(..., description="Mime type for source data. Automatically generated.")
    header: Optional[int] = Field(
        0, description="Row (0-indexed) to use for the column labels of the parsed DataFrame. "
    )
    sheet_name: Optional[str] = Field(
        None,
        description="Needed if MimeType is either of XLS or XLSX, and the data consists of multiple sheets.",
    )
    names: Optional[List[str]] = Field(
        [],
        description="If the source data has no header row, explicitly pass a list of column names - in the correct order - to address the data. May not be known until after initial wrangling.",
    )
    columns: List[ColumnModel] = Field(
        ..., description="List of ColumnModel with names & type derived from the source data. In table order."
    )
    preserve: Optional[List[str]] = Field(
        [],
        description="List of columns where variable type guessing must be prevented and the original data preserved. Critical for foreign key references with weird formats, like integers with leading `0`.",
    )
    key: Optional[List[str]] = Field(
        [],
        description="A list of key columns required before merging of multiple data sources into an interim data source.",
    )
    dialect: Optional[DialectModel] = Field(None, description="How the file is written, so that it can be opened.")
    hidden: Optional[bool] = Field(
        None,
        description="The publisher hid this sheet of the workbook; it is opened like any other. Absent if visible.",
    )
    attributes: Optional[DataSourceAttributeModel] = Field(
        {},
        description="Optional open dictionary for reader-specific attributes for Pandas' API. E.g. 'quoting' for the CSV library.",
    )
    checksums: List[ChecksumModel] = Field(
        ...,
        description=(
            "Checksums that validate the source data, each specifying what it is of: the table as 1.x read it, "
            "or the file's bytes."
        ),
    )
    index: Optional[int] = Field(None, description="Count of rows in source data table.")
    citation: Optional[CitationModel] = Field(None, description="Optional full citation for the source data.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)

    @field_validator("preserve", "key")
    @classmethod
    def in_columns(cls, v: Optional[List[str]], info: ValidationInfo):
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
        """The checksum value that hashed `content`, or None."""
        return next((c.checksumValue for c in self.checksums if c.content == content), None)

    @property
    def name(self) -> str:
        root = "".join(c for c in self.path.split("/")[-1] if c in f"-_. {string.ascii_letters}{string.digits}")
        sheet = self.sheet_name or (self.dialect.sheet if self.dialect else None)
        if sheet:
            return f"{root}{self.SHEET_JOIN}{sheet}"
        return root
