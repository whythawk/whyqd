# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base.action import BaseAction
from whyqd.models import MorphActionModel

if TYPE_CHECKING:
    import pandas as pd
    from whyqd.models import MorphStepModel


class BaseMorphAction(BaseAction):
    """Morphs differ from Actions in that they normally act to reshape entire tables rather than manipulate columns.

    * Morph actions are not permitted to be nested, i.e. they are stand-alone ActionScripts.
    * May result in changes to column or row references that must be accounted for in other actions.

    Morphs inherit from this base class which describes the core functions and methodology for a Morph. They
    should redefine `name`, `title`, `description`, and `structure`, as well as produce a `transform` function.
    Everything else will probably remain as defined, but particularly complex Morphs should modify as required.

    `structure` can be an empty list, but a morph may be defined by these parameters:

    * `rows`: the specific rows effected by the morph, a `list` of `int`
    * `columns`: the specific columns effected by the morph, a `list` of `ColumnModel` or `FieldModel`.

    A standard script is::

        "ACTION > [columns] < [rows]"

    Where:

    * the presence and order of the arrays is set by `structure`,
    * `columns` are indicated by `>`, and
    * `rows` are indicated by `<`.
    """

    def __init__(self) -> None:
        self.name = ""
        self.title = ""
        self.description = ""
        # `structure` defines the format in which parameters for a morph are written, and validated in
        # `validate` can be any of `rows` or `columns`.
        # Where new columns are created, these will be randomly-generated and can be renamed as required.
        self.structure = []

    @property
    def settings(self) -> MorphActionModel:
        """
        Returns the dict representation of the Morph.

        Raises
        ------
        NameError if parameters don't yet exist.

        Returns
        -------
        dict
            Dict representation of a Morph.
        """
        morph_settings = {
            "name": self.name,
            "title": self.title,
            "type": "morph",
            "description": self.description,
            "structure": self.structure,
        }
        return MorphActionModel(**morph_settings)

    def transform(self, *, df: pd.DataFrame, step: MorphStepModel) -> pd.DataFrame:
        """The table with the morph run on it, which may add, remove, or reshape its columns and rows. Each morph
        overrides this with what it does.

        Parameters:
          df: The table.
          step: The morph's script as parsed, already checked against its structure.

        Returns:
          The table, reshaped.
        """
        return df
