# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction
from whyqd.dtypes import TextOutput

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import MorphStepModel


class Action(BaseMorphAction):
    """Separate the string values in a single column into any number of new columns on a specified key.

    !!! tip "Script template"
        ```python
        "SEPARATE > ['destination_field_1', 'destination_field_2', etc. ] < 'by'::['source_field']"
        ```

        Where `'by'` can be any `string` with one **MAJOR** caveat. Since `::` is used in the query, you **cannot** use
        it for separating.

    !!! example
        ```python
        "SEPARATE > ['new_1', 'new_2', 'new_3', 'new_4'] < ';;'::['separate_column']"
        ```

        Will transform:

        | ID | separate_column         |
        |:---|:------------------------|
        | 2  | Dogs;;Cats;;Fish        |
        | 3  | Cats;;Bats;;Hats;;Mats  |
        | 4  | Sharks;;Crabs           |

        Bitwise into each destination field. If more fields are required than are assigned, will raise an error.

        | ID | separate_column         | new_1 | new_2 | new_3 | new_4 |
        |:---|:------------------------|:------|:------|:------|:------|
        | 2  | Dogs;;Cats;;Fish        |Dogs   | Cats  | Fish  |       |
        | 3  | Cats;;Bats;;Hats;;Mats  |Cats   | Bats  | Hats  | Mats  |
        | 4  | Sharks;;Crabs           |Sharks | Crabs |       |       |

        You will need a different strategy if separation results in more categories than you have destination fields for.
    """

    outputs = TextOutput.PER_FIELD
    native = True

    def __init__(self):
        self.name = "SEPARATE"
        self.title = "Separate strings"
        self.description = (
            "Separate the string values in a single column into any number of new columns on a specified key."
        )
        self.structure = ["fields"]

    def transform(self, *, df: pl.DataFrame, step: MorphStepModel) -> pl.DataFrame:
        """The source split by `by`, as written, each part into its destination in order, a cell with fewer parts
        empty in the rest; a null passes through as a null in every destination. A source with one part at most is
        left unsplit, its destinations unwritten.

        Raises:
          ValueError: If the step gives no separator, or more than one source, or its destinations do not number the
            most parts a cell splits into.
        """
        from whyqd.models import FindingModel

        destination, source, by = step.destination or [], step.source, step.source_param
        names = FindingModel.listed([f"`{field.name}`" for field in source], limit=None)
        if not by:
            raise ValueError(
                f"`SEPARATE` of {names} gives no separator. Write one before its source, as `';'::['field']`. "
                "[whyqd:step-structure]"
            )
        if len(source) != 1:
            raise ValueError(
                f"`SEPARATE` reads {names}, but splits one field. Name a single source. [whyqd:step-structure]"
            )
        parts = df[source[0].name].str.split(by)
        most = parts.list.len().max() or 1
        if most == 1:
            return df
        if len(destination) != most:
            raise ValueError(
                f"`SEPARATE` splits `{source[0].name}` into up to {most} parts by `{by}`, but names {len(destination)} "
                "destinations. Name one for each part. [whyqd:separate-parts]"
            )
        return df.with_columns(
            parts.list.get(i, null_on_oob=True).alias(field.name) for i, field in enumerate(destination)
        )
