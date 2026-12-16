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
    """A category action sets a destination field's category from a source field's values. Each sets `name`, `title`,
    `description`, and `structure`: `boolean`, a term that is `True` or `False`, set by whether a cell holds a value;
    `unique`, terms set by the source's own.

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
        """The action as a definition saves it: its name, title, description, and structure."""
        from whyqd.models import CategoryActionModel

        action_settings = {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "structure": self.structure,
        }
        return CategoryActionModel(**action_settings)

    def parse(self, *, script: str) -> CategoryTermsModel:
        """A script of the form `"ACTION > 'destination'::term < 'source'::[term, ...]"` split into its terms as
        written, each found in its schema later.

        Parameters:
          script: An action script.

        Raises:
          ValueError: If the source, its terms, the destination, or the destination's term is missing.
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
        """Whether a field declares a type other than text, so its cells are read as that type."""
        return bool(field.dtype) and field.dtype != FieldType.STRING.value

    def transform(self, *, df: pl.DataFrame, script: CategoryScriptModel) -> pl.DataFrame:
        """The table with the destination's term set wherever the source holds an assigned term, or, where the one
        assigned term is a boolean, wherever the source holds a value or not; elsewhere the destination's default, or
        what the column already held. A destination of type `list` gains the term, or nothing, in each row's list. A
        term from a list is written as its field's `termValue` names: its IRI, code, or label.

        Parameters:
          df: The table.
          script: The action's script as parsed.

        Returns:
          The table, the destination written.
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
        """Whether each cell holds a value: a blank never does, nor, in a typed field, a zero or `False`, unless the
        field's `zeroAsTrue` counts them."""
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
        """A source's cells as its terms are written: a typed field's each rendered as a destination list holds it."""
        import polars as pl

        from whyqd.reading.conformance import ConformanceParser

        if not self.typed(field):
            return values
        return values.map_elements(ConformanceParser().as_item, return_dtype=pl.String)
