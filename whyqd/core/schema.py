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
    """Create and manage a metadata schema.

    !!! tip "Strategy"
        Guidance on how to use this definition is in the strategies section on
        [Schema Strategies](../strategies/schema.md).

    Parameters:
      source: A path to a json file containing a saved schema, or a dictionary conforming to the SchemaModel.

    Examples:
      Create a new `SchemaDefinition` as follows:

      ```python
      import whyqd as qd

      schema: qd.models.SchemaModel = {
          "name": "urban_population",
          "title": "Urban population",
          "description": "People living in urban areas, as national statistical offices define them.",
      }
      schema_destination = qd.SchemaDefinition()
      schema_destination.set(schema=schema)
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
        """Refreshes the list of terms and connects them to the Form Model"""
        if self.model:
            self.model.fields = self.crud.get_all()

    def _refresh_model_fields(self) -> None:
        """Refreshes the list of terms and connects them to the Field CRUD"""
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
        """Get the schema model.

        Returns:
          Pydantic SchemaModel or None
        """
        self._refresh_model_terms()
        return self.model

    def set(
        self,
        *,
        schema: Path | str | SchemaModel | None = None,
        term_lists: Iterable[TermListModel | TermListDefinition] = (),
        fetch: bool = False,
    ) -> None:
        """Update or create the schema. A field referencing a term list (`termList`) takes the list's terms as its
        categories: the list given, else the stored copy, else, with `fetch`, the one fetched.

        Parameters:
          schema: A dictionary, or path to a dictionary or json file, conforming to the SchemaModel.
          term_lists: Term lists its fields may reference, looked among before the stored copies.
          fetch: Fetch a referenced list neither given nor stored, from where the reference says it is.

        Raises:
          ValueError: If a referenced list is neither given nor stored, and not fetched, or differs from the copy
            referenced.
        """
        self.model = self.definitions.build(kind=SchemaModel, source=schema, model=self.model)
        given = [t.get if isinstance(t, TermListDefinition) else t for t in term_lists]
        self.term_lists = self.lists.resolve(fields=self.model.fields, given=given, fetch=fetch)
        self._refresh_model_fields()
        if self.model.extensions:
            self.types()

    def types(self) -> dict[str, BaseExtensionType]:
        """The reader of each extension type the schema declares, by its name, each loaded now.

        Returns:
          Each type's reader, for `ReadingParser.extend`.

        Raises:
          ValueError: If a declared type cannot be loaded, as `ExtensionParser.load` says, or a field's `policy`
            declares a part its type does not read.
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
        """Returns the active crud model for all Field operations. See [Field CRUD](field.md) for API.

        Returns:
          For all Field CRUD behaviours.
        """
        return self.crud

    def field_iri(self, *, name: str) -> str | None:
        """A field's IRI: the schema's, then `#` and the field's name, as CSV on the Web's `propertyUrl` `{#_name}`
        names a column ([Metadata Vocabulary for Tabular Data, section 5.6](https://www.w3.org/TR/tabular-metadata/#columns)).
        Never stored, so it follows the field's name. `None` where the schema has no IRI.

        Examples:
          ```python
          schema.set(schema={"name": "rates", "iri": "https://example.org/schemas/rates", "fields": [...]})
          schema.field_iri(name="ratepayer")  # "https://example.org/schemas/rates#ratepayer"
          ```
        """
        if self.model.iri is None:
            return None
        return f"{self.model.iri}{SchemaModel.FRAGMENT}{name}"

    def derive_model(self, *, data: DataSourceModel | dict) -> None:
        """Derive a schema model from a data source model, a field for each of its columns.

        Parameters:
          data: A data source, or a dictionary of one.
        """
        if isinstance(data, dict):
            data = DataSourceModel(**self.definitions.formats.read(source=data))
        if not self.model:
            self.set()
        for dc in data.columns:
            field = dc.model_dump(exclude={"uuid"}, by_alias=True)
            field["title"] = field["name"]
            self.fields.add(term=field)
        self._refresh_model_terms()
