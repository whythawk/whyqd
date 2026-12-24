# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING
from uuid import UUID

from whyqd.crud.base import CRUDBase
from whyqd.models import FieldModel, ConstraintsModel, CategoryModel
from whyqd.dtypes import FieldType
from whyqd.parsers.keys import KeyParser

if TYPE_CHECKING:
    import polars as pl


class CRUDField(CRUDBase[FieldModel]):
    """The fields of a schema, as `schema.fields`: add, change, and remove them.

    A [SchemaDefinition](schema.md) creates this for you. The order of the fields is the order of the columns in your
    destination data.

    Parameters:
      model: The fields' class, [FieldModel][whyqd.models.FieldModel].

    Examples:
      ```python
      import whyqd as qd

      schema = qd.SchemaDefinition()
      schema.set(schema={"name": "urban_population"})
      fields = schema.fields
      fields.add_multi(
          terms=[
              {
                  "name": "country_code",
                  "title": "Country code",
                  "type": "string",
                  "description": "The country's three-letter ISO 3166-1 code.",
                  "constraints": {"required": True},
              },
              {"name": "year", "type": "year"},
              {"name": "population", "type": "integer"},
          ]
      )
      ```
    """

    TERMS_FORM = (
        "The `terms` for field `{name}` are not a Polars dataframe, one of its columns, or a list. Convert a pandas "
        "dataframe to Polars. [whyqd:terms-form]"
    )

    def get_required(self) -> list[FieldModel]:
        """Return the fields that are required, in which every row must have a value."""
        return [f for f in self.multi if f.constraints and f.constraints.required]

    def get_constraints(self, *, name: str | UUID) -> ConstraintsModel | None:
        """Return a field's constraints.

        Parameters:
          name: The field's name, or its UUID.

        Returns:
          The constraints' model, or `None` if the field has none.

        Raises:
          ValueError: If there is no such field.
        """
        return self.found(name=name).constraints

    def found(self, *, name: str | UUID) -> FieldModel:
        """Return a field by its name or UUID, or raise an error if there is none.

        Raises:
          ValueError: If there is no such field.
        """
        field = self.get(name=name)
        if not field:
            raise ValueError(f"The schema has no field `{name}`. Correct the name. [whyqd:term-missing]")
        return field

    def set_constraints(self, *, name: str | UUID, constraints: dict | None) -> None:
        """Set a field's constraints, replacing only those you specify.

        Parameters:
          name: The field's name, or its UUID.
          constraints: A dictionary conforming to the [ConstraintsModel][whyqd.models.ConstraintsModel]. `None` removes
            every constraint.

        Raises:
          ValueError: If there is no such field, or a constraint is invalid.

        Examples:
          ```python
          fields.set_constraints(name="population", constraints={"minimum": 0})
          print(fields.get_constraints(name="population").minimum)
          ```

          ```text
          0
          ```
        """
        old_constraints = self.get_constraints(name=name)
        if not constraints:
            old_constraints = None
        else:
            KeyParser().check(kind=ConstraintsModel, source=constraints, within=f"field `{name}`'s `constraints`")
            new_constraints = ConstraintsModel(**constraints)
            if old_constraints:
                old_constraints = old_constraints.model_copy(update=new_constraints.model_dump(exclude_unset=True))
            else:
                old_constraints = new_constraints
        self.get(name=name).constraints = old_constraints

    def set_categories(
        self,
        *,
        name: str,
        terms: pl.DataFrame | pl.Series | list[str] | None = None,
        as_bool: bool = False,
        has_list: bool = False,
        zero_as_true: bool = False,
    ) -> None:
        """Derive a field's categories from a column, so that an action can assign each of its terms.

        Parameters:
          name: The field's name.
          terms: The source data, as `get_data` returns them, in which the field's column is found by name, or one
            column. Each different term becomes a category, in the order it first appears. Or a list of terms, with each
            term only once.
          as_bool: Set the categories to `True` and `False` instead, so that `CATEGORISE` can assign `True` to any row
            that has a value, whatever it is.
          has_list: Each cell is a list of terms, so derive a category from each term in the lists. The field's type
            becomes `list`.
          zero_as_true: With `as_bool`, count zero as a value. Only for a `number` or an `integer`.

        Raises:
          ValueError: If there is no such field, its categories are those of a term list, or a term is repeated.
          TypeError: If `terms` is anything else, such as a pandas dataframe.

        Examples:
          ```python
          fields.set_categories(name="country_code", terms=["ABW", "AFG"])
          categories = fields.get_constraints(name="country_code").category
          print([category.name for category in categories])
          ```

          ```text
          ['ABW', 'AFG']
          ```
        """
        import polars as pl

        field = self.found(name=name)
        if field.termList:
            raise ValueError(
                (
                    f"Field `{name}` derives its categories from term list `{field.termList.source}`, so they cannot be "
                    "set here. Reference another term list, or remove its `termList`. [whyqd:categories-from-list]"
                )
            )
        if not as_bool and not isinstance(terms, (pl.DataFrame, pl.Series, list)):
            raise TypeError(self.TERMS_FORM.format(name=name))
        if not field.constraints:
            field.constraints = ConstraintsModel()
        if as_bool:
            field.constraints.category = [CategoryModel(**{"name": term}) for term in [True, False]]
            if zero_as_true:
                # Assigned whole, so that the field validates that its type can be zero
                field.constraints = field.constraints.model_copy(update={"zeroAsTrue": True})
        else:
            if not isinstance(terms, list):
                column = terms[name] if isinstance(terms, pl.DataFrame) else terms
                terms = column.unique(maintain_order=True).to_list()
            if has_list or field.dtype == FieldType.LIST:
                field.dtype = FieldType.LIST
                items = (item for term in terms for item in (term if isinstance(term, list) else [term]))
                terms = list(dict.fromkeys(items))
            field.constraints.category = [CategoryModel(**{"name": term}) for term in terms if term is not None]

    def source_terms(self, *, name: str, terms: pl.DataFrame | pl.Series | list) -> dict[bool | str, int]:
        """Count each source term in a column, to review them before you set them as categories.

        The counts are not saved in the schema, as they describe the data, not the field.

        Parameters:
          name: The field's name.
          terms: The source data, as `get_data` returns them, or one column, or a list of cells. If the field's type is
            `list`, each term in a list is counted.

        Returns:
          The number of cells that contain each source term, in the order the terms first appear.

        Raises:
          ValueError: If there is no such field.
          TypeError: If `terms` is anything else, such as a pandas dataframe.

        Examples:
          ```python
          print(fields.source_terms(name="country_code", terms=["ABW", "AFG", "ABW"]))
          ```

          ```text
          {'ABW': 2, 'AFG': 1}
          ```
        """
        import polars as pl

        field = self.found(name=name)
        if not isinstance(terms, (pl.DataFrame, pl.Series, list)):
            raise TypeError(self.TERMS_FORM.format(name=name))
        if isinstance(terms, pl.DataFrame):
            column = terms[name]
        else:
            column = terms if isinstance(terms, pl.Series) else pl.Series(name, terms)
        if field.dtype == FieldType.LIST:
            column = column.explode()
        counts = column.drop_nulls().to_frame().group_by(column.name, maintain_order=True).len()
        return dict(counts.iter_rows())

    def get_category(self, *, name: str, category: bool | str) -> CategoryModel | None:
        """Return one of a field's categories.

        Parameters:
          name: The field's name.
          category: The category's name or UUID, or, if it is from a term list, its IRI or code.

        Returns:
          The category's model, or `None` if the field has no such category.

        Raises:
          ValueError: If there is no such field, or the field has no categories. A `boolean` field always has `True` and
            `False`.
        """
        if self.multi:
            field = self.found(name=name)
            constraints = field.constraints
            is_boolean = field.dtype == FieldType.BOOLEAN.value
            field_categories = constraints.category if constraints else None
            if not field_categories:
                if isinstance(category, bool):
                    if not is_boolean:
                        raise ValueError(
                            f"Field `{field.name}` is `{field.dtype}`, so `{category}` is not one of its terms. "
                            "Change its type to `boolean`, or assign a term its schema specifies. "
                            "[whyqd:field-not-boolean]"
                        )
                    # A boolean's categories are always `True` and `False`, so its schema need not specify them
                    return CategoryModel(name=category)
                if is_boolean:
                    raise ValueError(
                        f"Field `{field.name}` is a boolean, whose terms are `True` and `False`, written without "
                        f"quotes. Write `'{field.name}'::True` or `'{field.name}'::False`. [whyqd:term-boolean]"
                    )
                raise ValueError(
                    (
                        f"Field `{field.name}` has no categories. Specify them in its schema first. "
                        "[whyqd:field-no-categories]"
                    )
                )
            return next((f for f in field_categories if category in (f.name, f.uuid.hex, f.iri, f.code)), None)
        return None
