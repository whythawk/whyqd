# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.models import ModifierModel, FieldModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaScriptModel


class Action(BaseSchemaAction):
    """The items are in the order of the source fields. Write `~` for an item that is always empty.

    If an earlier action has already created the list, the items are added to it. If the source fields have different
    types, every item is text.

    This is useful for related columns, such as a date, a description, and an amount for each of four reliefs. Collate
    each set into a list of four items, and you can then pivot all the lists together, to one row for each relief, with
    Polars' `explode`:

    ```python
    df = transform.data.explode(["relief_date", "relief_description", "relief_amount"])
    ```

    Examples:
      From these source data:

      | Mandatory | Discretionary |
      |---|---|
      | 800 | 200 |
      | 500 | |

      This action:

      ```text
      COLLATE > 'amounts' < ['Mandatory', 'Discretionary', ~]
      ```

      Produces these destination data:

      | amounts |
      |---|
      | ['800', '200', None] |
      | ['500', None, None] |
    """

    templates = ("COLLATE > 'destination_field' < ['source_field', ~, 'source_field', etc.]",)
    examples = (
        "COLLATE > 'laReliefExemptionAmount' < ['Mandatory Relief Amount', 'Discretionary Relief Amount', "
        "'Additional Relief Amount', 'Small Business Rate Relief Amount']",
        "COLLATE > 'laReliefExemptionAmount' < ['Mandatory Relief Amount', ~, 'Additional Relief Amount']",
    )

    def __init__(self) -> None:
        super().__init__()
        self.name = "COLLATE"
        self.title = "Collate"
        self.description = (
            "Collate source fields, in order, into a list in a destination field, with a missing value as an "
            "empty item."
        )
        self.structure = [ModifierModel, FieldModel]

    @property
    def modifiers(self) -> list[ModifierModel]:
        """The modifier `~`."""
        return [ModifierModel(**{"name": "~", "title": "Spacer"})]

    def validate(self, *, destination: FieldModel, source: list) -> bool:
        """Confirm that each source term is a field, a nested script, or `~`, in any order.

        Raises:
          ValueError: If a term is a list.
        """
        from whyqd.models import SchemaScriptModel

        for term in source:
            if not isinstance(term, (*self.structure, SchemaScriptModel)):
                raise ValueError(
                    (
                        "`COLLATE` contains a list where it accepts a field, a nested script, or `~`. Write each term on its "
                        "own. [whyqd:action-structure]"
                    )
                )
        return True

    def transform(self, *, df: pl.DataFrame, script: SchemaScriptModel) -> pl.DataFrame:
        """Add a column with a list in each row, after any items the destination already has.

        A source field that is itself a list adds each of its items.
        """
        import polars as pl

        destination = script.destination.name
        names = [destination] if destination in df.columns else []
        names += [term.name if isinstance(term, FieldModel) else None for term in script.source]
        terms = [pl.col(name) if name else pl.lit(None) for name in names]
        kinds = {self.item_type(df.schema[name]) for name in names if name} - {pl.Null}
        if len(kinds) > 1:
            terms = [
                self.as_text(term, df.schema[name] if name else pl.Null)
                for term, name in zip(terms, names, strict=True)
            ]
        return df.with_columns(pl.concat_list(terms).alias(destination))

    def item_type(self, dtype: pl.DataType) -> pl.DataType:
        """Return the type of a list's items, or the type itself if it is not a list."""
        import polars as pl

        return dtype.inner if isinstance(dtype, pl.List) else dtype

    def as_text(self, term: pl.Expr, dtype: pl.DataType) -> pl.Expr:
        """Return a source field's values, or a list's items, as the text of an item in a destination list."""
        import polars as pl

        from whyqd.reading.conformance import ConformanceParser

        listed = ConformanceParser()
        if isinstance(dtype, pl.List):
            return term.map_elements(
                lambda items: [None if listed.is_null(i) else listed.as_item(i) for i in items],
                return_dtype=pl.List(pl.String),
            )
        return term.map_elements(listed.as_item, return_dtype=pl.String)
