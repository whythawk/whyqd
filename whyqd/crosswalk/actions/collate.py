# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.models import ModifierModel, FieldModel

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import SchemaStepModel


class Action(BaseSchemaAction):
    """The order of the sources is the order of the items, and `~` holds a place with an empty item. Collating several
    corresponding columns (a date, a description, and a value for each of four reliefs, say) gives arrays of the same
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
            "Collate source fields, in order, into an array in a destination field, a missing value kept as an empty "
            "item."
        )
        self.structure = [ModifierModel, FieldModel]

    @property
    def modifiers(self) -> list[ModifierModel]:
        return [ModifierModel(**{"name": "~", "title": "Spacer"})]

    def validate(self, *, destination: FieldModel, source: list) -> bool:
        """
        Validate that script source structure conforms to the ACTION structure.

        Returns
        -------
        bool
        """
        if not isinstance(source, list):
            raise ValueError(f"Action source script does not conform to required structure. ({source})")
        for term in source:
            # Loops through the phrasing of the structure, and checks that each term is as expected
            # does not check that the actual terms match, though
            if isinstance(term, tuple(self.structure)):
                continue
            else:
                raise ValueError(
                    f"Source structure ({term}) doesn't conform to ACTION structure requirements ({self.structure})."
                )
        return True

    def transform(self, *, df: pl.DataFrame, step: SchemaStepModel) -> pl.DataFrame:
        """A list a row of each source's value in order, a spacer's as an empty item, a list source's items in place,
        after any the destination already holds. A list holds one type, so sources of several are collated as text."""
        import polars as pl

        destination = step.destination.name
        names = [destination] if destination in df.columns else []
        names += [term.name if isinstance(term, FieldModel) else None for term in step.source]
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
        """A term's values, or a list's items, as the text a destination array holds them as."""
        import polars as pl

        from whyqd.reading.conformance import ConformanceParser

        array = ConformanceParser()
        if isinstance(dtype, pl.List):
            return term.map_elements(
                lambda items: [None if array.is_null(i) else array.as_item(i) for i in items],
                return_dtype=pl.List(pl.String),
            )
        return term.map_elements(array.as_item, return_dtype=pl.String)
