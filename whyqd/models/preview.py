# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Any

from pydantic import BaseModel, Field

from whyqd.models.report import FindingModel, ReportModel


class PreviewActionModel(BaseModel):
    """One action of a preview: the fields it used, and the first rows after it."""

    action: int = Field(..., ge=0, description="The action's place among the crosswalk's actions, from 0.")
    script: str = Field(..., description="The action's script.")
    read: list[str] = Field([], description="The source fields the action reads, nested scripts' among them.")
    wrote: list[str] = Field([], description="The destination fields the action writes.")
    height: int = Field(..., ge=0, description="How many rows the whole table has after the action.")
    frame: Any = Field(
        ...,
        description="A Polars `DataFrame` of the first rows after the action: the row index, then the columns the "
        "action read, then those it wrote.",
    )


class PreviewModel(BaseModel):
    """What each action of a transform does to the data, shown by the first rows after it. It is never saved."""

    actions: list[PreviewActionModel] = Field([], description="Each action that ran, in order.")
    conformed: Any = Field(
        None,
        description="A Polars `DataFrame` of the first rows of the destination data, if the transform produced them.",
    )
    report: ReportModel | None = Field(None, description="The transform's report, the same as `process` produces.")
    error: FindingModel | None = Field(
        None, description="The error with which an action failed, which stopped the transform there."
    )
