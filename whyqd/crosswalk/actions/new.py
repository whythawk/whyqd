# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.dtypes import TextOutput

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaScriptModel


class Action(BaseSchemaAction):
    """This is useful if your source data are a series of files, to record in each row which file it is from.

    The value is text, coerced to the destination field's type. The quotes are optional: `[2007]` is the same as
    `['2007']`.

    Examples:
      From these source data:

      | Property |
      |---|
      | 1 High Street |
      | 2 High Street |

      These actions:

      ```text
      NEW > 'council' < ['Portsmouth']
      RENAME > 'property' < ['Property']
      ```

      Produce these destination data:

      | council | property |
      |---|---|
      | Portsmouth | 1 High Street |
      | Portsmouth | 2 High Street |
    """

    templates = ("NEW > 'destination_field' < ['value']",)
    examples = ("NEW > 'la_code' < ['E06000044']",)
    outputs = TextOutput.ONE
    takes_value = True

    def __init__(self) -> None:
        super().__init__()
        self.name = "NEW"
        self.title = "New"
        self.description = "Create a destination field with the same value in every row."
        self.structure = ["value"]

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        """Add a column that contains the value in every row."""
        import polars as pl

        return df.with_columns(pl.lit(script.value).alias(script.destination.name))
