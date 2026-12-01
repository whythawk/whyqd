# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.dtypes import TextOutput

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaStepModel


class Action(BaseSchemaAction):
    """
    Add a new field to the dataframe, populated with a single value.

    !!! tip "Script template"
        ```python
        "NEW > 'destination_field' < ['value']"
        ```

        Where `value` is a unique `string` value which will be assigned to the entire column. This is useful where data form
        part of a series and each transformed dataset will be concatenated into a single larger table. This can function as
        a grouping identifier. The value is the step's alone: the destination field keeps what its schema declares.

    !!! example
        ```python
        "NEW > 'la_code' < ['E06000044']"
        ```
    """

    outputs = TextOutput.ONE
    takes_value = True
    native = True

    def __init__(self) -> None:
        super().__init__()
        self.name = "NEW"
        self.title = "New"
        self.description = "Create a new field and assign a set value."
        self.structure = ["value"]

    def transform(self, *, df: pl.DataFrame, step: SchemaStepModel) -> pl.DataFrame:
        import polars as pl

        return df.with_columns(pl.lit(step.value).alias(step.destination.name))
