# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pydantic import ConfigDict, BaseModel, Field
from typing import List, Union, Optional, Type

from whyqd.models.fields import FieldModel
from whyqd.models.modifier import ModifierModel


class SchemaActionModel(BaseModel):
    """An action whose script contains source fields, and any modifiers of them, such as `CALCULATE`."""

    name: str = Field(..., description="The action's name, in capitals.")
    title: str = Field(..., description="The action's name in words.")
    description: str = Field(..., description="What the action does.")
    structure: List[Union[str, Type[ModifierModel], Type[FieldModel]]] = Field(
        ..., description="What each source term of the script may be: a field, or a modifier and a field."
    )
    modifiers: Optional[List[ModifierModel]] = Field(None, description="The modifiers the script may contain.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)
