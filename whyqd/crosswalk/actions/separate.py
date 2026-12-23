# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction
from whyqd.dtypes import MorphTerm, TextOutput

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphScriptModel


class Action(BaseMorphAction):
    """Write the separator as `'by'`. It can be any text except `::`, which is part of the script.

    Write as many destination fields as the most parts in any row. A row with fewer parts has no value in the last of
    them, so if a row does not contain the separator, its whole value is in the first.

    The separator must match exactly, spaces included. If the spaces vary, or you strip them with `trim` as you import the
    file, separate at the mark alone: `' ('` separates `12 (estimated)`, but not `12(estimated)` or `(estimated)`, and
    `'('` separates all three.

    Examples:
      From these source data:

      | Animals |
      |---|
      | Dogs;;Cats;;Fish |
      | Cats;;Bats;;Hats;;Mats |
      | Sharks;;Crabs |

      This action:

      ```text
      SEPARATE > ['one', 'two', 'three', 'four'] < ';;'::['Animals']
      ```

      Produces these destination data:

      | one | two | three | four |
      |---|---|---|---|
      | Dogs | Cats | Fish | |
      | Cats | Bats | Hats | Mats |
      | Sharks | Crabs | | |
    """

    templates = ("SEPARATE > ['destination_field_1', 'destination_field_2', etc.] < 'by'::['source_field']",)
    examples = ("SEPARATE > ['new_1', 'new_2', 'new_3', 'new_4'] < ';;'::['separate_column']",)
    outputs = TextOutput.PER_FIELD

    def __init__(self):
        self.name = "SEPARATE"
        self.title = "Separate strings"
        self.description = (
            "Separate the text of one source field at a separator, with one part in each destination field."
        )
        self.structure = [MorphTerm.FIELDS]

    def validate(self, *, script: MorphScriptModel) -> bool:
        """Confirm that a script has a separator, one source field, and a destination field.

        Raises:
          ValueError: If it has no separator or destination field, or several source fields.
        """
        from whyqd.models import FindingModel

        names = FindingModel.listed([f"`{field.name}`" for field in script.source or []], limit=None)
        if not script.source_param:
            raise ValueError(
                (
                    f"`SEPARATE` of {names} has no separator. Write one before its source field, as `';'::['field']`. "
                    "[whyqd:action-structure]"
                )
            )
        if len(script.source or []) != 1:
            raise ValueError(
                (
                    f"`SEPARATE` reads {names}, but separates only one field. Write a single source field. "
                    "[whyqd:action-structure]"
                )
            )
        if not script.destination:
            raise ValueError(
                "`SEPARATE` has no destination field. Write one for each part, after `>`. [whyqd:action-structure]"
            )
        return True

    def transform(self, *, df: pl.DataFrame, script: MorphScriptModel) -> pl.DataFrame:
        """Add a column for each part, which is empty if a row has no such part.

        Raises:
          ValueError: If there are more or fewer destination fields than the most parts in any row, unless no row
            contains the separator.
        """
        import polars as pl

        destination, source, by = script.destination, script.source, script.source_param
        parts = df[source[0].name].str.split(by)
        most = parts.list.len().max() or 1
        if most > 1 and len(destination) != most:
            raise ValueError(
                (
                    f"`SEPARATE` separates `{source[0].name}` into up to {most} parts by `{by}`, but has "
                    f"{len(destination)} destination fields. Write one for each part. [whyqd:separate-parts]"
                )
            )
        texts = [parts.list.get(i, null_on_oob=True) for i in range(len(destination))]
        return df.with_columns(
            pl.when(text != "").then(text).alias(field.name) for text, field in zip(texts, destination, strict=True)
        )
