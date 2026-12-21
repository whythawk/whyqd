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
    """The parsed script of an action such as `RENAME`: the fields it writes, and the modifiers and fields it reads.

    A nested script is a source term, parsed as a script of its own.

    Examples:
      ```python
      parsed = crosswalk.actions.parse(script="RENAME > 'name' < ['Name']")
      parsed.action.name  # "RENAME"
      parsed.destination.name  # "name"
      ```

    """

    action: SchemaActionModel = Field(..., description="The action.")
    destination: Optional[Union[FieldModel, list[FieldModel]]] = Field(
        None, description="The field it writes, or a list if it writes several."
    )
    source: Optional[list[Union[ModifierModel, FieldModel, SchemaScriptModel]]] = Field(
        None, description="The modifiers, fields, and nested scripts it reads, in the order written."
    )
    value: Optional[Union[StrictBool, str]] = Field(
        None, description="The value an action writes into every row, if it has one."
    )


class MorphScriptModel(BaseModel):
    """The parsed script of an action that changes the table's rows or columns, such as `SEPARATE`."""

    action: MorphActionModel = Field(..., description="The action.")
    destination: Optional[list[FieldModel]] = Field(None, description="The fields it writes.")
    source: Optional[list[FieldModel]] = Field(None, description="The fields it reads.")
    rows: Optional[list[int]] = Field(None, description="The rows it specifies, by row index.")
    source_param: Optional[str] = Field(
        None, description="The text before its source fields, such as the separator of `SEPARATE`."
    )
    destination_param: Optional[str] = Field(None, description="The text before its destination fields.")


class CategoryTermsModel(BaseModel):
    """The parts of a `CATEGORISE` or `PIVOT_CATEGORIES` script as written, before they are matched to the schemas."""

    action: str = Field(..., description="The action's name, as written.")
    destination: str = Field(..., description="The destination field, as written.")
    category: Optional[str] = Field(None, description="The destination term, as written.")
    source: str = Field(..., description="The source field, as written.")
    source_category: Optional[Union[str, list[int]]] = Field(
        None, description="The source terms, as written, or the row indexes of a `PIVOT_CATEGORIES` action's headings."
    )


class CategoryScriptModel(BaseModel):
    """The parsed script of a `CATEGORISE` or `PIVOT_CATEGORIES` action: its fields, and the terms or rows assigned."""

    action: CategoryActionModel = Field(..., description="The action.")
    destination: FieldModel = Field(..., description="The field it writes.")
    source: FieldModel = Field(..., description="The field it reads.")
    category: Optional[CategoryModel] = Field(None, description="The destination term it assigns.")
    assigned: Optional[list[CategoryModel]] = Field(None, description="The source terms assigned to it.")
    unassigned: Optional[list[CategoryModel]] = Field(None, description="The source field's other terms.")
    rows: Optional[list[int]] = Field(
        None, description="The row indexes of the headings that a `PIVOT_CATEGORIES` action reads."
    )

    @property
    def presence(self) -> bool | None:
        """Whether it assigns its term by whether the source field has a value.

        `True` if it assigns the term wherever the field has a value, as `[True]` does; `False` wherever it has none, as
        `[False]` does; and `None` if it assigns by source terms.
        """
        if self.assigned and len(self.assigned) == 1 and isinstance(self.assigned[0].name, bool):
            return self.assigned[0].name
        return None
