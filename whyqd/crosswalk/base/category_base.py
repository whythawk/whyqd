# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base.action import BaseAction
from whyqd.dtypes import ActionKind, FieldType
from whyqd.parsers.script import ScriptParser

if TYPE_CHECKING:
    import polars as pl
    from whyqd.models import CategoryActionModel, CategoryScriptModel, CategoryTermsModel, FieldModel


class BaseCategoryAction(BaseAction):
    """The base of an action that assigns a destination term by the terms in a source field.

    Each action defines its `name`, `title`, `description`, and `structure`, and its `templates` and `examples`. The
    `structure` is the kinds of source term it accepts: `unique`, for the field's own terms, and `boolean`, for whether
    a cell has a value.

    Examples:
      ```python
      "CATEGORISE > 'destination_field'::'destination_term' < 'source_field'::['source_term', 'source_term']"
      ```
    """

    kind = ActionKind.CATEGORY

    def __init__(self) -> None:
        self.parser = ScriptParser()
        self.name = ""
        self.title = ""
        self.description = ""
        self.structure = []

    @property
    def settings(self) -> CategoryActionModel:
        """The action's name, title, description, and structure, as a model."""
        from whyqd.models import CategoryActionModel

        action_settings = {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "structure": self.structure,
        }
        return CategoryActionModel(**action_settings)

    def parse(self, *, script: str) -> CategoryTermsModel:
        """Split a script into its terms, which are not yet validated against the schemas.

        Parameters:
          script: The action's script.

        Raises:
          ValueError: If it has no source field, source terms, destination field, or destination term.
        """
        from whyqd.models import CategoryTermsModel

        root = self.parser.get_split_terms(script=script, by=self.parser.SOURCE)
        if len(root) != 2:
            raise ValueError(
                f"`{self.name}` has no source field. Write one after `<`, as `'field'::['term']`. [whyqd:script-form]"
            )
        source_terms = self.parser.get_split_terms(script=root[1], by=self.parser.PARAMETER)
        if len(source_terms) != 2:
            raise ValueError(
                (
                    f"`{self.name}` has no source terms. Write them after its source field, as `'field'::['term']`, or "
                    "`'field'::[True]` for any value. [whyqd:script-form]"
                )
            )
        root = self.parser.get_split_terms(script=root[0], by=self.parser.DESTINATION)
        if len(root) != 2:
            raise ValueError(
                (
                    f"`{self.name}` has no destination field. Write one after `>`, as `'field'::'term'`. "
                    "[whyqd:script-form]"
                )
            )
        destination_terms = self.parser.get_split_terms(script=root[1], by=self.parser.PARAMETER)
        if len(destination_terms) != 2:
            raise ValueError(
                (
                    f"`{self.name}` has no destination term. Write one after the field, as `'field'::'term'`. "
                    "[whyqd:script-form]"
                )
            )
        return CategoryTermsModel(
            action=root[0],
            destination=destination_terms[0],
            category=destination_terms[1],
            source=source_terms[0],
            source_category=source_terms[1] if len(source_terms) == 2 else None,
        )

    def typed(self, field: FieldModel) -> bool:
        """Return whether a field has a type other than text, so that its values are coerced."""
        return bool(field.dtype) and field.dtype != FieldType.STRING.value

    def transform(self, *, df: pl.DataFrame, script: CategoryScriptModel) -> pl.DataFrame:
        """Assign the destination term to each row that contains one of the source terms.

        Any other row has the value an earlier action assigned, or the destination field's default. If the destination
        field is a list, the term, or an empty item, is added to each row's list. A term from a term list is written as
        the field's `termValue` specifies: by its IRI, code, or label.

        Parameters:
          df: The data so far.
          script: The parsed script, which has already been validated.

        Returns:
          The data, with the destination column added.
        """
        import polars as pl

        from whyqd.parsers.termlist import TermListParser

        destination, source, category, assigned = script.destination, script.source, script.category, script.assigned
        written = TermListParser().written
        listed = destination.dtype == FieldType.LIST.value
        held = destination.name in df.columns
        default = (
            written(field=destination, category=destination.constraints.default)
            if destination.constraints and destination.constraints.default
            else None
        )
        otherwise = pl.col(destination.name) if held and not listed else pl.lit(default)
        if len(assigned) == 1 and isinstance(assigned[0].name, bool):
            matched = self.present(df[source.name], source)
            matched = matched if assigned[0].name else ~matched
        else:
            matched = self.text(df[source.name], source).is_in([term.name for term in assigned])
        term = pl.when(matched).then(pl.lit(written(field=destination, category=category))).otherwise(otherwise)
        if listed:
            term = pl.concat_list([pl.col(destination.name), term] if held else [term])
        return df.with_columns(term.alias(destination.name))

    def present(self, values: pl.Series, field: FieldModel) -> pl.Series:
        """Return whether each cell has a value.

        In a field that is not text, zero and `False` do not count as values, unless the field has `zeroAsTrue`.
        """
        import polars as pl

        from whyqd.reading.reading import ReadingParser

        if not self.typed(field):
            return ~ReadingParser().is_blank(values.cast(pl.String))
        if values.dtype.is_float():
            values = values.fill_nan(None)
        held = values.is_not_null()
        if field.constraints and field.constraints.zeroAsTrue:
            return held
        if values.dtype == pl.Boolean:
            return held & values.fill_null(False)
        if values.dtype.is_numeric():
            return held & (values != 0).fill_null(False)
        return held

    def text(self, values: pl.Series, field: FieldModel) -> pl.Series:
        """Return a source field's values as text, to compare with the terms in a script."""
        import polars as pl

        from whyqd.reading.conformance import ConformanceParser

        if not self.typed(field):
            return values
        return values.map_elements(ConformanceParser().as_item, return_dtype=pl.String)
