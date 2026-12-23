# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseCategoryAction
from whyqd.models import CategoryTermsModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import CategoryScriptModel


class Action(BaseCategoryAction):
    """Each `int` is the row index of a heading, counted from 0 after the header. Write them in order.

    A heading is assigned to every row beneath it, until the next heading, or the end of the table. The rows that
    contain the headings are then removed.

    If the headings are of several kinds, such as regions and then years, write one action for each kind.

    Examples:
      From these source data:

      | Place | Population |
      |---|---|
      | Africa | |
      | Angola | 569222 |
      | Benin | 225601 |
      | Americas | |
      | Aruba | 27526 |

      These actions:

      ```text
      PIVOT_CATEGORIES > 'region' < 'Place'::[0, 3]
      RENAME > 'country' < ['Place']
      RENAME > 'population' < ['Population']
      ```

      Produce these destination data:

      | region | country | population |
      |---|---|---|
      | Africa | Angola | 569222 |
      | Africa | Benin | 225601 |
      | Americas | Aruba | 27526 |
    """

    templates = ("PIVOT_CATEGORIES > 'destination_field' < 'source_field'::[int, int, int, etc.]",)
    examples = ("PIVOT_CATEGORIES > 'NewField' < 'Field'::[1, 5]",)

    def __init__(self):
        super().__init__()
        self.name = "PIVOT_CATEGORIES"
        self.title = "Pivot categories"
        self.description = (
            "Pivot the rows of a field that contain category headings into a destination field, assigning each "
            "heading to the rows beneath it."
        )

    def parse(self, *, script: str) -> CategoryTermsModel:
        """Split a script into its terms, with the row indexes of the headings as its source terms.

        Raises:
          ValueError: If a part is missing, or a row is not a whole number.
        """
        form = "`'field'::[0, 5]`"
        root = self.parser.get_split_terms(script=script, by=self.parser.SOURCE)
        if len(root) != 2:
            raise ValueError(f"`{self.name}` has no source field. Write one after `<`, as {form}. [whyqd:script-form]")
        source_terms = self.parser.get_split_terms(script=root[1], by=self.parser.PARAMETER)
        if len(source_terms) != 2:
            raise ValueError(
                f"`{self.name}` has no header rows. Write them after its source field, as {form}. [whyqd:script-form]"
            )
        rows = self.parser.get_literal(text=source_terms[1])
        if not all([isinstance(x, int) for x in rows]):
            raise ValueError(
                (
                    f"`{self.name}` has header rows that are not whole numbers. Write each as its row index, as {form}. "
                    "[whyqd:script-form]"
                )
            )
        root = self.parser.get_split_terms(script=root[0], by=self.parser.DESTINATION)
        if len(root) != 2:
            raise ValueError(f"`{self.name}` has no destination field. Write one after `>`. [whyqd:script-form]")
        return CategoryTermsModel(action=root[0], destination=root[1], source=source_terms[0], source_category=rows)

    def transform(self, *, df: pl.DataFrame, script: CategoryScriptModel) -> pl.DataFrame:
        """Add a column with the heading above each row, and remove the rows that contain the headings.

        Raises:
          ValueError: If an earlier action has removed a heading's row, or the heading is empty.
        """
        import polars as pl

        from whyqd.sources.row_key import RowKeyParser

        key = pl.col(RowKeyParser.ROW)
        destination, source, rows = script.destination, script.source, script.rows
        filled = pl.lit(None, dtype=df[source.name].dtype)
        for i, row in enumerate(rows):
            cells = df.filter(key == row)[source.name]
            if cells.is_empty():
                raise ValueError(
                    (
                        f"`PIVOT_CATEGORIES` specifies row index {row} as a header, but an earlier action removed it. Specify "
                        "a row that no earlier action removes. [whyqd:pivot-header-missing]"
                    )
                )
            if cells[0] is None:
                raise ValueError(
                    (
                        f"`PIVOT_CATEGORIES` specifies row index {row} as a header, but its `{source.name}` cell is empty. "
                        "Specify a row that contains a category. [whyqd:pivot-header-null]"
                    )
                )
            after = (key > row) if i + 1 == len(rows) else (key > row) & (key < rows[i + 1])
            filled = pl.when(after).then(pl.lit(cells[0])).otherwise(filled)
        return df.with_columns(filled.alias(destination.name)).filter(~key.is_in(rows))
