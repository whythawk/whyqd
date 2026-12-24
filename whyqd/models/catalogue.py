# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pydantic import BaseModel, ConfigDict, Field

from whyqd.dtypes import ActionKind, FieldType
from whyqd.models.modifier import ModifierModel


class ActionEntryModel(BaseModel):
    """One action in the catalogue: what it does, how to write its script, and examples."""

    name: str = Field(..., description="The action's name, the first term of its script.")
    title: str = Field(..., description="The action's name in words.")
    description: str = Field(..., description="What the action does.")
    kind: ActionKind = Field(..., description="What it works on: fields, the table's rows, or a field's categories.")
    structure: list[str] = Field(
        [], description="The terms its source accepts, in order and repeated as a group: `modifier`, `field`, `rows`."
    )
    modifiers: list[ModifierModel] = Field([], description="The modifiers a source term may have, such as `+`.")
    reads_as: FieldType | None = Field(
        None, description="The type to which it coerces each source field, whatever type it specifies."
    )
    melts: bool = Field(
        False, description="Its source fields become rows, so no later action can read them as columns."
    )
    templates: list[str] = Field(..., description="Its script templates, each term named for what it contains.")
    examples: list[str] = Field(..., description="Scripts it parses, as a wrangler would write them.")
    model_config = ConfigDict(use_enum_values=True)


class CatalogueModel(BaseModel):
    """Every action a crosswalk can perform."""

    actions: list[ActionEntryModel] = Field(..., description="Each action, by name.")

    def get(self, name: str) -> ActionEntryModel | None:
        """Return an action's entry.

        Parameters:
          name: The action's name, in any case.

        Returns:
          The entry, or `None` if no action has that name.
        """
        return next((entry for entry in self.actions if entry.name == name.upper()), None)
