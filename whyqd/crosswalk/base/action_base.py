# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Iterator
from typing import List, Union, TYPE_CHECKING

from whyqd.crosswalk.base.action import BaseAction
from whyqd.dtypes import ActionKind

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import ModifierModel, FieldModel, SchemaActionModel, SchemaScriptModel


class BaseSchemaAction(BaseAction):
    """The base of an action that creates a destination field from source fields.

    Each action defines its `name`, `title`, `description`, and `structure`, its `templates` and `examples`, and its
    `transform`. One that uses modifiers defines `modifiers` too.

    The `structure` is the kinds of term in its source, in order, which repeat: `[ModifierModel, FieldModel]` is a
    modifier and then a field, as in `[+ 'income', - 'expenses']`.

    Examples:
      ```python
      "CALCULATE > 'balance' < [+ 'income', - 'expenses']"
      ```
    """

    kind = ActionKind.SCHEMA
    destinations = 1

    def __init__(self) -> None:
        self.name = ""
        self.title = ""
        self.description = ""
        self.structure = []

    @property
    def modifiers(self) -> Union[None, List[ModifierModel]]:
        """The modifiers that a script can use, or `None` if the action has none.

        Examples:
          ```python
          [ModifierModel(name="+", title="Add"), ModifierModel(name="-", title="Subtract")]
          ```
        """
        return None

    def chunks(self, *, lst: list, n: int) -> Iterator[list]:
        """Return a script's source terms in groups of `n`, the length of the structure."""
        for i in range(0, len(lst), n):
            yield lst[i : i + n]

    @property
    def modifier_terms(self) -> list[str]:
        """The modifiers' names, such as `+`."""
        if self.modifiers:
            return [m.name for m in self.modifiers]
        return []

    def get_modifier(self, *, term: str) -> Union[ModifierModel, None]:
        """Return a modifier by its name, or `None` if the action has no such modifier."""
        return next((m for m in self.modifiers if m.name == term), None)

    @property
    def settings(self) -> SchemaActionModel:
        """The action's name, title, description, structure, and modifiers, as a model."""
        from whyqd.models import SchemaActionModel

        action_settings = {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "structure": self.structure,
        }
        if self.modifiers:
            action_settings["modifiers"] = self.modifiers
        return SchemaActionModel(**action_settings)

    def validate(self, *, destination: FieldModel | list[FieldModel] | None, source: list) -> bool:
        """Confirm that a script's source terms follow the action's structure.

        A nested script can replace any field. An action with other requirements adds its own checks to this.

        Raises:
          ValueError: If a term is not the kind that the structure has in that position.
        """
        from whyqd.models import FieldModel, SchemaScriptModel

        for chunk in self.chunks(lst=source, n=len(self.structure)):
            for i, kind in enumerate(self.structure):
                term = chunk[i] if i < len(chunk) else None
                if isinstance(term, kind) or (kind is FieldModel and isinstance(term, SchemaScriptModel)):
                    continue
                found = getattr(term, "name", term)
                raise ValueError(
                    (
                        f"`{self.name}` contains `{found}` where its source accepts another kind of term. Write the source as "
                        "its template shows. [whyqd:action-structure]"
                    )
                )
        return True

    def read(self, values: pl.Series, field: FieldModel) -> pl.Series:
        """Return a source field's values, coerced to the type in `reads_as` by the field's policy.

        An invalid value is empty, as the transform has already reported it.
        """
        import polars as pl

        from whyqd.reading.reading import ReadingParser

        reading = ReadingParser()
        cells = values.cast(pl.String).alias(reading.CELL)
        return reading.column(cells=cells, dtype=self.reads_as.value, policy=field.policy)[reading.VALUE]

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        """Perform the action on a dataframe. Each action defines its own.

        Parameters:
          df: The data so far.
          script: The parsed script, which has already been validated.

        Returns:
          The data, with the destination column added.
        """
        return df
