# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pydantic import field_validator, ConfigDict, BaseModel, Field


class ModifierModel(BaseModel):
    """A sign in a script that changes how a field is used, such as `+` or `~`."""

    name: str = Field(..., description="The sign, a single character.")
    title: str = Field(..., description="What the sign means, such as `Add`.")
    model_config = ConfigDict(validate_assignment=True, use_enum_values=True)

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str):
        """Raise an error for a modifier that is not a single character."""
        if len(v) != 1:
            raise ValueError(f"Modifier provided ({v}) must be a single character.")
        return v
