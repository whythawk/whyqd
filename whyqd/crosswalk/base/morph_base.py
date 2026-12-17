# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base.action import BaseAction
from whyqd.dtypes import ActionKind
from whyqd.models import MorphActionModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphScriptModel


class BaseMorphAction(BaseAction):
    """The base of an action that works on the whole table, to change its rows or its columns.

    It cannot be nested in another script.

    Each action defines its `name`, `title`, `description`, and `structure`, its `templates` and `examples`, and its
    `transform`. The `structure` is what a script contains after `<`: `fields`, or `rows`, which are row indexes. If it
    is empty, the script is only the action's name.

    Examples:
      ```python
      "UNITE > 'reference' < ', '::['Reference 1', 'Reference 2']"
      "DELETE_ROWS < [0, 1, 2]"
      ```
    """

    kind = ActionKind.MORPH

    def __init__(self) -> None:
        self.name = ""
        self.title = ""
        self.description = ""
        self.structure = []

    @property
    def settings(self) -> MorphActionModel:
        """The action's name, title, description, and structure, as a model."""
        morph_settings = {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "structure": self.structure,
        }
        return MorphActionModel(**morph_settings)

    def validate(self, *, script: MorphScriptModel) -> bool:
        """Confirm that a parsed script is valid, for an action with more requirements than its structure.

        Raises:
          ValueError: If the script is invalid.
        """
        return True

    def transform(self, *, df: pl.DataFrame, script: MorphScriptModel) -> pl.DataFrame:
        """Perform the action on a dataframe. Each action defines its own.

        Parameters:
          df: The data so far.
          script: The parsed script, which has already been validated.

        Returns:
          The data, with its rows or columns changed.
        """
        return df
