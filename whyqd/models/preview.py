# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Any

from pydantic import BaseModel, Field

from whyqd.models.report import FindingModel, ReportModel


class PreviewActionModel(BaseModel):
    """One action of a crosswalk as it ran: what it read and wrote, and the first rows after it."""

    action: int = Field(..., ge=0, description="The action's place among the crosswalk's actions, from 0.")
    script: str = Field(..., description="The action's script.")
    read: list[str] = Field([], description="The source fields the action reads, nested scripts' among them.")
    wrote: list[str] = Field([], description="The destination fields the action writes.")
    height: int = Field(..., ge=0, description="The table's rows after the action, all of them.")
    frame: Any = Field(
        ...,
        description="A Polars `DataFrame` of the first rows after the action: the row key, then the columns read, then "
        "those written, each by its own name.",
    )


class PreviewModel(BaseModel):
    """A transform's run, step by step, on the first rows after each: built when asked, never stored or saved."""

    actions: list[PreviewActionModel] = Field([], description="Each action that ran, in order.")
    conformed: Any = Field(
        None, description="A Polars `DataFrame` of the first rows of the conformed table, if the transform produced it."
    )
    report: ReportModel | None = Field(
        None, description="What the transform reported, as `process` leaves it at `report`."
    )
    error: FindingModel | None = Field(
        None, description="The error with which an action failed, which stopped the transform there."
    )
