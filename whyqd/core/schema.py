# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING

from whyqd.dtypes import ExtensionKind
from whyqd.models import FieldModel, FindingModel, SchemaModel, DataSourceModel, TermListModel
from whyqd.crud.field import CRUDField
from whyqd.core.base import BaseDefinition
from whyqd.core.termlist import TermListDefinition
from whyqd.parsers.termlist import TermListParser

if TYPE_CHECKING:
    from whyqd.reading.extension import BaseExtensionType


class SchemaDefinition(BaseDefinition):
    """Define a schema: the fields that source data have, or that destination data must have.

    Derive a **source schema** from a data source, and define a **destination schema** yourself.
    [Define a destination schema](../workflow/destination-schema.md) describes how to design one.

    Parameters:
      source: A saved schema's path, a dictionary conforming to the [SchemaModel][whyqd.models.SchemaModel], or the
        model. Without one, the schema is empty, with a random name.
      term_lists: Term lists that the schema's fields reference, as `set` uses them.
      fetch: Download a referenced term list that is neither in `term_lists` nor stored.

    Examples:
      ```python
      import whyqd as qd

      schema = qd.SchemaDefinition()
      schema.set(
          schema={
              "name": "urban_population",
              "title": "Urban population",
              "description": "People living in urban areas, by country and year.",
              "fields": [
                  {"name": "country_code", "type": "string"},
                  {"name": "year", "type": "year"},
                  {"name": "population", "type": "integer"},
              ],
          }
      )
      ```
    """

    def __init__(
        self,
        *,
        source: Path | str | SchemaModel | None = None,
        term_lists: Iterable[TermListModel | TermListDefinition] = (),
        fetch: bool = False,
    ) -> None:
        super().__init__(model_name="schema")
        self.crud = CRUDField(FieldModel)
        self.lists = TermListParser()
        self.term_lists: dict[str, TermListModel] = {}
        self.set(schema=source, term_lists=term_lists, fetch=fetch)

    def _refresh_model_terms(self) -> None:
        """Update the model from this definition's fields."""
        if self.model:
            self.model.fields = self.crud.get_all()

    def _refresh_model_fields(self) -> None:
        """Update this definition's fields from the model."""
        if self.model and self.model.fields:
            self.crud.reset()
            if isinstance(self.model.fields[0], dict):
                self.crud.add_multi(terms=self.model.fields)
            else:
                self.crud.add_multi(
                    terms=[
                        f.model_dump(by_alias=True, exclude_defaults=True, exclude_none=True) for f in self.model.fields
                    ]
                )
        if self.model and not self.model.fields:
            self.crud.reset()

    @property
    def get(self) -> SchemaModel | None:
        """The schema's model, its fields included."""
        self._refresh_model_terms()
        return self.model

    def set(
        self,
        *,
        schema: Path | str | SchemaModel | None = None,
        term_lists: Iterable[TermListModel | TermListDefinition] = (),
        fetch: bool = False,
    ) -> None:
        """Create the schema, or update it.

        An update replaces only what you specify, so you can name a derived schema without changing its fields.

        If a field references a term list, the list's terms become the field's categories. whyqd looks for the list in
        `term_lists`, then among your stored copies, so if you have not stored it, specify it again in every update.

        Parameters:
          schema: A saved schema's path, a dictionary conforming to the [SchemaModel][whyqd.models.SchemaModel], or the
            model.
          term_lists: Term lists that the schema's fields reference.
          fetch: Download a referenced term list that is neither in `term_lists` nor stored, from the address in the
            reference.

        Raises:
          ValueError: If a referenced term list cannot be found, or is not the version referenced.

        Examples:
          ```python
          schema.set(schema={"name": "urban", "title": "Urban by country"})
          print(schema.get.title, len(schema.get.fields))
          ```

          ```text
          Urban by country 3
          ```
        """
        # So that an update starts from the fields as they are now
        self._refresh_model_terms()
        self.model = self.definitions.build(kind=SchemaModel, source=schema, model=self.model)
        given = [t.get if isinstance(t, TermListDefinition) else t for t in term_lists]
        self.term_lists = self.lists.resolve(fields=self.model.fields, given=given, fetch=fetch)
        self._refresh_model_fields()
        if self.model.extensions:
            self.types()

    def types(self) -> dict[str, BaseExtensionType]:
        """Load the extension types the schema specifies.

        Returns:
          The class that coerces each type, by the type's name, for `ReadingParser.extend`.

        Raises:
          ValueError: If a type cannot be loaded, or a field's `policy` specifies something its type does not use.
        """
        if not self.model:
            return {}
        types = {
            declared.name.lower(): self.definitions.extensions.load(declaration=declared)()
            for declared in self.model.extensions
            if declared.kind == ExtensionKind.TYPE.value
        }
        for field in self.model.fields:
            if not ((reader := types.get(field.dtype.lower())) and field.policy):
                continue
            declared = set(field.policy.declared_rules().model_fields_set)
            if field.policy.format is not None:
                declared.add("format")
            if unread := sorted(declared - reader.reads):
                named = FindingModel.listed([f"`{part}`" for part in unread], limit=None)
                raise ValueError(
                    (
                        f"Field `{field.name}` is `{field.dtype}`, which does not use {named}. Remove them from its `policy`. "
                        "[whyqd:policy-conflict]"
                    )
                )
        return types

    @property
    def fields(self) -> CRUDField:
        """The schema's fields, to add, change, or remove, as [Fields](field.md) describes.

        Examples:
          ```python
          schema.fields.add(term={"name": "country_name", "type": "string"})
          print([field.name for field in schema.fields.get_all()])
          ```

          ```text
          ['country_code', 'year', 'population', 'country_name']
          ```
        """
        return self.crud

    def field_iri(self, *, name: str) -> str | None:
        """Return a field's IRI: the schema's IRI, `#`, and the field's name.

        CSV on the Web identifies a column in the same way, by its `propertyUrl`
        ([Metadata Vocabulary for Tabular Data, section 5.6](https://www.w3.org/TR/tabular-metadata/#columns)).

        Parameters:
          name: The field's name. It is not checked against the schema's fields.

        Returns:
          The IRI, or `None` if the schema has none.

        Examples:
          ```python
          schema.set(schema={"name": "urban", "iri": "https://example.org/urban"})
          print(schema.field_iri(name="year"))
          ```

          ```text
          https://example.org/urban#year
          ```
        """
        if self.model.iri is None:
            return None
        return f"{self.model.iri}{SchemaModel.FRAGMENT}{name}"

    def derive_model(self, *, data: DataSourceModel | dict) -> None:
        """Derive a source schema from a data source, with one field for each column.

        Each field has its column's name and the type `string`, as whyqd opens every value as text. Name the schema with
        `set`, as it otherwise has a random name.

        Parameters:
          data: The data source's model, or a dictionary conforming to the
            [DataSourceModel][whyqd.models.DataSourceModel]. For a workbook of several sheets, derive one schema from
            each sheet's model.

        Raises:
          ValueError: If `data` is empty or has several sheets, or the schema already has a field with the name of one
            of the columns.

        Examples:
          Using `world_bank.xlsx`, from [Import source data](../workflow/import.md):

          ```python
          datasource = qd.DataSourceDefinition()
          datasource.derive_model(
              source="world_bank.xlsx",
              mimetype="xlsx",
              sheet="Data",
              dialect={"skipRows": 3},
          )
          schema_source = qd.SchemaDefinition()
          schema_source.derive_model(data=datasource.get)
          schema_source.set(schema={"name": "urban_population_source"})
          print([field.name for field in schema_source.get.fields][:3])
          ```

          ```text
          ['Country Name', 'Country Code', 'Indicator Name']
          ```
        """
        if not data:
            raise ValueError(
                "The data source is empty, so it has no columns. Derive the data source first. [whyqd:definition-empty]"
            )
        if isinstance(data, list):
            sheets = FindingModel.listed(
                [f"`{m.dialect.sheet if m.dialect else m.sheet_name}`" for m in data], limit=None
            )
            raise ValueError(
                f"The data source has {len(data)} sheets: {sheets}. Derive a schema from one of them, such as "
                "`datasource.get[0]`. [whyqd:sheet-several]"
            )
        if isinstance(data, dict):
            data = self.definitions.checked(kind=DataSourceModel, source=data)
        if not self.model:
            self.set()
        for dc in data.columns:
            field = dc.model_dump(exclude={"uuid", "profile"}, by_alias=True)
            field["title"] = field["name"]
            self.fields.add(term=field)
        self._refresh_model_terms()
