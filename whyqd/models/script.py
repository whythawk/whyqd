# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Optional, Union

from pydantic import BaseModel, Field, StrictBool

from whyqd.models.action_category import CategoryActionModel
from whyqd.models.action_morph import MorphActionModel
from whyqd.models.action_schema import SchemaActionModel
from whyqd.models.category import CategoryModel
from whyqd.models.fields import FieldModel
from whyqd.models.modifier import ModifierModel


class SchemaScriptModel(BaseModel):
    """A schema action's script as parsed: the fields it writes, and the modifiers and fields it reads, a term
    holding a nested script as an action of its own.

    Examples:
      ```python
      parsed = crosswalk.actions.parse(script="RENAME > 'name' < ['Name']")
      parsed.action.name  # "RENAME"
      parsed.destination.name  # "name"
      ```
    """

    action: SchemaActionModel = Field(..., description="The action's settings.")
    destination: Optional[Union[FieldModel, list[FieldModel]]] = Field(
        None, description="The field it writes, or the fields where the action writes several."
    )
    source: Optional[list[Union[ModifierModel, FieldModel, SchemaScriptModel]]] = Field(
        None, description="The modifiers and fields it reads, in the order written."
    )
    value: Optional[Union[StrictBool, str]] = Field(
        None, description="The value an action writes into every row, where it takes one."
    )


class MorphScriptModel(BaseModel):
    """A morph's script as parsed: the fields it reads and writes, the rows it names, and the parameters before its
    lists."""

    action: MorphActionModel = Field(..., description="The morph's settings.")
    destination: Optional[list[FieldModel]] = Field(None, description="The fields it writes.")
    source: Optional[list[FieldModel]] = Field(None, description="The fields it reads.")
    rows: Optional[list[int]] = Field(None, description="The rows it names, by row index.")
    source_param: Optional[str] = Field(None, description="The parameter before its source list.")
    destination_param: Optional[str] = Field(None, description="The parameter before its destination list.")


class CategoryTermsModel(BaseModel):
    """A category action's script split into its terms as written, before any is found in a schema."""

    action: str = Field(..., description="The action's name as written.")
    destination: str = Field(..., description="The destination field's term.")
    category: Optional[str] = Field(None, description="The destination's category term.")
    source: str = Field(..., description="The source field's term.")
    source_category: Optional[Union[str, list[int]]] = Field(
        None, description="The source's assigned terms as written, or a pivot's header rows."
    )


class CategoryScriptModel(BaseModel):
    """A category action's script as parsed: the field it writes and that field's term, and the field it reads with
    the terms or rows assigned."""

    action: CategoryActionModel = Field(..., description="The action's settings.")
    destination: FieldModel = Field(..., description="The field it writes.")
    source: FieldModel = Field(..., description="The field it reads.")
    category: Optional[CategoryModel] = Field(None, description="The destination's term it assigns.")
    assigned: Optional[list[CategoryModel]] = Field(None, description="The source's terms assigned to it.")
    unassigned: Optional[list[CategoryModel]] = Field(None, description="The source's terms left.")
    rows: Optional[list[int]] = Field(None, description="The header rows a pivot reads its terms from, by row index.")
