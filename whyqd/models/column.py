# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Optional
from pydantic import ConfigDict, BaseModel, Field

from whyqd.dtypes import FieldType
from whyqd.models.identifier import Identifier
from whyqd.models.profile import ProfileModel


class ColumnModel(BaseModel):
    """One column of a data source."""

    uuid: Identifier = Field(description="Unique identity for the column. Automatically generated.")
    name: str = Field(
        ...,
        description="The column's name, exactly as the source data have it, with any spaces and non-printing characters.",
    )
    dtype: FieldType = Field(
        default=FieldType.STRING,
        alias="type",
        description="The column's type, one of whyqd's: `string` by default.",
    )
    profile: Optional[ProfileModel] = Field(None, description="How many cells of each kind the column contains.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True, populate_by_name=True)
