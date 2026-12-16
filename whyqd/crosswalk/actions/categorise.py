# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations

from whyqd.crosswalk.base import BaseCategoryAction


class Action(BaseCategoryAction):
    """Each destination term takes an action of its own.

    - A row holding none of the source terms is left empty, unless the destination field declares a `default`.
    - Where `destination_field` is a list, each action fills its next place, empty where no source term is found, so
      four actions give every row a list of four.
    - If `destination_term` is a boolean, `True` or `False` without quotes, each source term found assigns that boolean.
    - If `source_term` is a boolean, any value in the source assigns `True`, and none `False`, conveying the
      `destination_term`; a boolean source term stands alone.
    """

    templates = ("CATEGORISE > 'destination_field'::'destination_term' < 'source_field'::['source_term']",)
    examples = (
        "CATEGORISE > 'occupation_state_reliefs'::'other' < 'Current Relief Type'::['Sports Club (Registered CASC)', "
        "'Mandatory']",
        "CATEGORISE > 'occupation_state'::False < 'Current Relief Type'::['Mandatory']",
        # Any value, where the source field's categories are boolean
        "CATEGORISE > 'occupation_state_reliefs'::'retail' < 'Additional Relief Amount'::[True]",
    )
    references_correspondence = True

    def __init__(self) -> None:
        super().__init__()
        self.name = "CATEGORISE"
        self.title = "Categorise"
        self.description = (
            "Assign terms of a source field to one term of a destination field; for a list field, each action "
            "adds one item to the list."
        )
        self.structure = ["boolean", "unique"]
