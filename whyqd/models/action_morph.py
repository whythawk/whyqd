# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pydantic import ConfigDict, BaseModel, Field

from whyqd.dtypes import MorphTerm


class MorphActionModel(BaseModel):
    """An action that changes the table's rows or columns, such as `DELETE_ROWS` or `SEPARATE`."""

    name: str = Field(..., description="The action's name, in capitals.")
    title: str = Field(..., description="The action's name in words.")
    description: str = Field(..., description="What the action does.")
    structure: list[MorphTerm] | None = Field(
        default=[],
        description="The lists its script accepts: source fields, row indexes, or a source term.",
    )
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)
