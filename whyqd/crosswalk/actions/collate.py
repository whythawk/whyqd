# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.models import ModifierModel, FieldModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaScriptModel


class Action(BaseSchemaAction):
    """The order of the sources is the order of the items, and `~` holds a place with an empty item. Collating several
    corresponding columns (a date, a description, and a value for each of four reliefs, say) gives lists of the same
    length, which a table pivots together into rows by Polars' `explode`, each relief its own row:

    ```python
    "CATEGORISE > 'laReliefExemptionType'::'mandatory' < 'Mandatory Relief Code'::['MANDATORY 80%']"
    "CATEGORISE > 'laReliefExemptionType'::'discretionary' < 'Discretionary Relief Code'::['20%']"
    df = df.explode(["laReliefExemptionType", "laReliefExemptionAmount"])
    ```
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
        return [ModifierModel(**{"name": "~", "title": "Spacer"})]

    def validate(self, *, destination: FieldModel, source: list) -> bool:
        """Whether each source term is a field, a nested script, or a spacer, in any order and number, unlike the
        structure's fixed groups that other actions read.

        Raises:
          ValueError: If a term is a list of terms, which a collation cannot hold.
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
        """A list a row of each source's value in order, a spacer's as an empty item, a list source's items in place,
        after any the destination already holds. A list holds one type, so sources of several are collated as text."""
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
        """The type of a column's items: a list's inner type, else its own."""
        import polars as pl

        return dtype.inner if isinstance(dtype, pl.List) else dtype

    def as_text(self, term: pl.Expr, dtype: pl.DataType) -> pl.Expr:
        """A term's values, or a list's items, as the text a destination list holds them as."""
        import polars as pl

        from whyqd.reading.conformance import ConformanceParser

        listed = ConformanceParser()
        if isinstance(dtype, pl.List):
            return term.map_elements(
                lambda items: [None if listed.is_null(i) else listed.as_item(i) for i in items],
                return_dtype=pl.List(pl.String),
            )
        return term.map_elements(listed.as_item, return_dtype=pl.String)
