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
    """Actions inherit from this base class which describes the core functions and methodology for an Action.

    Actions should redefine `name`, `title`, `description`, `modifiers` and `structure`, as well as produce a
    `transform` function. Everything else will probably remain as defined, but particularly complex Actions should
    modify as required.

    `structure` can be an empty list, but an Action may be defined by these parameters:

    * `modifier`: modifiers, of type `ModifierModel` defined by the ACTION and defining a `transform`.
    * `field`: the specific columns effected by the morph, a `list` of `ColumnModel` or, rarely, `FieldModel`.

    A standard script is::

        "ACTION > 'destination_field' < [modifier 'source_field', modifier 'source_field']"

    Where the structure of the source list is defined by the ACTION.
    """

    kind = ActionKind.SCHEMA
    destinations = 1

    def __init__(self) -> None:
        self.name = ""
        self.title = ""
        self.description = ""
        # `structure` defines the format in which an action is written, and validated
        # can be - typically - any of `ColumnModel`, `ModifierModel`
        # additional terms will require overriding the `has_valid_structure` function
        self.structure = []

    @property
    def modifiers(self) -> Union[None, List[ModifierModel]]:
        """
        Describes the ModifierModels for the Action. Typical modifiers are `+` or `-` but the Action can implement any
        type of modifier as part of the `transform` function.

        As an example::

            [
                ModifierModel(**{
                    "name": "+",
                    "title": "Add",
                    "type": "modifier"
                }),
                ModifierModel(**{
                    "name": "-",
                    "title": "Subtract",
                    "type": "modifier"
                })
            ]

        Returns
        -------
        None or ModifierModel
            ModifierModel representation of the modifiers.
        """
        return None

    def chunks(self, *, lst: list, n: int) -> Iterator[list]:
        """Successive `n`-sized parts of `lst`, as the structure groups a script's source terms."""
        for i in range(0, len(lst), n):
            yield lst[i : i + n]

    @property
    def modifier_terms(self) -> list[str]:
        if self.modifiers:
            return [m.name for m in self.modifiers]
        return []

    def get_modifier(self, *, term: str) -> Union[ModifierModel, None]:
        """Return a specific set of Modifier definitions in response to an Modifier name.

        Parameters
        ----------
        term: str
            A Modifier name.

        Returns
        -------
        ModifierModel, or None
            For the requested Modifier name. Or None, if it doesn't exist.
        """
        return next((m for m in self.modifiers if m.name == term), None)

    @property
    def settings(self) -> SchemaActionModel:
        """
        Returns the dict representation of the Action.

        Returns
        -------
        dict
            Dict representation of an Action.
        """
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
        """Whether a script's source terms follow the action's structure, group by group: `[ModifierModel, FieldModel]`
        reads `[+, 'a', -, 'b']`. A nested script stands where a field does, checked at its own level.

        Raises:
          ValueError: If a term is not of the kind its place in the structure takes.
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
        """A source's text read as `reads_as` by its field's declaration, a cell that cannot be read left empty, since
        the transform has already recorded it as invalid."""
        import polars as pl

        from whyqd.reading.reading import ReadingParser

        reading = ReadingParser()
        cells = values.cast(pl.String).alias(reading.CELL)
        return reading.column(cells=cells, dtype=self.reads_as.value, policy=field.policy)[reading.VALUE]

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        """The table with the action run on it. Each action overrides this with what it does.

        Parameters:
          df: The table.
          script: The action's script as parsed, already checked against its structure.

        Returns:
          The table, the script's destination written.
        """
        return df
