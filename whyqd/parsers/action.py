# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.parsers.script import SchemaPairParser

from whyqd.models import FieldModel, SchemaScriptModel
from whyqd.crosswalk.base import BaseSchemaAction

if TYPE_CHECKING:
    from whyqd.models import ModifierModel


class ActionParser(SchemaPairParser):
    """The parser of a schema action's script, `ACTION > 'destination' < [modifier 'source', ...]`.

    Which modifiers a script may hold is the action's. Every field it names must be in the source or destination
    schema. A source term may itself be a schema action's script, nested in brackets.
    """

    def parse(self, *, script: str, action: BaseSchemaAction) -> SchemaScriptModel:
        """A script's action, destination field, and source terms, checked against the action's structure.

        Returns:
          The script as parsed: its destination one field or a list, its source modifiers and fields in order; for an
          action taking a value, no source, and its `value`.

        Raises:
          ValueError: If a term names no field or modifier, or the source does not fit the action's structure.
        """
        if not self.schemas:
            raise ValueError(self.SCHEMAS_MISSING)
        hexed_script = self.hexed_with_modifiers(script=script)
        root = self.parser.get_split_terms(script=hexed_script, by=self.parser.SOURCE)
        split_terms = self.parser.get_split_terms(script=root[0], by=self.parser.DESTINATION)
        # Get destination term
        destination = None
        if len(split_terms) == 2:
            destination = self.parser.get_literal(text=split_terms[1])
            if isinstance(destination, list):
                destination = [self.parser.get_schema_field(term=d, schema=self.schemas) for d in destination]
                assert all(isinstance(d, FieldModel) for d in destination)
            else:
                destination = self.parser.get_schema_field(term=destination, schema=self.schemas)
                assert isinstance(destination, FieldModel)
        fields = destination if isinstance(destination, list) else [destination] if destination else []
        self.counted(action=action, destination=fields)
        if action.destinations == 1:
            destination = fields[0]
        # Get source term
        source = None
        if len(root) > 1:
            source = self.parser.SOURCE.join(root[1:])
        # Process initial response
        if action.takes_value:
            value = self.value(script=script, action=action)
            return SchemaScriptModel(action=action.settings, destination=destination, value=value)
        if not source:
            if action.settings.structure:
                raise ValueError(self.sourceless(action=action.name))
            return SchemaScriptModel(action=action.settings, destination=destination)
        if not action.settings.structure:
            raise ValueError(
                (
                    f"`{action.name}` accepts no source field, but has one. Remove everything after `<`. "
                    "[whyqd:action-structure]"
                )
            )
        source = self.terms(text=source, action=action)
        if not source:
            raise ValueError(self.sourceless(action=action.name))
        action.validate(destination=destination, source=source)
        return SchemaScriptModel(action=action.settings, destination=destination, source=source)

    def value(self, *, script: str, action: BaseSchemaAction) -> str | bool | None:
        """The one value a script has instead of source fields: `True`, `False`, `None`, or text.

        A value without quotes, such as `2007`, is the text as written, for its field's type to coerce. It is read
        from the script as written, since a value may contain a comma, or be the same as a field's name.

        Raises:
          ValueError: If there is no value, or more than one, or there is text beside its brackets.
        """
        masked, names = self.parser.masked(script=script, names=self.names)
        _, _, source = masked.partition(self.parser.SOURCE)
        text = self.parser.unmasked(text=source, names=names).strip()
        if text.startswith(self.parser.OPEN) and text.endswith(self.parser.CLOSE):
            text = text[1:-1].strip()
        text = text.removesuffix(self.parser.TERMS).strip()
        literal = self.parser.get_literal(text=text)
        if isinstance(literal, (str, bool, type(None))) and literal != text:
            return literal
        # Only text without quotes is left
        if self.parser.OPEN in text or self.parser.CLOSE in text:
            raise ValueError(self.outside(action=action.name))
        count = len(self.parts(text=text))
        if count != 1:
            raise ValueError(
                (
                    f"`{action.name}` has {count} values, but writes only one. Write a single value, as `['value']`. "
                    "[whyqd:action-structure]"
                )
            )
        return text

    def terms(
        self, *, text: str, action: BaseSchemaAction
    ) -> list[FieldModel | ModifierModel | SchemaScriptModel | list]:
        """A hexed source as its terms, by recursive descent: each a modifier of `action`, a field, a nested script, or
        a bracketed list of terms.

        Raises:
          ValueError: If a term names no field or modifier, or is a nested script written without its brackets.
        """
        text = text.strip()
        if text.startswith(self.parser.OPEN) and text.endswith(self.parser.CLOSE):
            text = text[1:-1]
        found = []
        for part in self.parts(text=text):
            if part.startswith(self.parser.OPEN):
                if not part.endswith(self.parser.CLOSE):
                    raise ValueError(self.outside(action=action.name))
                found.append(self.nested(text=part, action=action))
                continue
            term = self.parser.get_literal(text=part)
            if term in action.modifier_terms:
                found.append(action.get_modifier(term=term))
                continue
            head = str(term).split()[0] if str(term).split() else ""
            if self.parser.get_action_model(action=head) and not any(s.fields.get(name=term) for s in self.schemas):
                raise ValueError(
                    f"`{head}` is nested in a script without brackets around it. Write the nested script inside `[` "
                    "and `]`. [whyqd:nesting-invalid]"
                )
            found.append(self.parser.get_schema_field(term=term, schema=self.schemas))
        return found

    def nested(self, *, text: str, action: BaseSchemaAction) -> SchemaScriptModel | list:
        """A bracketed source term: a schema action's script, as parsed, which names no destination, since its
        column is the outer script's to read; else a list of terms.

        Raises:
          ValueError: If the nested action is not a schema action, or names a destination.
        """
        inner = text[1:-1].strip()
        head, _, source = inner.partition(self.parser.SOURCE)
        name = self.parser.get_split_terms(script=head, by=self.parser.DESTINATION)[0]
        model = self.parser.get_action_model(action=name) if source else None
        if model is None:
            return self.terms(text=text, action=action)
        nested = self.parser.get_action_class(actn=model)()
        if not isinstance(nested, BaseSchemaAction):
            raise ValueError(
                (
                    f"`{name}` is nested in a script, but only an action that produces a column can be. Write it as its "
                    "own script. [whyqd:nesting-invalid]"
                )
            )
        if self.parser.DESTINATION in head:
            raise ValueError(
                (
                    f"`{name}` is nested in a script with a destination field, which it cannot have, since the outer "
                    "script reads its column. Remove its `>` and destination field. [whyqd:nesting-invalid]"
                )
            )
        terms = self.terms(text=source, action=nested)
        if not terms:
            raise ValueError(self.sourceless(action=nested.name))
        nested.validate(destination=None, source=terms)
        return SchemaScriptModel(action=nested.settings, source=terms)

    def parts(self, *, text: str) -> list[str]:
        """`text` split at each comma outside brackets, each part stripped and none empty."""
        parts, depth, start = [], 0, 0
        for i, c in enumerate(text):
            if c == self.parser.OPEN:
                depth += 1
            elif c == self.parser.CLOSE:
                depth -= 1
            elif c == self.parser.TERMS and depth == 0:
                parts.append(text[start:i].strip())
                start = i + 1
        parts.append(text[start:].strip())
        return [part for part in parts if part]

    def hexed_with_modifiers(self, *, script: str) -> str:
        """The script with each field name as its field's hex, as `ScriptParser.get_hexed_script` gives it, and each of
        its actions' modifiers set apart by commas, so the source splits into terms."""
        all_fields = [field for s in self.schemas for field in s.get.fields]
        script = self.parser.get_hexed_script(script=script, fields=all_fields)
        terms = self.parser.TERMS
        modifier_names = set()
        for _, action in self.parser.known.values():
            if action.name in script:
                action_modifiers = set()
                if getattr(action, "modifiers", None):
                    # TODO: this isn't right ... modifiers may share a name but have different functions/descriptions
                    action_modifiers = {m.name for m in action.modifiers}
                for m in action_modifiers.difference(modifier_names):
                    script = script.replace(m, f"{terms}{m}{terms}")
                modifier_names.update(action_modifiers)
        return terms.join([s.strip() for s in script.split(terms) if s.strip()])
