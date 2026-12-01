# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseCategoryAction
from whyqd.models import CategoryTermsModel

if TYPE_CHECKING:
    import pandas as pd
    from whyqd.models import CategoryStepModel


class Action(BaseCategoryAction):
    """Convert row-level categories into field categorisations.

    !!! tip "Script template"
        ```python
        "PIVOT_CATEGORIES > 'destination_field' < 'source_field'::[int, int, int, etc.]"
        ```

        Where `int` contains the rows that define the categories, and `field` are the fields to include. Makes several
        assumptions:

        - Rows may contain more than one category
        - All terms in indexed rows in the same field are related
        - Categories are assigned downwards to all rows between indices
        - The last indexed category is assigned to all rows to the end of the table

    !!! example
        ```python
        "PIVOT_CATEGORIES > 'NewField' < 'Field'::[1, 5]"
        ```

        Will transform:

        | ID | Field |
        |:---|:------|
        | 1  | Cat1  |
        | 2  | Term2 |
        | 3  | Term3 |
        | 4  | Term4 |
        | 5  | Cat2  |
        | 6  | Term6 |
        | 7  | Term7 |
        | 8  | Term8 |

        To:

        | ID | Field | NewField |
        |:---|:------|:---------|
        | 2  | Term2 | Cat1     |
        | 3  | Term3 | Cat1     |
        | 4  | Term4 | Cat1     |
        | 6  | Term6 | Cat2     |
        | 7  | Term7 | Cat2     |
        | 8  | Term8 | Cat2     |
    """

    def __init__(self):
        super().__init__()
        self.name = "PIVOT_CATEGORIES"
        self.title = "Pivot categories"
        self.description = "Convert row-level categories into field categorisations."

    def parse(self, *, script: str) -> CategoryTermsModel:
        """The script's terms as written, its source term the header rows.

        Raises:
          ValueError: If a part is missing, or a row is not an integer.
        """
        root = self.parser.get_split_terms(script=script, by=self.parser.SOURCE)
        if len(root) != 2:
            raise ValueError(f"Category action script has no source terms ({script}).")
        source_terms = self.parser.get_split_terms(script=root[1], by=self.parser.PARAMETER)
        if len(source_terms) != 2:
            raise ValueError(f"Category pivot action script has no source category row term ({script}).")
        rows = self.parser.get_literal(text=source_terms[1])
        if not all([isinstance(x, int) for x in rows]):
            raise ValueError(f"Category pivot row terms are not integers ({script}).")
        root = self.parser.get_split_terms(script=root[0], by=self.parser.DESTINATION)
        if len(root) != 2:
            raise ValueError(f"Category action script has no destination terms ({script}).")
        return CategoryTermsModel(action=root[0], destination=root[1], source=source_terms[0], source_category=rows)

    def transform(self, *, df: pd.DataFrame, step: CategoryStepModel) -> pd.DataFrame:
        import numpy as np
        import pandas as pd

        destination, source, assigned = step.destination, step.source, step.rows
        df[destination.name] = None
        for i, idx in enumerate(assigned):
            to_idx = df.index[-1] + 1
            if i + 1 < len(assigned):
                to_idx = assigned[i + 1]
            if idx not in df.index:
                raise ValueError(
                    f"`PIVOT_CATEGORIES` names row {idx} as a header, but an earlier step removed it. Name a row the "
                    "steps before it keep. [whyqd:pivot-header-missing]"
                )
            header = df.loc[idx, source.name]
            if pd.isna(header):
                raise ValueError(
                    f"`PIVOT_CATEGORIES` names row {idx} as a header, but its `{source.name}` cell is empty. Name a "
                    "row that holds a category. [whyqd:pivot-header-null]"
                )
            # https://stackoverflow.com/a/46307319
            idx_list = np.arange(idx + 1, to_idx)
            df.loc[df.index.intersection(idx_list), destination.name] = header
        return df.drop(assigned, errors="ignore")
