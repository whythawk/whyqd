# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Generic, TypeVar, Type
from pydantic import BaseModel
from uuid import UUID

ModelType = TypeVar("ModelType", bound=BaseModel)


class CRUDBase(Generic[ModelType]):
    """
    CRUD object with default methods to Create, Read, Update, Delete (CRUD).

    Parameters:
      model: A Pydantic model class
    """

    def __init__(self, model: Type[ModelType]):
        self.model = model
        self.multi = []

    def get(self, *, name: str | UUID) -> ModelType | None:
        """Get a specific model from the list of models defining this schema, called by a unique `name`.

        Parameters:
          name: Specific name or reference UUID for a field already in the Schema.

        Returns:
          ModelType, or None if no such `name` or `UUID`.
        """
        name = self.get_hex(name=name)
        if self.multi:
            # https://stackoverflow.com/a/31988734/295606
            # It is statistically almost impossible to have a field name that matches a randomly-generated UUID
            # Can be used to recover fields from hex
            return next((m for m in self.multi if m.name == name or m.uuid.hex == name), None)
        return None

    def get_all(self) -> list[ModelType]:
        """Get all models from the current list of models."""
        return self.multi

    def add(self, *, term: ModelType | dict) -> None:
        """Add the parameters for a specific term, called by a unique `name`. If the `name` already exists, then this
        will raise a `ValueError`.

        Parameters:
          term: A model, or a dictionary conforming to it, its `name` unique among those here.

        Raises:
          ValueError: If the term already exists.
        """
        if isinstance(term, dict):
            term = self.model(**term)
        if self.get(name=term.name):
            raise ValueError(f"`{term.name}` already exists. Update it, or use another name. [whyqd:term-repeated]")
        self.multi.append(term)

    def add_multi(self, *, terms: list[ModelType | dict]) -> None:
        """Add multiple parameters for a specific term, called by a unique `name`. If the `name` already exists, then
        this will raise a `ValueError`.

        Parameters:
          terms: A list of dictionaries conforming to the ModelType.

        Raises:
          ValueError: If the term already exists.
        """
        for term in terms:
            self.add(term=term)

    def update(self, *, term: ModelType | dict) -> None:
        """Update the parameters for a specific term, called by a unique `name`, keeping its place and whatever the
        update does not give. If the `name` does not exist, then this will raise a `ValueError`.

        Parameters:
          term: A dictionary conforming to the ModelType.

        Raises:
          ValueError: If the term does not exist
        """
        if isinstance(term, dict):
            term = self.model(**term)
        # Create a temporary FieldModel
        old_term = self.get(name=term.name)
        if not old_term:
            raise ValueError(
                f"`{term.name}` does not exist, so it cannot be updated. Add it first. [whyqd:term-missing]"
            )
        # Built anew from what each declares, so the whole is checked, and in its place, since a schema's order is its
        # output's
        updated = self.model(**{"uuid": old_term.uuid, **self.declared(old_term), **self.declared(term)})
        self.multi[:] = [updated if m is old_term else m for m in self.multi]

    def declared(self, term: ModelType) -> dict:
        """What a model was given, by each slot's name as JSON writes it, its defaults left out."""
        slots = type(term).model_fields
        return {slots[name].alias or name: getattr(term, name) for name in slots if name in term.model_fields_set}

    def remove(self, *, name: str) -> None:
        """Remove a specific term, called by a unique `name`.

        Parameters:
          name: Specific name or reference UUID for a field already in the Schema.
        """
        # https://stackoverflow.com/a/1235631/295606
        name = self.get_hex(name=name)
        self.multi[:] = [m for m in self.multi if m.name != name and m.uuid.hex != name]

    def reset(self) -> None:
        """Reset a list of ModelType terms to an empty list."""
        self.multi = []

    def get_hex(self, *, name: str | UUID) -> str:
        if isinstance(name, UUID):
            return name.hex
        return name
