# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Any

from pydantic import BaseModel, Field

from whyqd.models.report import FindingModel, ReportModel


class PreviewStepModel(BaseModel):
    """One step of a crosswalk as it ran: what it read and wrote, and the first rows after it."""

    step: int = Field(..., ge=0, description="The step's place among the crosswalk's steps, from 0.")
    script: str = Field(..., description="The step's script.")
    read: list[str] = Field([], description="The source fields the step reads, nested steps' among them.")
    wrote: list[str] = Field([], description="The destination fields the step writes.")
    height: int = Field(..., ge=0, description="The table's rows after the step, all of them.")
    frame: Any = Field(
        ...,
        description="A Polars `DataFrame` of the first rows after the step: the row key, then the columns read, then "
        "those written, each by its own name.",
    )


class PreviewModel(BaseModel):
    """A transform's run, step by step, on the first rows after each: built when asked, never stored or saved."""

    steps: list[PreviewStepModel] = Field([], description="Each step that ran, in order.")
    conformed: Any = Field(
        None, description="A Polars `DataFrame` of the first rows of the conformed table, where the run built it."
    )
    report: ReportModel | None = Field(None, description="What the run found, as `process` leaves it at `report`.")
    refusal: FindingModel | None = Field(None, description="A step's refusal at the run, which stopped it there.")
