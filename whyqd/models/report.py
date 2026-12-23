# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Optional, Union
from pydantic import BaseModel, ConfigDict, Field, field_serializer

from whyqd.config.settings import settings
from whyqd.dtypes import FindingKind, MimeType, Place, SettingSource
from whyqd.models.policy import PolicyModel

SettingValue = Union[bool, int, str, list[int], None]


class SettingModel(BaseModel):
    """One setting with which a file was opened, and where its value came from."""

    name: str = Field(..., description="The setting's name in the dialect.")
    value: SettingValue = Field(None, description="The value used to open the file.")
    source: SettingSource = Field(..., description="Where the value came from.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)


class FindingModel(BaseModel):
    """One error, warning, or fact in a report: what was found, where, and, for an error, what corrects it.

    Its `code` is the same as that of the error or warning whyqd raises for the same problem.
    """

    code: str = Field(
        ..., description="The finding's code, such as `sheet-several`, by which to find its documentation."
    )
    kind: FindingKind = Field(..., description="An error or a warning, or a plain fact about the file.")
    message: str = Field(..., description="What was found and where, without its code.")
    rows: list[int] = Field(
        [],
        description=(
            "The rows concerned: a text file's lines or a sheet's rows, from 1; or for a transform, the row "
            "indexes, from 0, that `DELETE_ROWS` uses."
        ),
    )
    fileRows: list[int] = Field(
        [], description="For a transform, the row numbers in the file of `rows`, from 1, as the message reports them."
    )
    columns: list[int] = Field([], description="The columns concerned, by position in the grid, from 0.")
    cells: list[str] = Field([], description="The cells or ranges concerned, as a workbook refers to them: `B2:C3`.")
    setting: Optional[str] = Field(None, description="For an error, the setting or policy that addresses it.")
    field: Optional[str] = Field(None, description="The schema field concerned, for a typing or constraint finding.")
    shape: Optional[str] = Field(None, description="The shape the cells share, such as `#-9999.99`.")
    count: Optional[int] = Field(None, ge=0, description="How many cells have this shape; `rows` contains the first.")
    unspecified: Optional[str] = Field(
        None, description="What the cells contain that the field's policy does not specify, such as `,` or `kg`."
    )
    action: Optional[int] = Field(
        None, ge=0, description="The crosswalk action concerned, by its place among the crosswalk's actions, from 0."
    )
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)

    def __str__(self) -> str:
        """Return the message, followed by its code."""
        return f"{self.message} [whyqd:{self.code}]"

    @staticmethod
    def listed(items: list, limit: int | None = settings.REPORT_PLACES) -> str:
        """Return items as a list in words: `2 and 3`, `1, 2, and 3`, or `1, 2, and 98 more`.

        Parameters:
          items: The items to list.
          limit: How many to list before `more`, or `None` for every item. The default is how many places a report lists.
        """
        shown = [str(i) for i in items[:limit]]
        if limit is not None and len(items) > limit:
            return f"{', '.join(shown)}, and {len(items) - limit} more"
        if len(shown) < 3:
            return " and ".join(shown)
        return f"{', '.join(shown[:-1])}, and {shown[-1]}"


class ProposalModel(BaseModel):
    """A setting, policy, or correction that whyqd proposes, with its evidence. It changes nothing until you specify it."""

    setting: str = Field(
        ...,
        description=(
            "The setting's name in the dialect, `policy` for a field's whole policy, `drop` for a crosswalk "
            "action to leave out, `term` for the term an action should use, or `action` for a script to add."
        ),
    )
    field: Optional[str] = Field(None, description="The schema field the setting is for, if it is not the dialect's.")
    action: Optional[int] = Field(
        None,
        ge=0,
        description="The crosswalk action the setting is for, by its place among the crosswalk's actions, from 0.",
    )
    value: SettingValue | PolicyModel = Field(
        None,
        description=(
            "The value proposed: a setting's value, a term or a script for an action, or the policy by which the field "
            "was coerced."
        ),
    )
    type: Optional[str] = Field(
        None,
        description="The field type a policy is proposed for, which the field needs before it can have the policy.",
    )
    evidence: str = Field(..., description="What in the file supports it.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)

    @field_serializer("value")
    def as_declared(self, value: SettingValue | PolicyModel):
        """Return a policy without its defaults, as a definition saves one, so that you can specify it unchanged."""
        if isinstance(value, PolicyModel):
            return value.model_dump(mode="json", by_alias=True, exclude_defaults=True)
        return value


class CrosswalkReportModel(BaseModel):
    """The invalid actions of a saved crosswalk, and any proposals for correcting them, as `diagnose` returns them.

    It is not saved in a definition.
    """

    name: str = Field(..., description="The crosswalk's name.")
    findings: list[FindingModel] = Field([], description="Each action with an error, by its place in `action`.")
    proposals: list[ProposalModel] = Field(
        [], description="Actions proposed to leave out, if proposals were requested."
    )
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)


class ReportModel(BaseModel):
    """How one file, or one sheet of a workbook, was opened, and the errors, warnings, and facts found in it.

    It is not saved in a definition.
    """

    path: str = Field(..., description="The file read.")
    mime: MimeType = Field(..., description="The file's format.")
    sheet: Optional[str] = Field(None, description="The sheet opened, in a workbook.")
    place: Place = Field(Place.LINE, description="What `rows` counts: a text file's `line`, a sheet's `row`.")
    settings: list[SettingModel] = Field(
        [], description="Each setting used to open the file. Empty if it could not be opened."
    )
    height: int = Field(0, ge=0, description="Rows in the grid.")
    width: int = Field(0, ge=0, description="Columns in the grid.")
    rowWidths: dict[int, int] = Field(
        {},
        description=(
            "The grid's rows by how far each reaches: its last filled cell, counted from 1, so `0` is a blank "
            "row. Evidence of a file's structure, with no claim of what it means."
        ),
    )
    findings: list[FindingModel] = Field([], description="What was found, errors first.")
    proposals: list[ProposalModel] = Field([], description="Settings proposed, if proposals were requested.")
    preview: Optional[str] = Field(None, description="A short text of the grid as read, each row numbered by `place`.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)
