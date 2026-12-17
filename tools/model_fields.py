# SPDX-License-Identifier: BSD-3-Clause
"""Adds a table of fields to each model in the API reference, from each field's `Field(description=...)`."""

import ast

import griffe


class ModelFields(griffe.Extension):
    """Adds an `Attributes` section to the docstring of each class whose fields have descriptions."""

    def on_class(self, *, cls: griffe.Class, **kwargs: object) -> None:
        """Describe the class's fields in its docstring, from which mkdocstrings produces a table."""
        lines = [f"  {name}: {text}" for name, field in cls.attributes.items() if (text := self.description(field))]
        if lines and cls.docstring:
            cls.docstring.value += "\n\nAttributes:\n" + "\n".join(lines)

    def description(self, field: griffe.Attribute) -> str | None:
        """Return a field's description on one line, or `None` if it has none."""
        if not isinstance(field.value, griffe.ExprCall) or str(field.value.function) != "Field":
            return None
        for argument in field.value.arguments:
            if isinstance(argument, griffe.ExprKeyword) and argument.name == "description":
                return " ".join(ast.literal_eval(str(argument.value)).split())
        return None
