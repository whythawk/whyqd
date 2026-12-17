# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.dtypes import MorphTerm
from whyqd.models import MorphScriptModel
from whyqd.parsers.script import SchemaPairParser

if TYPE_CHECKING:
    from whyqd.crosswalk.base import BaseMorphAction


class MorphParser(SchemaPairParser):
    """The parser of a morph's script, `ACTION > [fields] < [rows]`, each list flat, never nested.

    Which lists a morph takes, and in what order, is its `structure`; either may open with a `'parameter'::`.
    """

    def parse(self, *, script: str, action: BaseMorphAction) -> MorphScriptModel:
        """A morph script's action, fields, rows, and parameters, checked against the morph's structure.

        Returns:
          The script as parsed, each part `None` where the script has none.

        Raises:
          ValueError: If a list is nested, a field is in neither schema, a list the structure needs is missing, or
            one it does not take is given.
        """
        source, destination, rows, source_param, destination_param = None, None, None, None, None
        script, names = self.parser.masked(script=script, names=self.names)

        def literal(text: str) -> str | int | float | bool | list:
            return self.parser.get_literal(text=self.parser.unmasked(text=text, names=names))

        # Parse source terms
        root = self.parser.get_split_terms(script=script, by=self.parser.SOURCE)
        if len(root) == 2:
            if not action.structure:
                raise ValueError(
                    f"`{action.name}` accepts nothing after `<`, as it works on the whole table. Remove it. "
                    "[whyqd:action-structure]"
                )
            # Parsing "> 'param'::[terms]" - this is an attribute some morphs can request
            optional = self.parser.get_split_terms(script=root[1], by=self.parser.PARAMETER)
            if len(optional) == 2:
                # Must be a string
                source_param = literal(optional[0])
                root[1] = optional[1]
            if MorphTerm.ROWS in action.structure:
                # Parsing "< [rows]"
                # Must all be of type `int`
                listed = self.get_morph_struts(term=root[1], action=action)
                try:
                    rows = [int(i) for i in listed if i]
                except ValueError as e:
                    raise ValueError(
                        f"`{action.name}` has row indexes that are not whole numbers. Write them as `[0, 1]`. "
                        "[whyqd:action-structure]"
                    ) from e
            if MorphTerm.FIELDS in action.structure:
                # Parsing "< [fields]"
                # Can be either of `schema_source` or `schema_destination`
                source = self.get_morph_struts(term=root[1], action=action)
                source = [literal(f) for f in source]
                source = [self.parser.get_schema_field(term=f, schema=self.schemas) for f in source]
        # Parse destination terms
        root = self.parser.get_split_terms(script=root[0], by=self.parser.DESTINATION)
        if len(root) == 2:
            # Parsing "> 'param'::[fields]" - this is a term some morphs can request
            optional = self.parser.get_split_terms(script=root[1], by=self.parser.PARAMETER)
            if len(optional) == 2:
                # Must be a string
                destination_param = literal(optional[0])
                root[1] = optional[1]
            # Can be either of `schema_source` or `schema_destination`
            destination = self.get_morph_struts(term=root[1], action=action)
            destination = [literal(f) for f in destination]
            destination = [self.parser.get_schema_field(term=f, schema=self.schemas) for f in destination]
        if (source or destination) and MorphTerm.FIELDS not in action.structure:
            raise ValueError(f"`{action.name}` accepts no fields, but has some. Remove them. [whyqd:action-structure]")
        if not (source or destination) and MorphTerm.FIELDS in action.structure:
            raise ValueError(
                (
                    f"`{action.name}` has no fields. Write them after `>` or `<`, as its template shows. "
                    "[whyqd:action-structure]"
                )
            )
        self.counted(action=action, destination=destination)
        if action.destinations and not source:
            raise ValueError(self.sourceless(action=action.name))
        # The rows are checked against the data source's row count where the crosswalk meets it, in the transform
        if not rows and MorphTerm.ROWS in action.structure:
            raise ValueError(
                f"`{action.name}` has no rows. Write them after `<`, as `[0, 1]`. [whyqd:action-structure]"
            )
        parsed = MorphScriptModel(
            action=action.settings,
            destination=destination,
            source=source,
            rows=rows,
            source_param=source_param,
            destination_param=destination_param,
        )
        action.validate(script=parsed)
        return parsed

    def get_morph_struts(self, *, term: str, action: BaseMorphAction) -> list[str]:
        """A bracketed list's terms, or a lone term as a list of one.

        Raises:
          ValueError: If the list is nested.
        """
        terms = list(self.parser.generate_contents(text=term))
        if not terms:
            # It wasn't a list
            return [term]
        if len(terms) != 1:
            raise ValueError(self.flat_only(action=action.name))
        return self.parser.get_split_terms(script=terms[0][1], by=self.parser.TERMS, maxsplit=-1)
