# SPDX-License-Identifier: BSD-3-Clause
"""Adds a table of fields to each model in the API reference, and a table of values to each type.

A model's are from each field's `Field(description=...)`, and a type's from its `DESCRIPTIONS`.
"""

import ast

import griffe


class ModelFields(griffe.Extension):
    """Adds an `Attributes` section, or a table of values, to the docstring of each class that describes its own."""

    def on_class(self, *, cls: griffe.Class, **kwargs: object) -> None:
        """Describe the class's fields in its docstring, from which mkdocstrings produces a table, or its values."""
        if not cls.docstring:
            return
        lines = [f"  {name}: {text}" for name, field in cls.attributes.items() if (text := self.description(field))]
        if lines:
            cls.docstring.value += "\n\nAttributes:\n" + "\n".join(lines)
        if rows := self.values(cls):
            cls.docstring.value += "\n\n| Value | Means |\n|---|---|\n" + "\n".join(rows)

    def values(self, cls: griffe.Class) -> list[str]:
        """Return a table row for each value in the class's `DESCRIPTIONS`, or none if it has no such attribute."""
        if "DESCRIPTIONS" not in cls.attributes:
            return []
        (described,) = ast.parse(str(cls.attributes["DESCRIPTIONS"].value), mode="eval").body.args
        return [
            f"| `{ast.literal_eval(str(cls.attributes[name.id].value))}` | {ast.literal_eval(text)} |"
            for name, text in zip(described.keys, described.values, strict=True)
        ]

    def description(self, field: griffe.Attribute) -> str | None:
        """Return a field's description on one line, or `None` if it has none."""
        if not isinstance(field.value, griffe.ExprCall) or str(field.value.function) != "Field":
            return None
        for argument in field.value.arguments:
            if isinstance(argument, griffe.ExprKeyword) and argument.name == "description":
                return " ".join(ast.literal_eval(str(argument.value)).split())
        return None
