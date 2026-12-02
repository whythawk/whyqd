# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Iterator
from typing import List, Union, TYPE_CHECKING

from whyqd.crosswalk.base.action import BaseAction

if TYPE_CHECKING:
    import pandas as pd
    import polars as pl
    from whyqd.models import ModifierModel, FieldModel, SchemaActionModel, SchemaStepModel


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

    Where the structure of the source array is defined by the ACTION.
    """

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

    def validate(self, *, destination: FieldModel, source: list) -> bool:
        """
        Validate that script source structure conforms to the ACTION structure.

        Returns
        -------
        bool
        """
        if not isinstance(source, list):
            raise ValueError(f"Action source script does not conform to required structure. ({source})")
        for chunk in self.chunks(lst=source, n=len(self.structure)):
            # Loops through the phrasing of the structure, and checks that each term is as expected
            # e.g. [ModifierModel, FieldModel] for [modifier1, field1, modifier2, field2]
            # does not check that the actual terms match, though
            for i, term in enumerate(self.structure):
                if isinstance(chunk[i], term):
                    continue
                elif isinstance(chunk[i], dict):
                    # Nested source
                    if not chunk[i].get("action") and not chunk[i].get("source"):
                        raise ValueError(f"Nested script does not conform to required structure. ({chunk[i]})")
                    chunk[i]["action"].validate(source=chunk[i]["source"])
                else:
                    raise ValueError(
                        f"Source structure ({chunk}) doesn't conform to ACTION structure requirements ({self.structure})."
                    )
        return True

    def read(self, values: pl.Series, field: FieldModel) -> pl.Series:
        """A source's text read as `reads_as` by its field's declaration, a cell that cannot be read left empty, since
        the transform has already recorded its refusal."""
        import polars as pl

        from whyqd.reading.reading import ReadingParser

        reading = ReadingParser()
        cells = values.cast(pl.String).alias(reading.CELL)
        return reading.column(cells=cells, dtype=self.reads_as.value, policy=field.policy)[reading.VALUE]

    def transform(self, *, df: pd.DataFrame, step: SchemaStepModel) -> pd.DataFrame:
        """The table with the action run on it. Each action overrides this with what it does.

        Parameters:
          df: The table.
          step: The action's script as parsed, already checked against its structure.

        Returns:
          The table, the step's destination written.
        """
        return df
