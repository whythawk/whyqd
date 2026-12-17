# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.models import FieldModel, FindingModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaScriptModel


class Action(BaseSchemaAction):
    """This is the most common action, as many source and destination fields mean the same thing under different names.

    The values are coerced to the destination field's type. The source field does not change, so another action can use
    it too. To combine several source fields into one, use an action such as [`UNITE`](unite.md) or
    [`SELECT`](select.md).

    Examples:
      From these source data:

      | Country Name | 1960 |
      |---|---|
      | Aruba | 27526 |
      | Angola | 569222 |

      These actions:

      ```text
      RENAME > 'country_name' < ['Country Name']
      RENAME > 'population' < ['1960']
      ```

      Produce these destination data:

      | country_name | population |
      |---|---|
      | Aruba | 27526 |
      | Angola | 569222 |
    """

    templates = ("RENAME > 'destination_field' < ['source_field']",)
    examples = ("RENAME > 'occupant_name' < ['Primary Liable party name']",)
    maps_directly = True

    def __init__(self) -> None:
        super().__init__()
        self.name = "RENAME"
        self.title = "Rename"
        self.description = "Rename a source field as a destination field."
        self.structure = [FieldModel]

    def validate(self, *, destination: FieldModel | None, source: list) -> bool:
        """Confirm that a script has one source field.

        Raises:
          ValueError: If it has several, or something that is not a field.
        """
        super().validate(destination=destination, source=source)
        if len(source) > 1:
            # A nested script has no name of its own, only its action's
            names = [term.name if isinstance(term, FieldModel) else term.action.name for term in source]
            names = FindingModel.listed([f"`{name}`" for name in names], limit=None)
            raise ValueError(
                f"`RENAME` has {names}, but renames only one source field. Write an action for each, or use one that "
                "combines them. [whyqd:action-structure]"
            )
        return True

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        """Add a copy of the source column with the destination field's name."""
        import polars as pl

        return df.with_columns(pl.col(script.source[0].name).alias(script.destination.name))
