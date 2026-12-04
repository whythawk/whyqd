# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base.action import BaseAction
from whyqd.dtypes import ActionKind
from whyqd.models import MorphActionModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphStepModel


class BaseMorphAction(BaseAction):
    """A morph reshapes the table, its rows or its columns, where an action builds a column. A morph never nests in
    another script, and a row it names is a row key, so after `PIVOT_LONGER` it names every row that row became.

    Each morph sets `name`, `title`, `description`, and `structure`, and writes its `transform`. `structure` may be
    empty, or hold `rows`, the row keys a script names, or `fields`, the columns it reads.

    Examples:
      A script, the presence and order of its arrays set by `structure`, its destinations after `>` and its sources or
      rows after `<`:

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
        """The morph as a definition saves it: its name, title, description, and structure."""
        morph_settings = {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "structure": self.structure,
        }
        return MorphActionModel(**morph_settings)

    def validate(self, *, step: MorphStepModel) -> bool:
        """Whether a parsed step fits the morph beyond its structure, checked as the step is written. A morph that
        needs more than its structure overrides this.

        Raises:
          ValueError: If the step does not fit.
        """
        return True

    def transform(self, *, df: pl.DataFrame, step: MorphStepModel) -> pl.DataFrame:
        """The table with the morph run on it, which may add, remove, or reshape its columns and rows. Each morph
        overrides this with what it does.

        Parameters:
          df: The table.
          step: The morph's script as parsed, already checked against its structure.

        Returns:
          The table, reshaped.
        """
        return df
