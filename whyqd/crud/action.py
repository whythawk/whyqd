# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Callable
from typing import ClassVar, TYPE_CHECKING
from uuid import UUID

from whyqd.crud.base import CRUDBase
from whyqd.dtypes import ExtensionKind, FieldType, TextOutput
from whyqd.models import (
    ActionScriptModel,
    CategoryStepModel,
    ExtensionModel,
    FieldModel,
    MorphStepModel,
    SchemaStepModel,
)
from whyqd.parsers.action import ActionParser
from whyqd.parsers.category import CategoryParser
from whyqd.parsers.extension import ExtensionParser
from whyqd.parsers.morph import MorphParser
from whyqd.parsers.script import SchemaPairParser, ScriptParser
from whyqd.crosswalk.base import BaseSchemaAction, BaseMorphAction, BaseCategoryAction

if TYPE_CHECKING:
    import polars as pl
    from whyqd.core import SchemaDefinition


class CRUDAction(CRUDBase[ActionScriptModel]):
    """Create, read, update, and delete a crosswalk's steps. Usually instantiated as part of a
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
        self.schema_source = None
        self.schema_destination = None
        self.uncrossed = set()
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

    def add(self, *, term: str | ActionScriptModel) -> None:
        """Add the string term for an action script. Validate as well. Does not test for uniqueness.

        Parameters:
          term: A string term, or ActionScriptModel conforming to the script structure for a specific action.

        Raises:
          ValueError: If script is invalid. In most cases, you should get reasonable feedback from the error message
                      as to how to fix the problem.
        """
        # Validate the script

        if isinstance(term, (dict, ActionScriptModel)):
            if isinstance(term, dict):
                term = ActionScriptModel(**term)
            parsed = self.parse(script=term)
            self.multi.append(term)
        else:
            parsed = self.parse(script=term)
            self.multi.append(ActionScriptModel(**{"script": term}))
        self.reconcile_crosswalk(fields=parsed.destination)

    def update(self, *, term: ActionScriptModel | dict) -> None:
        """Replace a step, found by its `uuid`, with the one given, whole: its script, policy, reason, and
        correspondence.

        Parameters:
          term: The step, or a dictionary conforming to the ActionScriptModel, with the `uuid` of the one it replaces.

        Raises:
          ValueError: If no step has its `uuid`, or the step does not parse or fails its own checks.
        """
        # Validated whole, so a slot set without validation, as `model_copy` sets one, meets the step's checks
        term = self.model.model_validate(term if isinstance(term, dict) else term.model_dump(by_alias=True))
        old_term = self.get(name=term.uuid.hex)
        if not old_term:
            raise ValueError(
                f"No step `{term.uuid}` is in the crosswalk to update (`{term.script}`). Add it first. "
                "[whyqd:term-missing]"
            )
        self.parse(script=term)
        self.multi[:] = [term if step is old_term else step for step in self.multi]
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

    def parse(self, *, script: str | ActionScriptModel) -> SchemaStepModel | MorphStepModel | CategoryStepModel:
        """Parse a script for any action, checking it against the action's structure and the schemas.

        Parameters:
          script: A string term, or ActionScriptModel conforming to the script structure for a specific action.

        Raises:
          ValueError: If the script term is not valid, or if the schemas are not set; for a step, if its `policy` or
            `correspondence` does not suit its action.

        Returns:
          The step, its kind the action's: a `SchemaStepModel`, `MorphStepModel`, or `CategoryStepModel`.

        Examples:
          ```python
          step = crosswalk.actions.parse(script="RENAME > 'name' < ['Name']")
          step.action.name  # "RENAME"
          [field.name for field in step.source]  # ["Name"]
          ```
        """
        if isinstance(script, ActionScriptModel):
            self.fits(step=script)
            script = script.script
        action = self.get_action(script=script)
        return self.get_action_parser(script=script, action=action).parse(script=script, action=action)

    def fits(self, *, step: ActionScriptModel) -> None:
        """Refuse a step whose `policy` or `correspondence` does not suit its action: a policy only on an action
        building text, one per destination field where it builds several, and a correspondence only where the action
        maps by one.

        Raises:
          ValueError: Naming what to move or change.
        """
        action = self.get_action(script=step.script)
        if step.policy is not None:
            if action.outputs is TextOutput.NONE:
                raise ValueError(
                    f"`{action.name}` builds no text, so a format goes on the source field it reads. Move the "
                    "`policy` there. [whyqd:policy-on-action]"
                )
            per_field = action.outputs is TextOutput.PER_FIELD
            if isinstance(step.policy, dict) != per_field:
                raise ValueError(
                    f"`{action.name}` needs {'one policy per destination field' if per_field else 'one policy'}, "
                    "as it writes that many outputs. Change its `policy`. [whyqd:policy-on-action]"
                )
        if step.correspondence and not action.cites_correspondence:
            raise ValueError(
                f"Step `{step.script}` cites a correspondence, which only a `CATEGORISE` step maps by. Remove its "
                "`correspondence`. [whyqd:correspondence-not-categorise]"
            )

    def extend(self, *, extensions: list[ExtensionModel]) -> None:
        """Let the steps' scripts name the extension actions a crosswalk declares, and no others.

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
        """The table with one step run on it, each destination column under `DESTINATION` until the run ends.

        Parameters:
          df: The table.
          script: A string term, or ActionScriptModel conforming to the script structure for a specific action.

        Returns:
          The table.
        """
        if isinstance(script, ActionScriptModel):
            script = script.script
        action = self.get_action(script=script)
        step = self.get_action_parser(script=script, action=action).parse(script=script, action=action)
        df, step = self.unnested(df=df, step=self.namespaced(step=step))
        return action.transform(df=df, step=step)

    def unnested(
        self, *, df: pl.DataFrame, step: SchemaStepModel | MorphStepModel | CategoryStepModel, place: str = ""
    ) -> tuple[pl.DataFrame, SchemaStepModel | MorphStepModel | CategoryStepModel]:
        """The table with each step nested in `step` run first, however deep, each into a column named by its place in
        the tree (`__nested__3`, `__nested__3.1`); and the step, reading those columns where it nested the steps."""
        if not isinstance(step, SchemaStepModel) or not step.source:
            return df, step
        source = []
        for i, term in enumerate(step.source):
            if isinstance(term, SchemaStepModel):
                here = f"{place}.{i}" if place else str(i)
                df, nested = self.unnested(df=df, step=term, place=here)
                column = FieldModel(name=f"{self.NESTED}{here}", type=FieldType.ANY.value)
                action = self.parser.get_action_class(actn=nested.action)()
                df = action.transform(df=df, step=nested.model_copy(update={"destination": column}))
                term = column
            source.append(term)
        return df, step.model_copy(update={"source": source})

    def namespaced(self, *, step: SchemaStepModel | MorphStepModel | CategoryStepModel):
        """The step with each field of the destination schema, alone, under `DESTINATION`, so it names a column of its
        own: one the step writes, or one an earlier step wrote; a nested step's terms too."""
        source = {field.uuid for field in self.schema_source.fields.get_all()}
        destination = {field.uuid for field in self.schema_destination.fields.get_all()} - source

        def named(term):
            if isinstance(term, list):
                return [named(t) for t in term]
            if isinstance(term, SchemaStepModel):
                return term.model_copy(update={"source": named(term.source)})
            if getattr(term, "uuid", None) in destination:
                return self.destined(term)
            return term

        written = step.destination
        if written is not None:
            written = (
                [self.destined(field) for field in written] if isinstance(written, list) else self.destined(written)
            )
        return step.model_copy(update={"destination": written, "source": named(step.source)})

    def destined(self, field: FieldModel) -> FieldModel:
        """A field a step writes, under `DESTINATION`."""
        return field.model_copy(update={"name": f"{self.DESTINATION}{field.name}"})

    def rows(self) -> dict[int, list[int]]:
        """The rows each step names, a morph's or a pivot's header rows, by the step's place among the steps, from
        0; a step naming none is left out."""
        found = {}
        for place, script in enumerate(self.get_all()):
            step = self.parse(script=script)
            if isinstance(step, (MorphStepModel, CategoryStepModel)) and step.rows:
                found[place] = step.rows
        return found

    def named(self) -> set[str]:
        """The name of every action the steps run, in capitals, a nested step's included."""
        found = set()

        def walk(term) -> None:
            if isinstance(term, list):
                for t in term:
                    walk(t)
            elif isinstance(term, (SchemaStepModel, MorphStepModel, CategoryStepModel)):
                found.add(term.action.name.upper())
                if isinstance(term, SchemaStepModel) and term.source:
                    walk(term.source)

        for script in self.get_all():
            walk(self.parse(script=script))
        return found

    def flatten(self, terms) -> list:
        """A step's source terms, however deep an action nested them."""
        if not terms:
            return []
        if isinstance(terms, SchemaStepModel):
            return self.flatten(terms.source)
        if isinstance(terms, (list, tuple)):
            return [found for term in terms for found in self.flatten(term)]
        return [terms]

    def melted(self) -> dict[int, dict[str, str]]:
        """The fields each step reads after an earlier step melted them into rows, each with the action that melted
        it, by the reading step's place among the steps, from 0; a step reading none is left out."""
        gone, found = {}, {}
        for place, script in enumerate(self.get_all()):
            step = self.parse(script=script)
            action = self.parser.get_action_class(actn=step.action)
            names = [term.name for term in self.flatten(step.source) if isinstance(term, FieldModel)]
            if read := {name: gone[name] for name in names if name in gone}:
                found[place] = read
            if action.melts:
                gone |= {name: step.action.name for name in names}
        return found

    def transform_all(
        self, *, df: pl.DataFrame, each: Callable[[int, ActionScriptModel, pl.DataFrame], None] | None = None
    ) -> pl.DataFrame:
        """The table with every step run on it in order, each destination column under `DESTINATION`.

        Parameters:
          df: The table.
          each: Called after each step with its place, from 0, its script, and the table it left.

        Returns:
          The table.
        """
        for place, script in enumerate(self.get_all()):
            df = self.transform(df=df, script=script)
            if each:
                each(place, script, df)
        return df

    def set_schema(
        self, *, schema_source: SchemaDefinition | None = None, schema_destination: SchemaDefinition | None = None
    ) -> None:
        """Set the schemas the steps map between, every destination field unmapped until a step builds it.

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
                        f"Field `{field.name}` of `{schema.get.name}` begins with `{prefix}`, which whyqd keeps for "
                        "columns it builds. Rename the field. [whyqd:name-reserved]"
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
        """Mark the destination fields a step builds as mapped."""
        if fields is None:
            return
        if not isinstance(fields, list):
            fields = [fields]
        for f in fields:
            # A script's name finds the source field first, where both schemas have one of that name
            target = self.schema_destination.fields.get(name=f.name) or f
            self.uncrossed = self.uncrossed - {target.uuid}

    def recount(self) -> None:
        """Count again, from every step, the destination fields none builds, as a removal or change needs: a field
        two steps build stays mapped while either remains."""
        self.uncrossed = {field.uuid for field in self.schema_destination.get.fields}
        for step in self.multi:
            self.reconcile_crosswalk(fields=self.parse(script=step).destination)
