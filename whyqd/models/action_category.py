# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import List, Optional
from pydantic import field_validator, ConfigDict, BaseModel, Field


class CategoryActionModel(BaseModel):
    """An action whose script contains a source field and its terms or rows, such as `CATEGORISE`."""

    name: str = Field(..., description="The action's name, in capitals.")
    title: str = Field(..., description="The action's name in words.")
    description: str = Field(..., description="What the action does.")
    structure: Optional[List[str]] = Field(
        default=[],
        description="What the source terms may be: `boolean`, for any value or none, or `unique`, for each different term.",
    )
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)

    @field_validator("structure")
    @classmethod
    def check_valid_models(cls, v: Optional[List[str]]):
        """Raise an error for a structure other than `boolean` or `unique`."""
        for s in v:
            if s not in ["boolean", "unique"]:
                raise ValueError(f"Structure ({s}) must be of either `boolean` or `unique`.")
        return v
