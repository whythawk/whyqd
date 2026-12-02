# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseMorphAction
from whyqd.dtypes import TextOutput

if TYPE_CHECKING:
    import pandas as pd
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

    def __init__(self):
        self.name = "SEPARATE"
        self.title = "Separate strings"
        self.description = (
            "Separate the string values in a single column into any number of new columns on a specified key."
        )
        self.structure = ["fields"]

    def transform(self, *, df: pd.DataFrame, step: MorphStepModel) -> pd.DataFrame:
        import pandas as pd

        destination, source, source_param = step.destination, step.source, step.source_param
        # separateting indefinite numbers of items
        # https://stackoverflow.com/a/50459986/295606
        # https://stackoverflow.com/a/39358924/295606
        # https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.Series.str.extract.html
        if not source_param:
            raise ValueError("SEPARATE action did not receive an expected separate-by parameter.")
        if len(source) != 1:
            raise ValueError("SEPARATE action should have only a single source field for separating.")
        # A null holds no parts, so it passes through as a null in every destination
        parts = [len(x.split(source_param)) for x in df[source[0].name] if not pd.isna(x)]
        num_columns = max(parts, default=1)
        if num_columns == 1:
            return df
        if not isinstance(destination, list) or num_columns != len(destination):
            raise ValueError(
                f"SEPARATE action needs to separate {num_columns} columns by received {len(destination)} for destination."
            )
        new_columns = [c.name for c in destination]
        df[new_columns] = df[source[0].name].str.split(source_param, expand=True, regex=False)
        return df
