# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import re
import warnings
from collections.abc import Iterator
from difflib import get_close_matches
from inspect import isclass
from typing import Any, get_args, get_origin

from pydantic import BaseModel, RootModel
from pydantic.fields import FieldInfo

from whyqd.models import SchemaModel
from whyqd.parsers.format import FormatParser


class KeyParser:
    """Warn of each key in a definition that its model does not have, which the model would ignore.

    A definition is written by hand as often as by whyqd, and a key that is misspelt or misplaced has no effect. It is
    a warning and not an error, as a definition from a later whyqd may have keys that this one does not.

    Examples:
      ```python
      from whyqd.models import FieldModel
      from whyqd.parsers.keys import KeyParser

      KeyParser().check(kind=FieldModel, source={"name": "year", "type": "year", "constraint": {"required": True}})
      ```
    """

    # How alike a key and the one suggested for it must be, from 0 to 1
    ALIKE = 0.75
    # What whyqd saves with a definition and no model reads: its format, which a definition inside another may keep, and
    # the checksums of a crosswalk's schemas
    SAVED = (FormatParser.KEY, FormatParser.CONTEXT)
    SAVED_SCHEMA = "checksums"

    def check(self, *, kind: type[BaseModel], source: dict, within: str | None = None) -> None:
        """Warn of each unknown key in `source`, and in every definition nested in it.

        Parameters:
          kind: The model that `source` will become.
          source: The definition, in the current format.
          within: What `source` is part of, for a definition that has no name of its own.
        """
        # A model that accepts any key ignores none, and one that forbids them raises its own error
        if issubclass(kind, RootModel) or kind.model_config.get("extra"):
            return
        place = self.place(kind=kind, source=source, within=within)
        known = self.known(kind)
        for key, value in source.items():
            if self.saved(key=key, kind=kind):
                continue
            if key not in known:
                warnings.warn(
                    f"`{key}` is not a key of {place}, so whyqd ignores it. {self.advice(key=key, kind=kind)} "
                    "[whyqd:key-unknown]",
                    UserWarning,
                    stacklevel=2,
                )
            elif model := next(self.models(known[key].annotation), None):
                for each in value if isinstance(value, list) else [value]:
                    if isinstance(each, dict):
                        self.check(kind=model, source=each, within=f"{place}'s `{key}`")

    def saved(self, *, key: str, kind: type[BaseModel]) -> bool:
        """Whether a key is one that whyqd saves with a definition, and no model reads."""
        return (key in self.SAVED and kind in FormatParser.KINDS.values()) or (
            key == self.SAVED_SCHEMA and kind is SchemaModel
        )

    def known(self, kind: type[BaseModel]) -> dict[str, FieldInfo]:
        """Each key that a model reads: its alias, if it has one, and its name, if the model reads that too."""
        found = {}
        for name, field in kind.model_fields.items():
            if field.alias:
                found[field.alias] = field
            if not field.alias or kind.model_config.get("populate_by_name"):
                found[name] = field
        return found

    def models(self, annotation: Any) -> Iterator[type[BaseModel]]:
        """Each model in a type, such as that of a list's items."""
        if isclass(annotation) and issubclass(annotation, BaseModel):
            yield annotation
        for inner in get_args(annotation):
            yield from self.models(inner)

    def place(self, *, kind: type[BaseModel], source: dict, within: str | None) -> str:
        """What a message calls a definition: by its kind and name, or what it is part of."""
        words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", kind.__name__.removesuffix("Model")).lower()
        if name := source.get("name"):
            return f"{words} `{name}`"
        return within or f"the {words}"

    def advice(self, *, key: str, kind: type[BaseModel]) -> str:
        """What to do: use the key it resembles, or write it in the part of the definition that has it."""
        known = self.known(kind)
        if alike := get_close_matches(key, known, n=1, cutoff=self.ALIKE):
            return f"Use `{alike[0]}`."
        for name, field in known.items():
            if not self.listed(field.annotation) and any(key in self.known(m) for m in self.models(field.annotation)):
                return f"Write it in `{name}`."
        return "Correct it, or remove it."

    def listed(self, annotation: Any) -> bool:
        """Whether a type is a list, or may be one."""
        return get_origin(annotation) is list or any(self.listed(inner) for inner in get_args(annotation))
