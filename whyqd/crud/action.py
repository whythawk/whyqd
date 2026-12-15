# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Callable, Iterable
from typing import ClassVar, TYPE_CHECKING
from uuid import UUID

from whyqd.crud.base import CRUDBase
from whyqd.dtypes import ExtensionKind, FieldFamilies, FieldType, FindingKind, SourceTermFinding, TextOutput
from whyqd.models import (
    ActionScriptModel,
    CategoryScriptModel,
    CorrespondenceModel,
    ExtensionModel,
    FieldModel,
    FindingModel,
    MappingModel,
    MorphScriptModel,
    ReferenceModel,
    SchemaScriptModel,
)
from whyqd.parsers.action import ActionParser
from whyqd.parsers.category import CategoryParser
from whyqd.parsers.correspondence import CorrespondenceParser
from whyqd.parsers.extension import ExtensionParser
from whyqd.parsers.morph import MorphParser
from whyqd.parsers.script import SchemaPairParser, ScriptParser
from whyqd.crosswalk.base import BaseSchemaAction, BaseMorphAction, BaseCategoryAction

if TYPE_CHECKING:
    import polars as pl
    from whyqd.core import SchemaDefinition


class CRUDAction(CRUDBase[ActionScriptModel]):
    """Create, read, update, and delete a crosswalk's actions. Usually instantiated as part of a
    [CrosswalkDefinition](crosswalk.md) and accessed as `.actions`.

    [Base CRUD operations](basecrud.md) are common for both `CRUDField` and `CRUDAction`.

    Examples:
      ```python
      import whyqd as qd

      crosswalk = qd.CrosswalkDefinition()
      crosswalk.set(schema_source=SCHEMA_SOURCE, schema_destination=SCHEMA_DESTINATION)
      # Create the crosswalk
      schema_scripts = [
          "DEBLANK",
          "DEDUPE",
          "DELETE_ROWS < [0, 1, 2, 3]",
          "PIVOT_LONGER > ['year', 'values'] < ['1960', '1961', '1962']",
          "RENAME > 'indicator_code' < ['Indicator Code']",
          "RENAME > 'indicator_name' < ['Indicator Name']",
          "RENAME > 'country_code' < ['Country Code']",
          "RENAME > 'country_name' < ['Country Name']",
      ]
      crosswalk.actions.add_multi(terms=schema_scripts)
      ```

    Parameters:
      schema_source: A [SchemaDefinition](schema.md) for access to source schema definitions and operations.
      schema_destination: A [SchemaDefinition](schema.md) for access to destination schema definitions.
    """

    # A destination column's name during a run, so a source field of the same name stays as read
    DESTINATION: ClassVar[str] = "__destination__"
    NESTED: ClassVar[str] = "__nested__"

    def __init__(
        self, *, schema_source: SchemaDefinition | None = None, schema_destination: SchemaDefinition | None = None
    ):
        super().__init__(ActionScriptModel)
        self.parser = ScriptParser()
        self.correspondence_parser = CorrespondenceParser()
        self.schema_source = None
        self.schema_destination = None
        self.uncrossed = set()
        self.correspondences: dict[str, CorrespondenceModel] = {}
        self.given: list[CorrespondenceModel] = []
        self.fetch = False
        if schema_source and schema_destination:
            self.set_schema(schema_source=schema_source, schema_destination=schema_destination)

    def get(self, *, name: str | UUID) -> ActionScriptModel | None:
        """Get a specific script from the list of scripts, called by a unique id.

        Parameters:
          name: Scripts may be duplicated, but UUIDs will be unique.

        Returns:
          An ActionScriptModel or None, of no such script is found.
        """
        uid = self.get_hex(name=name)
        if self.multi:
            return next((m for m in self.multi if m.uuid.hex == uid), None)
        return None

    def add(self, *, term: str | ActionScriptModel, before: int | None = None) -> None:
        """Add the string term for an action script. Validate as well. Does not test for uniqueness.

        Parameters:
          term: A string term, or ActionScriptModel conforming to the script structure for a specific action.
          before: The place of the action to add it before, from 0; by default it is added last. Actions run in order.

        Raises:
          ValueError: If script is invalid. In most cases, you should get reasonable feedback from the error message
                      as to how to fix the problem. Or if no action is at `before`.
        """
        if before is not None and not 0 <= before < len(self.multi):
            raise ValueError(self.absent(place=before, count=len(self.multi)))
        # Validate the script

        if isinstance(term, (dict, ActionScriptModel)):
            if isinstance(term, dict):
                term = ActionScriptModel(**term)
            parsed = self.parse(script=term)
        else:
            parsed = self.parse(script=term)
            term = ActionScriptModel(**{"script": term})
        self.multi.insert(len(self.multi) if before is None else before, term)
        self.reconcile_crosswalk(fields=parsed.destination)

    @staticmethod
    def absent(*, place: int, count: int) -> str:
        """The error for an action's place past the `count` actions there are."""
        holds = f"Its actions are 0 to {count - 1}" if count else "It has no actions"
        return f"The crosswalk has no action {place}. {holds}. [whyqd:action-absent]"

    def update(self, *, term: ActionScriptModel | dict) -> None:
        """Replace an action, found by its `uuid`, with the one given, whole: its script, policy, reason, and
        correspondence.

        Parameters:
          term: The action, or a dictionary conforming to the ActionScriptModel, with the `uuid` of the one it replaces.

        Raises:
          ValueError: If no action has its `uuid`, or the action does not parse or fails its own checks.
        """
        # Validated whole, so a slot set without validation, as `model_copy` sets one, meets the action's checks
        term = self.model.model_validate(term if isinstance(term, dict) else term.model_dump(by_alias=True))
        old_term = self.get(name=term.uuid.hex)
        if not old_term:
            raise ValueError(
                (
                    f"Action `{term.script}` is not in the crosswalk (`{term.uuid}`), so it cannot be updated. Add it "
                    "first. [whyqd:term-missing]"
                )
            )
        self.parse(script=term)
        self.multi[:] = [term if action is old_term else action for action in self.multi]
        self.recount()

    def remove(self, *, name: str | UUID) -> None:
        """Remove a specific term, called by a unique `UUID`.

        Parameters:
          name: Unique model UUID for the script.
        """
        script = self.get(name=name)
        if script:
            self.multi[:] = [m for m in self.multi if m.uuid.hex != script.uuid.hex]
            self.recount()

    def parse(self, *, script: str | ActionScriptModel) -> SchemaScriptModel | MorphScriptModel | CategoryScriptModel:
        """Parse a script for any action, checking it against the action's structure and the schemas.

        Parameters:
          script: A string term, or ActionScriptModel conforming to the script structure for a specific action.

        Raises:
          ValueError: If the script term is not valid, or if the schemas are not set; for an action, if its `policy` or
            `correspondence` does not suit its action.

        Returns:
          The script as parsed, its kind the action's: a `SchemaScriptModel`, `MorphScriptModel`, or
          `CategoryScriptModel`.

        Examples:
          ```python
          parsed = crosswalk.actions.parse(script="RENAME > 'name' < ['Name']")
          parsed.action.name  # "RENAME"
          [field.name for field in parsed.source]  # ["Name"]
          ```
        """
        if isinstance(script, ActionScriptModel):
            self.fits(script=script)
            parsed = [self.parse(script=each) for each in self.expand(script=script)]
            return parsed[0]
        action = self.get_action(script=script)
        return self.get_action_parser(script=script, action=action).parse(script=script, action=action)

    def reference(self, *, given: Iterable[CorrespondenceModel] = (), fetch: bool = False) -> None:
        """The correspondences the actions may reference, looked among before the stored copies, and whether to fetch
        one neither given nor stored."""
        self.given = list(given)
        self.fetch = fetch

    def correspondence(self, *, reference: ReferenceModel) -> CorrespondenceModel:
        """The correspondence an action references, found once by its checksum, as `CorrespondenceParser.find` finds
        it."""
        key = reference.checksum.checksumValue
        if key not in self.correspondences:
            self.correspondences[key] = self.correspondence_parser.find(
                reference=reference, given=self.given, fetch=self.fetch
            )
        return self.correspondences[key]

    def placed(self) -> list[tuple[int, ActionScriptModel, str]]:
        """Each action as it runs, by its place among the actions, from 0, with the action itself and its script, or,
        for a `CATEGORISE` referencing a correspondence, each script `expand` gives it."""
        return [
            (place, script, each) for place, script in enumerate(self.get_all()) for each in self.expand(script=script)
        ]

    def expand(self, *, script: str | ActionScriptModel) -> list[str]:
        """An action's scripts as it runs: itself, or, for a `CATEGORISE` referencing a correspondence, one script for
        each term the correspondence maps the source field's terms to, naming the term by its identifier and the source
        terms mapped to it. A source term mapped to `sssom:NoTermFound` assigns nothing, so its rows take the
        destination's default, or nothing; a source term it does not map fails the run (`TransformDefinition.conform`).

        Raises:
          ValueError: If the action writes terms beside its correspondence, the correspondence maps onto another list or
            none of the source field's terms, or it maps one of them to several terms.
        """
        if not isinstance(script, ActionScriptModel):
            return [script]
        if script.correspondence is None:
            return [script.script]
        destination, source = self.referencing_fields(script=script.script)
        model = self.correspondence(reference=script.correspondence)
        referenced = script.correspondence.source
        if destination.termList is None or model.object.checksum != destination.termList.checksum:
            raise ValueError(
                (
                    f"Action `{script.script}` references correspondence `{referenced}`, which maps to a different term "
                    f"list from the one field `{destination.name}` references. Reference a correspondence for that term "
                    "list. [whyqd:correspondence-mismatched]"
                )
            )
        source_terms = [str(c.name) for c in (source.constraints.category if source.constraints else None) or []]
        several = self.correspondence_parser.diagnose(model=model, source_terms=source_terms)[SourceTermFinding.SEVERAL]
        if several:
            names = FindingModel.listed([f"`{source_term}`" for source_term in several])
            raise ValueError(
                (
                    f"Correspondence `{referenced}` maps {names} of field `{source.name}` each to several terms, so no "
                    "transform can use it. Remove all but one mapping for each. [whyqd:correspondence-several]"
                )
            )
        terms = {}
        for mapping in model.mappings:
            if mapping.subject in source_terms and mapping.target != MappingModel.NO_TERM:
                terms.setdefault(mapping.target, []).append(mapping.subject)
        if not any(mapping.subject in source_terms for mapping in model.mappings):
            raise ValueError(
                (
                    f"Correspondence `{referenced}` maps none of the source terms of field `{source.name}`, so action `"
                    f"{script.script}` assigns nothing. Reference a correspondence that maps that field's terms. "
                    "[whyqd:correspondence-mismatched]"
                )
            )
        q, action = self.parser.QUOTE, self.get_action(script=script.script).name
        return [
            f"{action} {self.parser.DESTINATION} {q}{destination.name}{q}{self.parser.PARAMETER}{q}{term}{q} "
            f"{self.parser.SOURCE} {q}{source.name}{q}{self.parser.PARAMETER}"
            f"{self.parser.OPEN}{', '.join(f'{q}{source_term}{q}' for source_term in subjects)}{self.parser.CLOSE}"
            for term, subjects in terms.items()
        ]

    def unmapped(self, *, df: pl.DataFrame) -> dict[int, dict[str, int]]:
        """Each source term an action referencing a correspondence reads from its source column that the correspondence
        does not map, with the cells holding it, by the action's place among the actions, from 0; an action with none
        left out. A source term mapped to `sssom:NoTermFound` is mapped, to no term on purpose.

        Parameters:
          df: The source table, as a run reads it before any action.
        """
        found = {}
        for place, script in enumerate(self.get_all()):
            if script.correspondence is None:
                continue
            _, source = self.referencing_fields(script=script.script)
            source_terms = self.schema_source.fields.source_terms(name=source.name, terms=df)
            model = self.correspondence(reference=script.correspondence)
            if unmapped := self.correspondence_parser.diagnose(model=model, source_terms=source_terms)[
                SourceTermFinding.UNMAPPED
            ]:
                found[place] = {
                    str(source_term): n for source_term, n in source_terms.items() if str(source_term) in unmapped
                }
        return found

    def unmapped_findings(self, *, df: pl.DataFrame, places: list[int] | None = None) -> list[FindingModel]:
        """An error for each action referencing a correspondence whose source column holds a source term it does not
        map, as `unmapped` finds them: a run fails on one, as it cannot say what such a source term is. Each action by
        the place `places` gives it, where these actions are a copy's; by its own place otherwise."""
        findings = []
        for index, source_terms in self.unmapped(df=df).items():
            place = places[index] if places else index
            script = self.get_all()[index]
            _, source = self.referencing_fields(script=script.script)
            names = FindingModel.listed([f"`{source_term}`" for source_term in source_terms])
            cells = sum(source_terms.values())
            findings.append(
                FindingModel(
                    code=SourceTermFinding.UNMAPPED.value,
                    kind=FindingKind.ERROR,
                    message=(
                        f"Field `{source.name}` has source terms that correspondence `{script.correspondence.source}` does "
                        f"not map: {names}, in {cells} cell{'s' if cells != 1 else ''}. Map each term, and reference the correspondence's new version "
                        f"in action {place}."
                    ),
                    field=source.name,
                    count=cells,
                    action=place,
                )
            )
        return findings

    def referencing_fields(self, *, script: str) -> tuple[FieldModel, FieldModel]:
        """The destination and source fields a `CATEGORISE` referencing a correspondence names, `> 'destination' <
        'source'`, its names masked so one holding the grammar's marks cannot break the split.

        Raises:
          ValueError: If it writes a term or source terms beside its correspondence, or names a field its schema lacks.
        """
        action = self.get_action(script=script)
        parser = self.get_action_parser(script=script, action=action)
        masked, names = self.parser.masked(script=script, names=parser.names)
        if self.parser.PARAMETER in masked:
            raise ValueError(
                (
                    f"Action `{script}` contains terms as well as a reference to a correspondence, which already maps "
                    "them. Write it as `CATEGORISE > 'destination' < 'source'`. [whyqd:correspondence-and-terms]"
                )
            )
        root = self.parser.get_split_terms(script=masked, by=self.parser.SOURCE)
        head = self.parser.get_split_terms(script=root[0], by=self.parser.DESTINATION)
        if len(root) != 2 or len(head) != 2:
            raise ValueError(
                (
                    f"`{action.name}` with a correspondence needs only a destination field and a source field. Write it "
                    "as `CATEGORISE > 'destination' < 'source'`. [whyqd:script-form]"
                )
            )
        literal = self.parser.get_literal
        destination = parser.get_category_field(
            term=literal(text=self.parser.unmasked(text=head[1], names=names)), is_source=False
        )
        source = parser.get_category_field(
            term=literal(text=self.parser.unmasked(text=root[1], names=names)), is_source=True
        )
        return destination, source

    def fits(self, *, script: ActionScriptModel) -> None:
        """Raise an error for an action whose `policy` or `correspondence` does not suit it: a policy only on an action
        building text, one per destination field where it builds several, and a correspondence only where the action
        maps by one.

        Raises:
          ValueError: Naming what to move or change.
        """
        action = self.get_action(script=script.script)
        if script.policy is not None:
            if action.outputs is TextOutput.NONE:
                raise ValueError(
                    (
                        f"`{action.name}` produces no text, so it has no use for a `policy`. Move the `policy` to the source "
                        "field it reads. [whyqd:policy-on-action]"
                    )
                )
            per_field = action.outputs is TextOutput.PER_FIELD
            if isinstance(script.policy, dict) != per_field:
                raise ValueError(
                    f"`{action.name}` needs {'one policy per destination field' if per_field else 'one policy'}, "
                    "as it writes that many outputs. Change its `policy`. [whyqd:policy-on-action]"
                )
        if script.correspondence and not action.references_correspondence:
            raise ValueError(
                (
                    f"Action `{script.script}` references a correspondence, which only `CATEGORISE` can use. Remove its "
                    "`correspondence`. [whyqd:correspondence-not-categorise]"
                )
            )

    def extend(self, *, extensions: list[ExtensionModel]) -> None:
        """Let the scripts name the extension actions a crosswalk declares, and no others.

        Parameters:
          extensions: The crosswalk's declarations; any type among them is the schemas' to read.

        Raises:
          ValueError: If a declared action cannot be loaded, as `ExtensionParser.load` says.
        """
        loader = ExtensionParser()
        self.parser.extend(
            actions=[
                loader.load(declaration=declared)
                for declared in extensions
                if declared.kind == ExtensionKind.ACTION.value
            ]
        )

    def validate(self, *, required: bool = False) -> list[FieldModel]:
        """Return the list of destination schema fields which are still to be crosswalked.

        Parameters:
          required: Limit the unreconciled crosswalk fields to only those which are required.

        Returns:
          List of FieldModels which are required but are still undefined by an ActionScriptModel.
        """
        if required:
            return [
                f
                for f in self.schema_destination.get.fields
                if f.uuid in self.uncrossed and f.constraints and f.constraints.required
            ]
        return [f for f in self.schema_destination.get.fields if f.uuid in self.uncrossed]

    def transform(self, *, df: pl.DataFrame, script: str | ActionScriptModel) -> pl.DataFrame:
        """The table with one action run on it, each destination column under `DESTINATION` until the run ends.

        Parameters:
          df: The table.
          script: A string term, or ActionScriptModel conforming to the script structure for a specific action.

        Returns:
          The table.
        """
        if isinstance(script, ActionScriptModel):
            script = script.script
        action = self.get_action(script=script)
        parsed = self.get_action_parser(script=script, action=action).parse(script=script, action=action)
        df, parsed = self.unnested(df=df, parsed=self.namespaced(parsed=parsed))
        return action.transform(df=df, script=parsed)

    def unnested(
        self, *, df: pl.DataFrame, parsed: SchemaScriptModel | MorphScriptModel | CategoryScriptModel, place: str = ""
    ) -> tuple[pl.DataFrame, SchemaScriptModel | MorphScriptModel | CategoryScriptModel]:
        """The table with each script nested in `parsed` run first, however deep, each into a column named by its place
        in the tree (`__nested__3`, `__nested__3.1`); and the script, reading those columns where it nested the
        others."""
        if not isinstance(parsed, SchemaScriptModel) or not parsed.source:
            return df, parsed
        source = []
        for i, term in enumerate(parsed.source):
            if isinstance(term, SchemaScriptModel):
                here = f"{place}.{i}" if place else str(i)
                df, nested = self.unnested(df=df, parsed=term, place=here)
                column = FieldModel(name=f"{self.NESTED}{here}", type=FieldType.ANY.value)
                action = self.parser.get_action_class(actn=nested.action)()
                df = action.transform(df=df, script=nested.model_copy(update={"destination": column}))
                term = column
            source.append(term)
        return df, parsed.model_copy(update={"source": source})

    def namespaced(self, *, parsed: SchemaScriptModel | MorphScriptModel | CategoryScriptModel):
        """The script with each field of the destination schema, alone, under `DESTINATION`, so it names a column of its
        own: one it writes, or one an earlier action wrote; a nested script's terms too."""
        source = {field.uuid for field in self.schema_source.fields.get_all()}
        destination = {field.uuid for field in self.schema_destination.fields.get_all()} - source

        def named(term):
            if isinstance(term, list):
                return [named(t) for t in term]
            if isinstance(term, SchemaScriptModel):
                return term.model_copy(update={"source": named(term.source)})
            if getattr(term, "uuid", None) in destination:
                return self.destined(term)
            return term

        written = parsed.destination
        if written is not None:
            written = (
                [self.destined(field) for field in written] if isinstance(written, list) else self.destined(written)
            )
        return parsed.model_copy(update={"destination": written, "source": named(parsed.source)})

    def destined(self, field: FieldModel) -> FieldModel:
        """A field an action writes, under `DESTINATION`."""
        return field.model_copy(update={"name": f"{self.DESTINATION}{field.name}"})

    def rows(self) -> dict[int, list[int]]:
        """The rows each action names, a morph's or a pivot's header rows, by the action's place among the actions, from
        0; an action naming none is left out."""
        found = {}
        for place, script in enumerate(self.get_all()):
            parsed = self.parse(script=script)
            if isinstance(parsed, (MorphScriptModel, CategoryScriptModel)) and parsed.rows:
                found[place] = parsed.rows
        return found

    def named(self) -> set[str]:
        """The name of every action the crosswalk performs, in capitals, a nested script's included."""
        found = set()

        def walk(term) -> None:
            if isinstance(term, list):
                for t in term:
                    walk(t)
            elif isinstance(term, (SchemaScriptModel, MorphScriptModel, CategoryScriptModel)):
                found.add(term.action.name.upper())
                if isinstance(term, SchemaScriptModel) and term.source:
                    walk(term.source)

        for script in self.get_all():
            walk(self.parse(script=script))
        return found

    def flatten(self, terms) -> list:
        """A script's source terms, however deeply nested."""
        if not terms:
            return []
        if isinstance(terms, SchemaScriptModel):
            return self.flatten(terms.source)
        if isinstance(terms, (list, tuple)):
            return [found for term in terms for found in self.flatten(term)]
        return [terms]

    def melted(self) -> dict[int, dict[str, str]]:
        """The fields each action reads after an earlier action melted them into rows, each with the action that melted
        it, by the reading action's place among the actions, from 0; an action reading none is left out."""
        gone, found = {}, {}
        for place, script in enumerate(self.get_all()):
            parsed = self.parse(script=script)
            action = self.parser.get_action_class(actn=parsed.action)
            names = [term.name for term in self.flatten(parsed.source) if isinstance(term, FieldModel)]
            if read := {name: gone[name] for name in names if name in gone}:
                found[place] = read
            if action.melts:
                gone |= {name: parsed.action.name for name in names}
        return found

    def unbuilt(self) -> dict[int, list[str]]:
        """The fields of the destination schema, alone, that each action reads and no earlier action built, by the
        reading action's place among the actions, from 0; an action reading none is left out."""
        source = {field.uuid for field in self.schema_source.fields.get_all()}
        waiting = {field.uuid for field in self.schema_destination.fields.get_all()} - source
        found = {}
        for place, script in enumerate(self.get_all()):
            parsed = self.parse(script=script)
            read = [term for term in self.flatten(parsed.source) if isinstance(term, FieldModel)]
            if names := list(dict.fromkeys(term.name for term in read if term.uuid in waiting)):
                found[place] = names
            waiting -= {field.uuid for field in self.flatten(parsed.destination) if isinstance(field, FieldModel)}
        return found

    def used_as_text(self) -> set[str]:
        """The source fields whose values these actions use as text: assigned to a text field, joined or separated as
        text, or matched as source terms, whether directly or through a destination field a later action reads."""
        source = {field.uuid for field in self.schema_source.fields.get_all()}
        text = {
            field.uuid
            for field in self.schema_destination.fields.get_all()
            if (field.itemType if field.dtype == FieldType.LIST.value else field.dtype) not in FieldFamilies.CONVERTED
        }
        found = set()
        # From the last action to the first, so what a later action does with a field is known where it is produced
        for script in reversed(self.get_all()):
            parsed = self.parse(script=script)
            action = self.parser.get_action_class(actn=parsed.action)
            read = [term for term in self.flatten(parsed.source) if isinstance(term, FieldModel)]
            written = [term for term in self.flatten(parsed.destination) if isinstance(term, FieldModel)]
            if action.dated:
                # Each value is followed by its date, which is compared and never written
                read = read[::2]
            elif action.reads_as:
                continue
            if action.melts:
                # The first field is for the columns' names, and the second for their values
                written = written[1:]
            terms = parsed.assigned or [] if isinstance(parsed, CategoryScriptModel) else []
            matched = any(not isinstance(term.name, bool) for term in terms)
            by_correspondence = isinstance(script, ActionScriptModel) and script.correspondence is not None
            if (
                matched
                or by_correspondence
                or action.outputs is not TextOutput.NONE
                or (not terms and any(field.uuid in text for field in written))
            ):
                found |= {field.name for field in read if field.uuid in source}
                text |= {field.uuid for field in read if field.uuid not in source}
        return found

    def transform_all(
        self, *, df: pl.DataFrame, each: Callable[[int, ActionScriptModel, pl.DataFrame], None] | None = None
    ) -> pl.DataFrame:
        """The table with every action run on it in order, each destination column under `DESTINATION`.

        Parameters:
          df: The table.
          each: Called after each action with its place, from 0, its script, and the table it left.

        Returns:
          The table.
        """
        for place, script in enumerate(self.get_all()):
            for each_script in self.expand(script=script):
                df = self.transform(df=df, script=each_script)
            if each:
                each(place, script, df)
        return df

    def set_schema(
        self, *, schema_source: SchemaDefinition | None = None, schema_destination: SchemaDefinition | None = None
    ) -> None:
        """Set the schemas the actions map between, every destination field unmapped until an action builds it.

        Parameters:
          schema_source: The source [SchemaDefinition](schema.md).
          schema_destination: The destination [SchemaDefinition](schema.md).
        """
        if not schema_source or not schema_destination:
            raise ValueError(SchemaPairParser.SCHEMAS_MISSING)
        for schema in (schema_source, schema_destination):
            for field in schema.fields.get_all():
                if prefix := next((p for p in (self.DESTINATION, self.NESTED) if field.name.startswith(p)), None):
                    raise ValueError(
                        (
                            f"Field `{field.name}` of `{schema.get.name}` begins with `{prefix}`, which whyqd reserves for "
                            "columns it creates. Rename the field. [whyqd:name-reserved]"
                        )
                    )
        self.schema_source = schema_source
        self.schema_destination = schema_destination
        self.uncrossed = {field.uuid for field in self.schema_destination.get.fields}

    def get_action(self, *, script: str) -> BaseSchemaAction | BaseMorphAction | BaseCategoryAction:
        """Return the first action term from a script as its Model type.

        Parameters:
          script: A string term conforming to the script structure for a specific action.

        Raises:
          ValueError: If not a valid ACTION.

        Returns:
          The action model type conforming to the requirements for a script.
        """
        action = self.parser.get_action_from_script(script=script)
        return self.parser.get_action_class(actn=action)()

    def get_action_parser(
        self, *, script: str, action: BaseSchemaAction | BaseMorphAction | BaseCategoryAction | None = None
    ) -> ActionParser | MorphParser | CategoryParser:
        """Return the parser for a script's kind of action, its schemas set.

        Parameters:
          script: A string term conforming to the script structure for a specific action.
          action: The action model type conforming to the requirements for a script.

        Raises:
          ValueError: If the script names no action this crosswalk knows.

        Returns:
          An `ActionParser`, `MorphParser`, or `CategoryParser`, sharing this crosswalk's actions, as
          [TransformDefinition](transform.md) and [CrosswalkDefinition](crosswalk.md) use it.
        """
        if not action:
            action = self.get_action(script=script)
        # Every action, an extension's too, subclasses one of these, which loading an extension ensures
        parsers = {BaseSchemaAction: ActionParser, BaseMorphAction: MorphParser, BaseCategoryAction: CategoryParser}
        kind = next(parser for base, parser in parsers.items() if isinstance(action, base))
        parser = kind(parser=self.parser)
        parser.set_schema(schema_source=self.schema_source, schema_destination=self.schema_destination)
        return parser

    def reconcile_crosswalk(self, *, fields: FieldModel | list[FieldModel] | None) -> None:
        """Mark the destination fields an action builds as mapped."""
        if fields is None:
            return
        if not isinstance(fields, list):
            fields = [fields]
        for f in fields:
            # A script's name finds the source field first, where both schemas have one of that name
            target = self.schema_destination.fields.get(name=f.name) or f
            self.uncrossed = self.uncrossed - {target.uuid}

    def recount(self) -> None:
        """Count again, from every action, the destination fields none builds, as a removal or change needs: a field
        two actions build stays mapped while either remains."""
        self.uncrossed = {field.uuid for field in self.schema_destination.get.fields}
        for action in self.multi:
            self.reconcile_crosswalk(fields=self.parse(script=action).destination)
