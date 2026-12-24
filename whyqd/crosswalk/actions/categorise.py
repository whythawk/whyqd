# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations

from whyqd.crosswalk.base import BaseCategoryAction


class Action(BaseCategoryAction):
    """Write one action for each destination term, with every source term that means the same thing.

    Both fields must have categories. Derive them for the source field with `set_categories`, as [Fields](../api/field.md)
    describes.

    - A row that contains none of the source terms is empty, or has the destination field's `default` if there is one.
    - If the destination field is a `list`, each action adds one item to the list in every row. The item is empty in a
      row that contains none of its source terms, so two actions produce lists of two items, as in the second example.
    - If the destination field is a `boolean`, write the destination term as `True` or `False`, without quotes.
    - To assign a term to every row that has a value, whatever it is, write the source term as `[True]`. For every row
      without one, write `[False]`. The source field's categories must be booleans, set with `as_bool`. Specify the
      field's type first, as anything but a blank counts as a value in a text field, `0` and `N` among them. Zero does
      not count as a value in a number field, unless you also set `zero_as_true`.
    - To use a [correspondence](../api/correspondence.md), write only the fields, as
      `CATEGORISE > 'destination_field' < 'source_field'`, and put the reference in the action's `correspondence`.

    Examples:
      From these source data:

      | Relief |
      |---|
      | Shop |
      | Pub |
      | Sports club |

      These actions:

      ```text
      CATEGORISE > 'relief'::'retail' < 'Relief'::['Shop', 'Pub']
      CATEGORISE > 'relief'::'other' < 'Relief'::['Sports club']
      ```

      Produce these destination data:

      | relief |
      |---|
      | retail |
      | retail |
      | other |

      If the destination field is a `list`, from these source data:

      | Mandatory | Discretionary |
      |---|---|
      | Charity | Hardship |
      | Charity | |
      | | Hardship |

      These actions:

      ```text
      CATEGORISE > 'reliefs'::'charity' < 'Mandatory'::['Charity']
      CATEGORISE > 'reliefs'::'hardship' < 'Discretionary'::['Hardship']
      ```

      Produce these destination data, with one item for each action:

      | reliefs |
      |---|
      | ['charity', 'hardship'] |
      | ['charity', None] |
      | [None, 'hardship'] |
    """

    templates = (
        "CATEGORISE > 'destination_field'::'destination_term' < 'source_field'::['source_term', 'source_term', etc.]",
    )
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
