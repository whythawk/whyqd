# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations

from whyqd.crosswalk.base import BaseCategoryAction


class Action(BaseCategoryAction):
    """Each destination term takes a step of its own.

    - If `destination_term` is a boolean (`True` or `False`), each source term found assigns that boolean.
    - If `source_term` is a boolean, any value in the source assigns `True`, and none `False`, conveying the
      `destination_term`; a boolean source term stands alone.
    """

    templates = ("CATEGORISE > 'destination_field'::'destination_term' < 'source_field'::['source_term']",)
    examples = (
        "CATEGORISE > 'occupation_state_reliefs'::'other' < 'Current Relief Type'::['Sports Club (Registered CASC)', "
        "'Mandatory']",
    )
    cites_correspondence = True

    def __init__(self) -> None:
        super().__init__()
        self.name = "CATEGORISE"
        self.title = "Categorise"
        self.description = "Map terms of a source field to one term of a destination field."
        self.structure = ["boolean", "unique"]
