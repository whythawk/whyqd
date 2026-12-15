# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING
from uuid import UUID

from whyqd.crud.base import CRUDBase
from whyqd.models import FieldModel, ConstraintsModel, CategoryModel
from whyqd.dtypes import FieldType

if TYPE_CHECKING:
    import polars as pl


class CRUDField(CRUDBase[FieldModel]):
    """Create, Read, Update and Delete Field Models. Usually instantiated as part of a
    [SchemaDefinition](schema.md) and accessed as `.fields`.

    [Base CRUD operations](basecrud.md) are common for both `CRUDField` and `CRUDAction`.

    Examples:
      ```python
      import whyqd as qd

      schema: qd.models.SchemaModel = {
          "name": "urban_population",
          "title": "Urban population",
          "description": "People living in urban areas, as national statistical offices define them.",
      }
      fields: list[qd.models.FieldModel] = [
          {
              "name": "indicator_code",
              "title": "Indicator Code",
              "type": "string",
              "description": "World Bank code reference for Indicator Name.",
              "constraints": {"required": True},
          },
          {
              "name": "country_name",
              "title": "Country Name",
              "type": "string",
              "description": "Official country names.",
              "constraints": {"required": True},
          },
          {
              "name": "country_code",
              "title": "Country Code",
              "type": "string",
              "description": "UN ISO 3-letter country code.",
              "constraints": {"required": True},
          },
          {
              "name": "indicator_name",
              "title": "Indicator Name",
              "type": "string",
              "description": "Indicator described in the data series.",
              "constraints": {"required": True},
          },
          {
              "name": "year",
              "title": "Year",
              "type": "year",
              "description": "Year of release.",
              "constraints": {"required": True},
          },
          {
              "name": "values",
              "title": "Values",
              "type": "number",
              "description": "Value for the Year and Indicator Name.",
              "constraints": {"required": True},
          },
      ]
      schema_destination = qd.SchemaDefinition()
      schema_destination.set(schema=schema)
      schema_destination.fields.add_multi(terms=fields)
      ```

    Parameters:
      model: The Pydantic model on which CRUD operations are based.
    """

    def get_required(self) -> list[FieldModel]:
        """Return a list of all required fields.

        Returns:
          A list of required fields.
        """
        return [f for f in self.multi if f.constraints and f.constraints.required]

    def get_constraints(self, *, name: str | UUID) -> ConstraintsModel | None:
        """Get the constraint parameters for a specific field defined in this schema, called by a unique
        `name` already in the schema.

        Parameters:
          name: Specific name or reference UUID for a field already in the Schema.

        Returns:
          A ConstraintsModel or None.
        """
        return self.found(name=name).constraints

    def found(self, *, name: str | UUID) -> FieldModel:
        """A field already in the schema, by its name or UUID.

        Raises:
          ValueError: If the schema has no such field.
        """
        field = self.get(name=name)
        if not field:
            raise ValueError(f"The schema has no field `{name}`. Correct the name. [whyqd:term-missing]")
        return field

    def set_constraints(self, *, name: str | UUID, constraints: dict | None) -> None:
        """Set the constraint parameters for a specific field to define this schema, called by a unique
        `name` already in the schema.

        Parameters:
          name: Specific name or reference UUID for a field already in the Schema
          constraints: A dictionary conforming to the ConstraintsModel, or None. If None, then constraints are deleted.
        """
        old_constraints = self.get_constraints(name=name)
        if not constraints:
            old_constraints = None
        else:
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
        """Derive unique category constraints from a data column for a specific field, called by a unique `name`
        already in the schema.

        Parameters:
          name:  Specific name for a field already in the Schema
          terms:  A Polars table holding the field's column, as `get_data` gives it, or that column, or a list of terms;
            a column's terms are its distinct values in the order they first appear, lists or single terms
          as_bool:  Set the category terms as booleans, `True` and `False`, so `CATEGORISE` can assign `True` to any
            value of the field's type, a blank never being one
          has_list:  Set `True` if data terms are lists, or the Field is of type `FieldType.LIST`
          zero_as_true:  With `as_bool`, count a zero as present, on a number or integer field only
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
        if not field.constraints:
            field.constraints = ConstraintsModel()
        if as_bool:
            field.constraints.category = [CategoryModel(**{"name": term}) for term in [True, False]]
            if zero_as_true:
                # Assigned whole, so the field checks that its type holds a zero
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
        """Each source term a field's column holds, with how many cells hold it, in the order each first appears, the
        source terms `set_categories` would set. Stored nowhere: counts are the data's, not the schema's, and a schema
        holding them would change its checksum with every file.

        Parameters:
          name: A field already in the schema.
          terms: A Polars table holding the field's column, as `get_data` gives it, or that column, or a list of its
            cells; a list field's items are counted one by one.

        Examples:
          ```python
          schema.fields.source_terms(name="feature", terms=df)  # {"gene": 3, "protein coding gene": 1, ...}
          ```
        """
        import polars as pl

        field = self.found(name=name)
        if isinstance(terms, pl.DataFrame):
            column = terms[name]
        else:
            column = terms if isinstance(terms, pl.Series) else pl.Series(name, terms)
        if field.dtype == FieldType.LIST:
            column = column.explode()
        counts = column.drop_nulls().to_frame().group_by(column.name, maintain_order=True).len()
        return dict(counts.iter_rows())

    def get_category(self, *, name: str, category: bool | str) -> CategoryModel | None:
        """Get a specific field from the list of fields defining this schema, called by a unique `name`.

        Parameters:
          name:  Field names must be unique, so a valid `name` in the field list will have no collisions.
          category:  A category term of the field: its name, hex, or, for a term from a list, its IRI or code.

        Raises:
          ValueError: If `FieldModel` has not `category` in `ConstraintModel`.

        Returns:
          A list of CategoryModel, or None of none are defined.
        """
        if self.multi:
            field_categories = self.get_constraints(name=name)
            if not field_categories and isinstance(category, bool):
                # A boolean's categories are known without being declared; its default is not, so none is given
                self.get(name=name).constraints = ConstraintsModel(
                    category=[CategoryModel(name=term) for term in (True, False)]
                )
            constraints = self.get_constraints(name=name)
            field_categories = constraints.category if constraints else None
            if not field_categories:
                field = self.found(name=name)
                if field.dtype == FieldType.BOOLEAN.value:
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
