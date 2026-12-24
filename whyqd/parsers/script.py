# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Iterator
from typing import ClassVar, Type, TYPE_CHECKING
from uuid import uuid4
import ast

if TYPE_CHECKING:
    from whyqd.models import CategoryActionModel, CategoryModel, FieldModel, MorphActionModel, SchemaActionModel
    from whyqd.crosswalk.base import BaseAction, BaseSchemaAction, BaseMorphAction, BaseCategoryAction
    from whyqd.core import SchemaDefinition


class ScriptParser:
    """The grammar every action script shares, `ACTION > destination < source`, each term but the action optional.

    It splits a script into its terms, reads their literals, finds the fields they name, and looks up an action by
    name, among whyqd's own and the extension actions it is given, so a crosswalk's scripts resolve exactly the
    extensions that crosswalk declares. It has no opinion on what the terms mean, or whether they are nested: each
    action's parser decides that.

    Examples:
      ```python
      from whyqd.parsers.script import ScriptParser

      parser = ScriptParser()
      parser.get_action_name(script="RENAME > 'name' < ['Name']")  # "RENAME"
      ```
    """

    DESTINATION: ClassVar[str] = ">"
    SOURCE: ClassVar[str] = "<"
    PARAMETER: ClassVar[str] = "::"
    OPEN: ClassVar[str] = "["
    CLOSE: ClassVar[str] = "]"
    TERMS: ClassVar[str] = ","
    QUOTE: ClassVar[str] = "'"

    def __init__(self) -> None:
        self.extensions: dict[str, tuple[type, SchemaActionModel | MorphActionModel | CategoryActionModel]] = {}

    def extend(self, *, actions: list[type]) -> None:
        """Resolve these extension actions by name too, in place of any given before.

        Parameters:
          actions: Each an action's class, as `ExtensionParser.load` gives it.
        """
        self.extensions = {}
        for action in actions:
            settings = action().settings
            self.extensions[settings.name.upper()] = (action, settings)

    @property
    def known(self) -> dict[str, tuple[type, SchemaActionModel | MorphActionModel | CategoryActionModel]]:
        """Every action a script may name, by its name in capitals, as its class and settings: whyqd's own, which an
        extension never replaces, and the extensions given."""
        # The action bases import this module, so the actions are found once it has loaded
        from whyqd.crosswalk.actions import actions, default_actions

        return self.extensions | {settings.name: (actions[settings.name], settings) for settings in default_actions}

    def get_action_model(self, *, action: str) -> SchemaActionModel | MorphActionModel | CategoryActionModel | None:
        """An action's settings, by its name in any case, or `None` where no action has it."""
        found = self.known.get(action.upper())
        return found[1] if found else None

    def get_action_from_script(
        self, *, script: str
    ) -> SchemaActionModel | MorphActionModel | CategoryActionModel | None:
        """The settings of the action a script names.

        Raises:
          ValueError: If its first term names no action, or the script has no `>` or `<` to end that term.
        """
        name = self.get_action_name(script=script)
        action = self.get_action_model(action=name)
        if action:
            return action
        if len(name.split()) > 1:
            raise ValueError(
                (
                    f"`{name}` has no `>` or `<`, so it is not an action. Write it as `ACTION > destination < source`. "
                    "[whyqd:action-unknown]"
                )
            )
        raise ValueError(
            (f"`{name}` is not an action. Start the script with one from the action catalogue. [whyqd:action-unknown]")
        )

    def sourced(self, *, script: str, names: list[str] | None = None, rows: list[int] | None = None) -> str:
        """A script written up to its source, with the columns or the row indexes it reads added as its last term:
        `PIVOT_LONGER > ['year', 'values']` with its columns, `DELETE_ROWS` with its rows, or `PIVOT_CATEGORIES >
        'new' < 'field'` with its header rows.

        Parameters:
          script: The script, its names quoted.
          names: Columns, each quoted as the grammar quotes a name, whatever characters it holds.
          rows: Row indexes, as `DataSourceDefinition.row_index` gives them.

        Examples:
          ```python
          parser.sourced(script="DELETE_ROWS", rows=[0, 1])  # "DELETE_ROWS < [0, 1]"
          parser.sourced(script="UNITE > 'postcode' < ', '", names=["Street", "Code"])
          # "UNITE > 'postcode' < ', '::['Street', 'Code']"
          ```

        Raises:
          ValueError: If the script already lists what it reads.
        """
        quoted = [f"{self.QUOTE}{name}{self.QUOTE}" for name in names] if names is not None else rows
        listed = f"{self.OPEN}{f'{self.TERMS} '.join(str(term) for term in quoted)}{self.CLOSE}"
        # A quoted name may hold the grammar's own marks, so only what is outside quotes says how far a source is written
        _, begun, written = "".join(script.split(self.QUOTE)[::2]).partition(self.SOURCE)
        if self.OPEN in written:
            raise ValueError(
                (
                    f"The script already lists what it reads, after `{self.SOURCE}`. Specify it only once: there, or "
                    "apart from the script. [whyqd:action-reads]"
                )
            )
        return f"{script.strip()}{self.PARAMETER if begun else f' {self.SOURCE} '}{listed}"

    def get_action_name(self, *, script: str) -> str:
        """The action a script names: its first term, which is always there, before any destination or source."""
        root = self.get_split_terms(script=script, by=self.SOURCE)
        return self.get_split_terms(script=root[0], by=self.DESTINATION)[0]

    def get_action_class(
        self, *, actn: SchemaActionModel | MorphActionModel | CategoryActionModel
    ) -> Type[BaseSchemaAction | BaseMorphAction | BaseCategoryAction]:
        """The class that runs the action whose settings are `actn`."""
        return self.known[actn.name.upper()][0]

    def get_schema_field(self, *, term: str, schema: SchemaDefinition | list[SchemaDefinition]) -> FieldModel:
        """The field a term names, by its name or its hex, from the first schema that has it.

        Parameters:
          term: A field's name or hex.
          schema: One schema, or the source and destination, in the order they are searched.

        Raises:
          ValueError: If no schema has the field, naming the term as written, each field's hex as its name.
        """
        if not isinstance(schema, list):
            schema = [schema]
        field = None
        for s in schema:
            field = s.fields.get(name=term)
            if field:
                break
        if field:
            return field
        written = str(term)
        for known in (f for s in schema for f in s.fields.get_all()):
            written = written.replace(known.uuid.hex, known.name)
        if len(schema) == 1:
            raise ValueError(
                f"`{written}` is not a field of `{schema[0].get.name}`. Use one of its fields. [whyqd:field-unknown]"
            )
        raise ValueError(
            (f"`{written}` is not a field of either schema. Use a source or destination field. [whyqd:field-unknown]")
        )

    def generate_contents(self, *, text: str) -> Iterator[tuple[int, str]]:
        """Each bracketed part of `text`, as its depth and contents, innermost and rightmost first, after
        [Stack Overflow, answer 4285211](https://stackoverflow.com/a/4285211/295606)."""
        stack = []
        for i, c in enumerate(text):
            if c == self.OPEN:
                stack.append(i)
            elif c == self.CLOSE and stack:
                start = stack.pop()
                yield (len(stack), text[start + 1 : i])

    def get_split_terms(self, *, script: str, by: str, maxsplit: int = 1) -> list[str]:
        """`script` split at `by`, `maxsplit` times (`-1` for every one), each part stripped."""
        return [s.strip() for s in script.split(sep=by, maxsplit=maxsplit)]

    def get_literal(self, *, text: str) -> str | int | float | bool | list | tuple:
        """The Python literal `text` writes, or a quoted term its quotes removed where it is not one; otherwise the
        text as it is."""
        literal = text
        try:
            literal = ast.literal_eval(text)
        except (ValueError, TypeError):
            pass
        except SyntaxError:
            # `literal_eval` strips special characters, leading to syntax errors
            if text.startswith(self.QUOTE) and text.endswith(self.QUOTE):
                literal = text[1:-1]
        return literal

    def masked(self, *, script: str, names: list[str]) -> tuple[str, dict[str, str]]:
        """The script with each quoted name as a placeholder holding none of the grammar's marks, so a name such as
        `Code::Local` or `Rate [2026]` cannot break a split, and the names by placeholder for `unmasked`. A name is
        masked as text, whichever schema holds it, so each part is resolved against its own schema once split.
        """
        found = {}
        # Longest first, so a name inside another is not replaced within it
        for name in sorted(set(names), key=len, reverse=True):
            quoted = f"{self.QUOTE}{name}{self.QUOTE}"
            if quoted in script:
                token = uuid4().hex
                script = script.replace(quoted, f"{self.QUOTE}{token}{self.QUOTE}")
                found[token] = name
        return script, found

    def unmasked(self, *, text: str, names: dict[str, str]) -> str:
        """`text` with each placeholder `masked` gave as the name it stands for."""
        for token, name in names.items():
            text = text.replace(token, name)
        return text

    def get_hexed_script(self, *, script: str, fields: list[CategoryModel | FieldModel]) -> str:
        """The script with each quoted name of `fields`, and a term's IRI or code, as its hex, so a name holding the
        grammar's own characters cannot break a split."""
        # Longest first, so a name inside another is not replaced within it; a boolean category's name is not text
        named = [(str(n), f.uuid.hex) for f in fields for n in (f.name, *self.term_names(field=f)) if n is not None]
        for name, hexed in sorted(named, key=lambda n: len(n[0]), reverse=True):
            if f"'{name}'" in script:
                script = script.replace(f"'{name}'", f"'{hexed}'")
        return script

    def term_names(self, *, field: CategoryModel | FieldModel) -> tuple[str | None, ...]:
        """The other names a category from a term list goes by, its IRI and code; a field has none."""
        return (getattr(field, "iri", None), getattr(field, "code", None))


