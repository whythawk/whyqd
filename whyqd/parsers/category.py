# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import difflib
from typing import TYPE_CHECKING

from whyqd.config.settings import settings
from whyqd.parsers.script import SchemaPairParser
from whyqd.parsers.termlist import TermListParser
from whyqd.models import CategoryModel, CategoryScriptModel, FindingModel

if TYPE_CHECKING:
    from whyqd.models import FieldModel
    from whyqd.crosswalk.base import BaseCategoryAction


class CategoryParser(SchemaPairParser):
    """The parser of a category action's script, `CATEGORISE` or `PIVOT_CATEGORIES`, each list flat:

        "CATEGORISE > 'destination'::'term' < 'source'::['source term', ...]"
        "CATEGORISE > 'destination'::'term' < 'source'::[True]"
        "PIVOT_CATEGORIES > 'destination' < 'source'::[row, ...]"

    A `CATEGORISE` assigns the source field's listed terms, or with a boolean term any value of its type, to one term
    of the destination field; each term is found in its own schema's field, which must hold categories.
    """

    def parse(self, *, script: str, action: BaseCategoryAction) -> CategoryScriptModel:
        """A category script's action, fields, and terms, each found in its schema.

        Returns:
          The script as parsed: the destination field and its term, the source field, and the source terms assigned and
          those left, or, for a pivot, the header rows.

        Raises:
          ValueError: If a field or term is not in its schema, a source field the action needs to hold categories
            holds none, or the destination writes a code its term lacks.
        """
        if not self.schema_source or not self.schema_destination:
            raise ValueError(self.SCHEMAS_MISSING)
        script = self.hexed_by_part(script=script)
        terms = action.parse(script=script)
        category, assigned, unassigned, rows = None, None, None, None
        # Get source and source category terms
        source = self.parser.get_literal(text=terms.source)
        source = self.get_category_field(term=source, is_source=True)
        # Get category terms from the field if the action.structure requires it
        if action.structure and (not source.constraints or not source.constraints.category):
            raise ValueError(
                (
                    f"Field `{source.name}` has no categories, so `{action.name}` cannot use its terms. Specify them in "
                    "its schema first. [whyqd:field-no-categories]"
                )
            )
        if terms.source_category:
            if action.structure:
                all_uniques = source.constraints.category
                assigned = []
                failed = []
                assigned_uniques = self.get_assigned_uniques(text=terms.source_category, action=action.name)
                for c in assigned_uniques:
                    category = self.get_schema_field_category(field=source, term=c, is_source=True)
                    if category:
                        assigned.append(category)
                    elif not category and isinstance(c, bool) and len(assigned_uniques) == 1:
                        # Coercing a column to a boolean field based on presence or absence of values
                        # Can't assign more than True or False
                        # Create a temporary category
                        assigned.append(CategoryModel(**{"name": c}))
                    else:
                        failed.append(c)
                    if failed:
                        raise ValueError(self.unknown_term(term=failed[0], field=source, is_source=True))
                unassigned = [c for c in all_uniques if c.uuid.hex not in assigned_uniques]
            else:
                rows = terms.source_category
        # Get destination column and assigned category term
        destination = self.parser.get_literal(text=terms.destination)
        destination = self.schema_destination.fields.get(name=destination)
        if terms.category:
            parsed_category = self.parser.get_literal(text=terms.category)
            category = self.get_schema_field_category(field=destination, term=parsed_category, is_source=False)
            if category is None:
                raise ValueError(self.unknown_term(term=parsed_category, field=destination, is_source=False))
            TermListParser().written(field=destination, category=category)
        return CategoryScriptModel(
            action=action.settings,
            destination=destination,
            source=source,
            category=category,
            assigned=assigned,
            unassigned=unassigned,
            rows=rows,
        )

    def get_schema_field_category(
        self, *, field: FieldModel, term: str, is_source: bool = True
    ) -> CategoryModel | None:
        """A field's term, by name or hex; where the field has none of that name, the term of that name from any
        field of its own schema, then of the other, mapped back to the field's own.

        Parameters:
          field: The field whose term is wanted.
          term: The term's name or hex.
          is_source: Whether the field is in the source schema, else the destination.
        """
        if not field:
            return None
        schema = self.schema_destination
        alt_schema = self.schema_source
        if is_source:
            schema = self.schema_source
            alt_schema = self.schema_destination
        category = schema.fields.get_category(name=field.uuid.hex, category=term)
        # Disambiguation step ...
        if not category:
            # Any schema field
            for schema_field in schema.fields.get_all():
                if schema_field.constraints and schema_field.constraints.category:
                    category = schema.fields.get_category(name=schema_field.uuid.hex, category=term)
                    if category:
                        category = schema.fields.get_category(name=field.uuid.hex, category=category.name)
                        break
        if not category:
            # Any alt schema field
            for schema_field in alt_schema.fields.get_all():
                if schema_field.constraints and schema_field.constraints.category:
                    category = alt_schema.fields.get_category(name=schema_field.uuid.hex, category=term)
                    if category:
                        category = schema.fields.get_category(name=field.uuid.hex, category=category.name)
                        break
        return category

    def get_category_field(self, *, term: str, is_source: bool = True) -> FieldModel:
        """The field a category term names, from its own schema, since its terms must come from that field even where
        both schemas have a field of the name.

        Parameters:
          term: The field's name or hex.
          is_source: Whether to find it in the source schema, else the destination.

        Raises:
          ValueError: If its schema has no such field.
        """
        schema = self.schema_source if is_source else self.schema_destination
        field = schema.fields.get(name=term)
        if not field:
            raise ValueError(
                (
                    f"`{term}` is not a field of the {self.role(is_source)} schema. Use one of its fields. "
                    "[whyqd:field-unknown]"
                )
            )
        return field

    def hexed_by_part(self, *, script: str) -> str:
        """The script with each part's names as hexes, as `ScriptParser.get_hexed_script` gives them: the destination
        field and its categories from the destination schema, the source field and its categories from the source."""
        d, s, p = self.parser.DESTINATION, self.parser.SOURCE, self.parser.PARAMETER
        masked, names = self.parser.masked(script=script, names=self.names)
        root_split = self.parser.get_split_terms(script=masked, by=d, maxsplit=1)
        action = root_split[0].strip()
        # ['ACTION', "DESTINATION < SOURCE"] => ["DESTINATION", "SOURCE"]
        hexing_script = self.parser.get_split_terms(script=root_split[-1], by=s, maxsplit=1)
        # ["DESTINATION", "SOURCE"] => ["DESTINATION_FIELD", "DESTINATION_CATEGORY"],
        #   ["SOURCE_FIELD", "SOURCE_CATEGORIES"]
        if not len(hexing_script) == 2:
            raise ValueError(
                (
                    f"`{action}` has no `<` before its source field. Write one, as `> 'field'::'term' < "
                    "'field'::['term']`. [whyqd:script-form]"
                )
            )
        source_script = self.parser.get_split_terms(script=hexing_script[1], by=p, maxsplit=1)
        hexing_script = self.parser.get_split_terms(script=hexing_script[0], by=p, maxsplit=1)
        source_script = [self.parser.unmasked(text=part, names=names) for part in source_script]
        hexing_script = [self.parser.unmasked(text=part, names=names) for part in hexing_script]

        def field_name(term: str) -> str:
            return term.strip()[1:-1]

        def hexing_categories(field: FieldModel | None) -> list:
            return field.constraints.category if field and field.constraints and field.constraints.category else []

        destination_field = self.schema_destination.fields.get(name=field_name(hexing_script[0]))
        if not destination_field:
            raise ValueError(self.unknown(action=action, name=field_name(hexing_script[0]), is_source=False))
        source_field = self.schema_source.fields.get(name=field_name(source_script[0]))
        if not source_field:
            raise ValueError(self.unknown(action=action, name=field_name(source_script[0]), is_source=True))
        destination_terms = [[destination_field], hexing_categories(destination_field)][: len(hexing_script)]
        source_terms = [[source_field], hexing_categories(source_field)][: len(source_script)]
        destination = [
            self.parser.get_hexed_script(script=x, fields=f)
            for x, f in zip(hexing_script, destination_terms, strict=True)
        ]
        source = [
            self.parser.get_hexed_script(script=x, fields=f) for x, f in zip(source_script, source_terms, strict=True)
        ]
        return f"{root_split[0]} {d} {p.join(destination)} {s} {p.join(source)}"

    def unknown_term(self, *, term: str | bool, field: FieldModel, is_source: bool) -> str:
        """The error for a term a field lacks: the field's terms, where they are few; of many, those spelt nearest to
        it, in any case, and how many there are."""
        names = [str(category.name) for category in field.constraints.category]
        if len(names) <= settings.REPORT_TERMS:
            known = f"whose terms are {FindingModel.listed([f'`{name}`' for name in names], limit=None)}"
        else:
            by_spelling = {name.casefold(): name for name in names}
            near = difflib.get_close_matches(str(term).casefold(), by_spelling, n=settings.REPORT_TERMS)
            nearest = FindingModel.listed([f"`{by_spelling[name]}`" for name in near], limit=None)
            known = f"which has {len(names)}, " + (f"the nearest {nearest}" if near else "none spelt like it")
        return (
            f"`{term}` is not a term of {self.role(is_source)} field `{field.name}`, {known}. Use one of them. "
            "[whyqd:category-unknown]"
        )

    def unknown(self, *, action: str, name: str, is_source: bool) -> str:
        """The error for a field a script names that its schema lacks."""
        role = self.role(is_source)
        return (
            f"`{action}` refers to {role} field `{name}`, which is not in the {role} schema. Use one of its "
            "fields. [whyqd:field-unknown]"
        )

    def role(self, is_source: bool) -> str:
        """The schema a term belongs to, as a message names it."""
        return "source" if is_source else "destination"

    def get_assigned_uniques(self, *, text: str, action: str) -> list[str]:
        """The terms of a flat bracketed list, each as its literal.

        Raises:
          ValueError: If the terms are not in brackets, or the list is nested.
        """
        terms = list(self.parser.generate_contents(text=text))
        if not terms:
            raise ValueError(
                f"`{action}` has no source terms. Write them in brackets, as `'field'::['term']`. [whyqd:script-form]"
            )
        if len(terms) != 1:
            raise ValueError(self.flat_only(action=action))
        return [
            self.parser.get_literal(text=t)
            for t in self.parser.get_split_terms(script=terms[0][1], by=self.parser.TERMS, maxsplit=-1)
        ]
