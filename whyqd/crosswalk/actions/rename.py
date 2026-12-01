# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.models import FieldModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaStepModel


class Action(BaseSchemaAction):
    """
    Take the source field's values as the destination field's. The source stays as read, for any later step.

    !!! tip "Script template"
        ```python
        "RENAME > 'destination_field' < ['source_field']"
        ```

        Where only the first `source_field` will be used.

    This - ideally - is the most commonly-used script action as many source and destination fields have the same intention
    but different names.

    !!! example
        ```python
        "RENAME > 'occupant_name' < ['Primary Liable party name']"
        ```
    """

    maps_directly = True
    native = True

    def __init__(self) -> None:
        super().__init__()
        self.name = "RENAME"
        self.title = "Rename"
        self.description = (
            "Rename an existing field to conform to a schema name. Only valid where a single field is provided."
        )
        self.structure = [FieldModel]

    def transform(self, *, df: pl.DataFrame, step: SchemaStepModel) -> pl.DataFrame:
        import polars as pl

        return df.with_columns(pl.col(step.source[0].name).alias(step.destination.name))