class SchemaPairParser:
    """What every action script's parser shares: the source and destination schemas its terms are found in."""

    SCHEMAS_MISSING: ClassVar[str] = (
        "An action needs a source schema and a destination schema. Set both before its actions. "
        "[whyqd:crosswalk-schemas]"
    )

    def __init__(self, *, parser: ScriptParser | None = None) -> None:
        self.parser = parser or ScriptParser()
        self.schema_source = None
        self.schema_destination = None

    def sourceless(self, *, action: str) -> str:
        """Return the error message for a script without a source field."""
        return f"`{action}` has no source field. Write one after `<`. [whyqd:action-structure]"

    def counted(self, *, action: BaseAction, destination: list | None) -> None:
        """Raise an error unless a script has as many destination fields as its action needs.

        Raises:
          ValueError: If it has more or fewer. The message includes the action's template.
        """
        count = len(destination or [])
        if action.destinations is not None and count != action.destinations:
            template = f" Write it as `{action.templates[0]}`." if action.templates else ""
            raise ValueError(
                f"`{action.name}` has {count} destination field{'s' if count != 1 else ''}, but needs "
                f"{action.destinations}.{template} [whyqd:action-structure]"
            )

    def flat_only(self, *, action: str) -> str:
        """The error for a list nested inside the one flat list an action reads."""
        return (
            f"`{action}` accepts one flat list, but contains a list inside another. Write its terms as a single "
            "list. [whyqd:nesting-invalid]"
        )

    def outside(self, *, action: str) -> str:
        """The error for text beside the brackets of a list."""
        return f"`{action}` has text outside its brackets. Write every term inside them. [whyqd:action-structure]"

    def flat_list(self, *, text: str, action: str) -> list[str] | None:
        """The terms of a flat bracketed list, or `None` where `text` has no brackets.

        Raises:
          ValueError: If the list contains another, or there is text beside its brackets.
        """
        lists = list(self.parser.generate_contents(text=text))
        if not lists:
            return None
        if len(lists) != 1:
            raise ValueError(self.flat_only(action=action))
        if text.strip() != f"{self.parser.OPEN}{lists[0][1]}{self.parser.CLOSE}":
            raise ValueError(self.outside(action=action))
        return self.parser.get_split_terms(script=lists[0][1], by=self.parser.TERMS, maxsplit=-1)

    @property
    def schemas(self) -> list[SchemaDefinition]:
        """The schemas set, source first."""
        return [s for s in (self.schema_source, self.schema_destination) if s]

    @property
    def names(self) -> list[str]:
        """Every field's name in both schemas, and every category's written as text, a term's IRI and code among them,
        for `ScriptParser.masked`."""
        fields = [field for schema in self.schemas for field in schema.fields.get_all()]
        categories = [
            name
            for f in fields
            if f.constraints and f.constraints.category
            for c in f.constraints.category
            for name in (c.name, *self.parser.term_names(field=c))
        ]
        return [f.name for f in fields] + [name for name in categories if isinstance(name, str)]

    def set_schema(
        self, *, schema_source: SchemaDefinition | None = None, schema_destination: SchemaDefinition | None = None
    ) -> None:
        """Set the schemas a script's terms are found in.

        Parameters:
          schema_source: The source schema.
          schema_destination: The destination schema.

        Raises:
          ValueError: If either is missing.
        """
        if not schema_source or not schema_destination:
            raise ValueError(self.SCHEMAS_MISSING)
        self.schema_source = schema_source
        self.schema_destination = schema_destination
