# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Generic, TypeVar, Type
from pydantic import BaseModel
from uuid import UUID

from whyqd.parsers.keys import KeyParser

ModelType = TypeVar("ModelType", bound=BaseModel)


class CRUDBase(Generic[ModelType]):
    """Create, read, update, and delete the models in a definition, such as its fields or its actions.

    Parameters:
      model: The models' class.
    """

    def __init__(self, model: Type[ModelType]):
        self.model = model
        self.multi = []

    def get(self, *, name: str | UUID) -> ModelType | None:
        """Return one field.

        Parameters:
          name: The field's name, or its UUID.

        Returns:
          The field's model, or `None` if there is no such field.
        """
        name = self.get_hex(name=name)
        if self.multi:
            # https://stackoverflow.com/a/31988734/295606
            # It is statistically almost impossible to have a field name that matches a randomly-generated UUID
            # Can be used to recover fields from hex
            return next((m for m in self.multi if m.name == name or m.uuid.hex == name), None)
        return None

    def get_all(self) -> list[ModelType]:
        """Return every one, as a list of models in order."""
        return self.multi

    def add(self, *, term: ModelType | dict) -> None:
        """Add one field, after those already there.

        Parameters:
          term: The field, as a dictionary conforming to the [FieldModel][whyqd.models.FieldModel], or the model.

        Raises:
          ValueError: If there is already a field with its name, or the field is invalid.

        Examples:
          ```python
          fields.add(term={"name": "region", "type": "string"})
          print(fields.get(name="region").dtype)
          ```

          ```text
          string
          ```
        """
        term = self.built(term=term)
        if self.get(name=term.name):
            raise ValueError(f"`{term.name}` already exists. Update it, or use another name. [whyqd:term-repeated]")
        self.multi.append(term)

    def add_multi(self, *, terms: list[ModelType | dict]) -> None:
        """Add several at once, in order, each as `add` does.

        Parameters:
          terms: A list of what `add` accepts as its `term`.

        Raises:
          ValueError: If one of them is invalid. Those before it have been added.
        """
        for term in terms:
            self.add(term=term)

    def update(self, *, term: ModelType | dict) -> None:
        """Update a field, replacing only what you specify.

        Parameters:
          term: A dictionary conforming to the [FieldModel][whyqd.models.FieldModel], or the model. It must have the
            field's `name` and `type`.

        Raises:
          ValueError: If there is no field with that name, or the updated field is invalid.

        Examples:
          ```python
          fields.update(term={"name": "year", "type": "year", "title": "Year of census"})
          print(fields.get(name="year").title)
          ```

          ```text
          Year of census
          ```
        """
        term = self.built(term=term)
        old_term = self.get(name=term.name)
        if not old_term:
            raise ValueError(
                f"`{term.name}` does not exist, so it cannot be updated. Add it first. [whyqd:term-missing]"
            )
        # A new model, so that Pydantic validates the whole, in the same position, as a schema's order is its output's
        updated = self.model(**{"uuid": old_term.uuid, **self.declared(old_term), **self.declared(term)})
        self.multi[:] = [updated if m is old_term else m for m in self.multi]

    def built(self, *, term: ModelType | dict) -> ModelType:
        """Return the model of a dictionary, with a warning for each key that whyqd ignores, or the model as it is."""
        if not isinstance(term, dict):
            return term
        KeyParser().check(kind=self.model, source=term)
        return self.model(**term)

    def declared(self, term: ModelType) -> dict:
        """Return what was specified in a model, without its defaults, by each key's name in JSON."""
        slots = type(term).model_fields
        return {slots[name].alias or name: getattr(term, name) for name in slots if name in term.model_fields_set}

    def remove(self, *, name: str) -> None:
        """Remove one field. If there is no such field, nothing changes.

        Parameters:
          name: The field's name, or its UUID.
        """
        # https://stackoverflow.com/a/1235631/295606
        name = self.get_hex(name=name)
        self.multi[:] = [m for m in self.multi if m.name != name and m.uuid.hex != name]

    def reorder(self, *, order: list[str | UUID]) -> None:
        """Put them in the order you specify.

        Parameters:
          order: The UUID of each one, once, in the order you want. For a field, you can specify its name instead.

        Raises:
          ValueError: If `order` leaves one out, repeats one, or has one that is not there. Nothing changes.

        Examples:
          ```python
          fields.reorder(order=["year", "country_code", "population"])
          print([field.name for field in fields.get_all()])
          ```

          ```text
          ['year', 'country_code', 'population']
          ```
        """
        found = [self.get(name=name) for name in order]
        uuids = {term.uuid for term in found if term}
        left_out = len(self.multi) - len(uuids)
        surplus = len(order) - len(uuids)
        if left_out or surplus:
            faults = [f"leaves out {left_out}"] * bool(left_out)
            faults += [f"has {surplus} repeated or unknown"] * bool(surplus)
            raise ValueError(f"The order {', and '.join(faults)}. Specify each one once. [whyqd:order-mismatch]")
        self.multi[:] = found

    def reset(self) -> None:
        """Remove them all."""
        self.multi = []

    def get_hex(self, *, name: str | UUID) -> str:
        """Return a UUID as text, or a name as it is."""
        if isinstance(name, UUID):
            return name.hex
        return name
