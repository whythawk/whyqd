# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction
from whyqd.dtypes import MorphTerm, TextOutput

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphScriptModel


class Action(BaseMorphAction):
    """`'by'` can be any text but `::`, which the script itself uses. A cell that splits into more parts than there are
    destinations is an error. `SEPARATE > ['new_1', 'new_2', 'new_3', 'new_4'] < ';;'::['separate_column']` will
    transform:

    | ID | separate_column         |
    |:---|:------------------------|
    | 2  | Dogs;;Cats;;Fish        |
    | 3  | Cats;;Bats;;Hats;;Mats  |
    | 4  | Sharks;;Crabs           |

    Into:

    | ID | separate_column         | new_1 | new_2 | new_3 | new_4 |
    |:---|:------------------------|:------|:------|:------|:------|
    | 2  | Dogs;;Cats;;Fish        |Dogs   | Cats  | Fish  |       |
    | 3  | Cats;;Bats;;Hats;;Mats  |Cats   | Bats  | Hats  | Mats  |
    | 4  | Sharks;;Crabs           |Sharks | Crabs |       |       |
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
        """Whether the script gives a separator and a single source to split.

        Raises:
          ValueError: If it gives no separator, or more than one source.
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
        return True

    def transform(self, *, df: pl.DataFrame, script: MorphScriptModel) -> pl.DataFrame:
        """The source split by `by`, as written, each part into its destination in order, a null where the part is
        empty or the cell has no such part; a null passes through as a null in every destination. A source with one
        part at most is left unsplit, its destinations unwritten. The action's separator and single source are checked
        as it is written, by `validate`.

        Raises:
          ValueError: If its destinations do not number the most parts a cell splits into.
        """
        import polars as pl

        destination, source, by = script.destination or [], script.source, script.source_param
        parts = df[source[0].name].str.split(by)
        most = parts.list.len().max() or 1
        if most == 1:
            return df
        if len(destination) != most:
            raise ValueError(
                (
                    f"`SEPARATE` separates `{source[0].name}` into up to {most} parts by `{by}`, but has "
                    f"{len(destination)} destination fields. Write one for each part. [whyqd:separate-parts]"
                )
            )
        texts = [parts.list.get(i, null_on_oob=True) for i in range(most)]
        return df.with_columns(
            pl.when(text != "").then(text).alias(field.name) for text, field in zip(texts, destination, strict=True)
        )
