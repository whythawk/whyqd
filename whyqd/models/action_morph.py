# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pydantic import ConfigDict, BaseModel, Field

from whyqd.dtypes import MorphTerm


class MorphActionModel(BaseModel):
    """A morph action's definition: its name and purpose, and the structure its script takes, of source fields, rows,
    and a source term."""

    name: str = Field(..., description="Name of the Action. Uppercase.")
    title: str = Field(..., description="Title of the Action. Regular case.")
    description: str = Field(..., description="Description of the purpose for performing this action.")
    structure: list[MorphTerm] | None = Field(
        default=[],
        description="The lists its script takes: source column fields, integer row indices, or a source term.",
    )
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)
