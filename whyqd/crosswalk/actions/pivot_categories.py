# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseCategoryAction
from whyqd.models import CategoryTermsModel

if TYPE_CHECKING:
    import polars as pl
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
          ValueError: If a part is missing, or a row is not a whole number.
        """
        form = "`'field'::[0, 5]`"
        root = self.parser.get_split_terms(script=script, by=self.parser.SOURCE)
        if len(root) != 2:
            raise ValueError(f"`{self.name}` names no source. Write one after `<`, as {form}. [whyqd:script-form]")
        source_terms = self.parser.get_split_terms(script=root[1], by=self.parser.PARAMETER)
        if len(source_terms) != 2:
            raise ValueError(
                f"`{self.name}` names no header rows. Write them after its source, as {form}. [whyqd:script-form]"
            )
        rows = self.parser.get_literal(text=source_terms[1])
        if not all([isinstance(x, int) for x in rows]):
            raise ValueError(
                f"`{self.name}` names header rows that are not whole numbers. Name each by its row number, as {form}. "
                "[whyqd:script-form]"
            )
        root = self.parser.get_split_terms(script=root[0], by=self.parser.DESTINATION)
        if len(root) != 2:
            raise ValueError(f"`{self.name}` names no destination. Write one after `>`. [whyqd:script-form]")
        return CategoryTermsModel(action=root[0], destination=root[1], source=source_terms[0], source_category=rows)

    def transform(self, *, df: pl.DataFrame, step: CategoryStepModel) -> pl.DataFrame:
        """Each header row's source value written into the destination of every row after it, up to the next header
        row named, or to the end; the header rows removed. Rows are named by their row key, so after `PIVOT_LONGER`
        a header row names every row it became.

        Raises:
          ValueError: If a header row named is gone, or its source cell is empty.
        """
        import polars as pl

        from whyqd.sources.row_key import RowKeyParser

        key = pl.col(RowKeyParser.ROW)
        destination, source, rows = step.destination, step.source, step.rows
        filled = pl.lit(None, dtype=df[source.name].dtype)
        for i, row in enumerate(rows):
            cells = df.filter(key == row)[source.name]
            if cells.is_empty():
                raise ValueError(
                    f"`PIVOT_CATEGORIES` names row {row} as a header, but an earlier step removed it. Name a row the "
                    "steps before it keep. [whyqd:pivot-header-missing]"
                )
            if cells[0] is None:
                raise ValueError(
                    f"`PIVOT_CATEGORIES` names row {row} as a header, but its `{source.name}` cell is empty. Name a "
                    "row that holds a category. [whyqd:pivot-header-null]"
                )
            after = (key > row) if i + 1 == len(rows) else (key > row) & (key < rows[i + 1])
            filled = pl.when(after).then(pl.lit(cells[0])).otherwise(filled)
        return df.with_columns(filled.alias(destination.name)).filter(~key.is_in(rows))
