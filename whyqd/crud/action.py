# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Callable, Iterable
from typing import ClassVar, TYPE_CHECKING
from uuid import UUID

from whyqd.crud.base import CRUDBase
from whyqd.dtypes import (
    ConformanceFinding,
    ExtensionKind,
    FieldFamilies,
    FieldType,
    FindingKind,
    SourceTermFinding,
    TextOutput,
)
from whyqd.models import (
    ActionScriptModel,
    CategoryModel,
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
from whyqd.parsers.termlist import TermListParser
from whyqd.crosswalk.base import BaseSchemaAction, BaseMorphAction, BaseCategoryAction

if TYPE_CHECKING:
    import polars as pl
    from whyqd.core import SchemaDefinition


class CRUDAction(CRUDBase[ActionScriptModel]):
    """The actions of a crosswalk, as `crosswalk.actions`: add, change, and remove them.

    A [CrosswalkDefinition](crosswalk.md) creates this for you. The actions are performed in order.

    A script reads from left to right: perform this **action**, to create this **destination field**, from these
    **source fields**. Each action, and its script, is described under Actions in the reference, such as
    [`RENAME`](../actions/rename.md).

    Parameters:
      schema_source: The source schema, as a [SchemaDefinition](schema.md).
      schema_destination: The destination schema, as a [SchemaDefinition](schema.md).

    Examples:
      ```python
      import whyqd as qd

      crosswalk = qd.CrosswalkDefinition(
          schema_source={
              "name": "world_bank",
              "fields": [
                  {"name": "Country Code", "type": "string"},
                  {"name": "1960", "type": "string"},
                  {"name": "1961", "type": "string"},
              ],
          },
          schema_destination={
              "name": "urban_population",
              "fields": [
                  {"name": "country_code", "type": "string"},
                  {"name": "year", "type": "year"},
                  {"name": "population", "type": "integer"},
              ],
          },
      )
      crosswalk.actions.add_multi(
          terms=[
              "RENAME > 'country_code' < ['Country Code']",
              "PIVOT_LONGER > ['year', 'population'] < ['1960', '1961']",
          ]
      )
      ```
    """

    # The prefix of a destination column during a run, so that it cannot replace a source column of the same name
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
        """Return one action.

        Parameters:
          name: The action's UUID, as a crosswalk may have the same script twice.

        Returns:
          The action's model, or `None` if there is no such action.
        """
        uid = self.get_hex(name=name)
        if self.multi:
            return next((m for m in self.multi if m.uuid.hex == uid), None)
        return None

    def add(self, *, term: str | ActionScriptModel, before: int | None = None) -> None:
        """Validate an action, and add it to the crosswalk.

        Parameters:
          term: The action's script. Or, to specify its `policy`, `reason`, or `correspondence` too, a dictionary
            conforming to the [ActionScriptModel][whyqd.models.ActionScriptModel], or the model.
          before: The position of the action to add it before, counted from 0. By default, it is added last.

        Raises:
          ValueError: If the script is invalid, or there is no action at `before`. The message describes what to
            correct.

        Examples:
          ```python
          crosswalk.actions.add(term="DEBLANK", before=0)
          print(crosswalk.actions.get_all()[0].script)
          ```

          ```text
          DEBLANK
          ```
        """
        if before is not None and not 0 <= before < len(self.multi):
            raise ValueError(self.absent(place=before, count=len(self.multi)))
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
        """Return the error message for a position at which there is no action."""
        holds = f"Its actions are 0 to {count - 1}" if count else "It has no actions"
        return f"The crosswalk has no action {place}. {holds}. [whyqd:action-absent]"

    def update(self, *, term: ActionScriptModel | dict) -> None:
        """Replace an action, in the same position.

        The whole action is replaced, so specify its `policy`, `reason`, and `correspondence` again if it has them.

        Parameters:
          term: A dictionary conforming to the [ActionScriptModel][whyqd.models.ActionScriptModel], or the model, with
            the `uuid` of the action to replace.

        Raises:
          ValueError: If there is no action with that `uuid`, or the new action is invalid.

        Examples:
          ```python
          (rename, _) = crosswalk.actions.get_all()
          script = "RENAME > 'country_code' < ['1960']"
          crosswalk.actions.update(term={"uuid": rename.uuid, "script": script})
          print(crosswalk.actions.get_all()[0].script)
          ```

          ```text
          RENAME > 'country_code' < ['1960']
          ```
        """
        # Validated whole, as `model_copy` can set a key without validating it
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
        """Remove one action. If there is no such action, nothing changes.

        Parameters:
          name: The action's UUID.

        Examples:
          ```python
          (rename, _) = crosswalk.actions.get_all()
          crosswalk.actions.remove(name=rename.uuid)
          print([field.name for field in crosswalk.actions.validate()])
          ```

          ```text
          ['country_code']
          ```
        """
        script = self.get(name=name)
        if script:
            self.multi[:] = [m for m in self.multi if m.uuid.hex != script.uuid.hex]
            self.recount()

    def reset(self) -> None:
        """Remove every action."""
        super().reset()
        if self.schema_destination:
            self.recount()

    def parse(
        self, *, script: str | ActionScriptModel | CategoryScriptModel
    ) -> SchemaScriptModel | MorphScriptModel | CategoryScriptModel:
        """Parse an action's script, and validate it against the schemas.

        Parameters:
          script: The action's script, or its model. A script `expand` has already parsed is returned as it is.

        Returns:
          The parsed script: a `SchemaScriptModel`, `MorphScriptModel`, or `CategoryScriptModel`, by the kind of action.

        Raises:
          ValueError: If the script is invalid, the schemas are not set, or the action cannot use its `policy` or
            `correspondence`.

        Examples:
          ```python
          parsed = crosswalk.actions.parse(script="RENAME > 'country_code' < ['Country Code']")
          print(parsed.action.name, [field.name for field in parsed.source])
          ```

          ```text
          RENAME ['Country Code']
          ```
        """
        if isinstance(script, CategoryScriptModel):
            return script
        if isinstance(script, ActionScriptModel):
            self.fits(script=script)
            parsed = [self.parse(script=each) for each in self.expand(script=script)]
            return parsed[0]
        action = self.get_action(script=script)
        return self.get_action_parser(script=script, action=action).parse(script=script, action=action)

    def reference(self, *, given: Iterable[CorrespondenceModel] = (), fetch: bool = False) -> None:
        """Set the correspondences that the actions can reference, and whether to download one that is not stored."""
        self.given = list(given)
        self.fetch = fetch

    def correspondence(self, *, reference: ReferenceModel) -> CorrespondenceModel:
        """Return the correspondence an action references, finding it only once."""
        key = reference.checksum.checksumValue
        if key not in self.correspondences:
            self.correspondences[key] = self.correspondence_parser.find(
                reference=reference, given=self.given, fetch=self.fetch
            )
        return self.correspondences[key]

    def placed(self) -> list[tuple[int, ActionScriptModel, str]]:
        """Return each script as it is performed, with its action and the action's position, counted from 0."""
        return [
            (place, script, each) for place, script in enumerate(self.get_all()) for each in self.expand(script=script)
        ]

    def expand(self, *, script: str | ActionScriptModel) -> list[str | CategoryScriptModel]:
        """Return the scripts performed for an action, which are several for a `CATEGORISE` with a correspondence.

        A `CATEGORISE` with a correspondence is performed as one parsed script for each destination term the
        correspondence maps to, in the order each first appears among its mappings, whatever this source contains, so
        that a list field has the same items for every source. Each assigns every source term mapped to its term. A
        source term mapped to `sssom:NoTermFound` is not assigned, so its rows have the destination field's default, or
        no value. An unmapped term is an error when the crosswalk is run (`TransformDefinition.conform`).

        Raises:
          ValueError: If the script contains terms as well as a correspondence, or the correspondence references its term
            list without a checksum, is for a different term list, maps none of the source terms, maps one of them to
            several terms for a field that contains one value, or maps to a term the list lacks.
        """
        if not isinstance(script, ActionScriptModel):
            return [script]
        if script.correspondence is None:
            return [script.script]
        destination, source = self.referencing_fields(script=script.script)
        model = self.correspondence(reference=script.correspondence)
        referenced = script.correspondence.source
        if model.object.checksum is None:
            raise ValueError(
                (
                    f"Correspondence `{referenced}` references term list `{model.object.source}` without its checksum, so "
                    "whyqd cannot tell which terms it maps to. Add the checksum to its `object`. "
                    "[whyqd:correspondence-unpinned]"
                )
            )
        if destination.termList is None or model.object.checksum != destination.termList.checksum:
            raise ValueError(
                (
                    f"Action `{script.script}` references correspondence `{referenced}`, which maps to a different term "
                    f"list from the one field `{destination.name}` references. Reference a correspondence for that term "
                    "list. [whyqd:correspondence-mismatched]"
                )
            )
        own = {str(c.name): c for c in (source.constraints.category if source.constraints else None) or []}
        several = self.correspondence_parser.diagnose(model=model, source_terms=own)[SourceTermFinding.SEVERAL]
        if several and destination.dtype != FieldType.LIST.value:
            names = FindingModel.listed([f"`{source_term}`" for source_term in several])
            raise ValueError(
                (
                    f"Correspondence `{referenced}` maps {names} of field `{source.name}` each to several terms, but "
                    f"field `{destination.name}` contains one value. Remove all but one mapping for each, or specify the "
                    "field as a list. [whyqd:correspondence-several]"
                )
            )
        if not any(mapping.subject in own for mapping in model.mappings):
            raise ValueError(
                (
                    f"Correspondence `{referenced}` maps none of the source terms of field `{source.name}`, so action `"
                    f"{script.script}` assigns nothing. Reference a correspondence that maps that field's terms. "
                    "[whyqd:correspondence-mismatched]"
                )
            )
        terms = {}
        for mapping in model.mappings:
            if mapping.target != MappingModel.NO_TERM:
                terms.setdefault(mapping.target, []).append(mapping.subject)
        categories = {key: c for c in destination.constraints.category for key in (c.iri, c.code) if key}
        action = self.get_action(script=script.script)
        expanded = []
        for term, subjects in terms.items():
            if term not in categories:
                parser = self.get_action_parser(script=script.script, action=action)
                raise ValueError(parser.unknown_term(term=term, field=destination, is_source=False))
            category = categories[term]
            TermListParser().written(field=destination, category=category)
            # A source term this source lacks is assigned as one, though it matches no cell, so the slot is the same
            assigned = [own.get(subject) or CategoryModel(name=subject) for subject in dict.fromkeys(subjects)]
            expanded.append(
                CategoryScriptModel(
                    action=action.settings,
                    destination=destination,
                    source=source,
                    category=category,
                    assigned=assigned,
                    unassigned=[c for c in own.values() if c not in assigned],
                )
            )
        return expanded

    def unmapped(self, *, df: pl.DataFrame) -> dict[int, dict[str, int]]:
        """Return the unmapped terms of each action that references a correspondence, by the action's position.

        A source term mapped to `sssom:NoTermFound` is deliberately mapped to no term, so it is not included.

        Parameters:
          df: The source data, before any action is performed.

        Returns:
          The number of cells that contain each unmapped term. An action without any is left out.
        """
        found = {}
        for place, script in enumerate(self.get_all()):
            if script.correspondence is None:
                continue
            _, source = self.referencing_fields(script=script.script)
            if source.name not in df.columns:
                continue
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
        """Return an error for each action with an unmapped term.

        Parameters:
          df: The source data, before any action is performed.
          places: Each action's position in the crosswalk, if these actions are only some of it.
        """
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

    def categorised(self) -> dict[str, bool]:
        """Return each source field whose terms a `CATEGORISE` assigns, and whether one does so by a correspondence.

        A field whose categories are only whether it has a value has no terms, so it is left out.
        """
        found = {}
        source_fields = {field.uuid for field in self.schema_source.fields.get_all()}
        for script in self.get_all():
            by_correspondence = script.correspondence is not None
            if by_correspondence:
                _, source = self.referencing_fields(script=script.script)
            else:
                parsed = self.parse(script=script)
                if not isinstance(parsed, CategoryScriptModel) or not parsed.assigned:
                    continue
                source = parsed.source
            terms = source.constraints.category if source.constraints else None
            if source.uuid not in source_fields or not terms or any(isinstance(term.name, bool) for term in terms):
                continue
            found[source.name] = found.get(source.name, False) or by_correspondence
        return found

    def unlisted(self, *, df: pl.DataFrame) -> dict[str, dict[str, int]]:
        """Return the source terms that are none of their field's categories, for each field in `categorised`.

        Parameters:
          df: The source data, each value coerced to its field's type, before any action is performed.

        Returns:
          The number of cells that contain each unlisted term, by the field's name. A field without any is left out.
        """
        found = {}
        for name in self.categorised():
            field = self.schema_source.fields.get(name=name)
            if name not in df.columns or field.dtype == FieldType.LIST.value:
                continue
            # As the action compares them, so that a typed value is listed here if the action can assign it
            cells = BaseCategoryAction().text(df[name], field)
            cells = cells.filter(~cells.is_in([str(category.name) for category in field.constraints.category]))
            # Counting has a cost even where there is nothing to count, as there usually is not
            if cells.is_empty():
                continue
            counts = self.schema_source.fields.source_terms(name=name, terms=cells)
            if unlisted := {term: n for term, n in counts.items() if term.strip()}:
                found[name] = unlisted
        return found

    def unlisted_findings(self, *, df: pl.DataFrame) -> list[FindingModel]:
        """Return a finding for each field with an unlisted term.

        It is an error if an action references a correspondence for the field, as the correspondence may map the term,
        and the action still cannot assign it. Otherwise it is a warning.

        Parameters:
          df: The source data, as `unlisted` accepts it.
        """
        by_correspondence = self.categorised()
        findings = []
        for name, terms in self.unlisted(df=df).items():
            names, cells = FindingModel.listed([f"`{term}`" for term in terms]), sum(terms.values())
            findings.append(
                FindingModel(
                    code=ConformanceFinding.TERM_UNLISTED.value,
                    kind=FindingKind.ERROR if by_correspondence[name] else FindingKind.WARNING,
                    message=(
                        f"Field `{name}` has source terms that its schema does not list, so no action can assign them: "
                        f"{names}, in {cells} cell{'s' if cells != 1 else ''}. Derive the field's categories again, and "
                        "update the crosswalk's source schema."
                    ),
                    field=name,
                    count=cells,
                )
            )
        return findings

    def referencing_fields(self, *, script: str) -> tuple[FieldModel, FieldModel]:
        """Return the destination and source fields of a `CATEGORISE` that references a correspondence.

        Raises:
          ValueError: If the script contains terms as well as a correspondence, or uses a field that is not in its
            schema.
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
        """Raise an error if an action cannot use its `policy` or `correspondence`.

        Only an action that produces text can use a policy, with one for each destination field if it has several. Only
        `CATEGORISE` can use a correspondence.

        Raises:
          ValueError: If the action cannot use one of them. The message describes what to move or change.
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
        """Load the extension actions that a crosswalk specifies, so that its scripts can use them.

        Parameters:
          extensions: The crosswalk's extensions. Any extension type among them is ignored, as a schema loads those.

        Raises:
          ValueError: If an action cannot be loaded.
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
        """Return the destination fields that no action creates yet.

        Parameters:
          required: Return only those that are required.

        Returns:
          The fields' models. The list is empty once every field has an action.

        Examples:
          ```python
          print(crosswalk.actions.validate())
          ```

          ```text
          []
          ```
        """
        if required:
            return [
                f
                for f in self.schema_destination.get.fields
                if f.uuid in self.uncrossed and f.constraints and f.constraints.required
            ]
        return [f for f in self.schema_destination.get.fields if f.uuid in self.uncrossed]

    def transform(self, *, df: pl.DataFrame, script: str | ActionScriptModel | CategoryScriptModel) -> pl.DataFrame:
        """Perform one action on a dataframe.

        Parameters:
          df: The data so far.
          script: The action's script, or its model, or a script `expand` has parsed.

        Returns:
          The data after the action, with each destination column's name prefixed by `DESTINATION`.
        """
        if isinstance(script, CategoryScriptModel):
            action, parsed = self.parser.get_action_class(actn=script.action)(), script
        else:
            script = script.script if isinstance(script, ActionScriptModel) else script
            action = self.get_action(script=script)
            parsed = self.get_action_parser(script=script, action=action).parse(script=script, action=action)
        df, parsed = self.unnested(df=df, parsed=self.namespaced(parsed=parsed))
        return action.transform(df=df, script=parsed)

    def unnested(
        self, *, df: pl.DataFrame, parsed: SchemaScriptModel | MorphScriptModel | CategoryScriptModel, place: str = ""
    ) -> tuple[pl.DataFrame, SchemaScriptModel | MorphScriptModel | CategoryScriptModel]:
        """Perform each script nested in another, at any depth, and replace it with the column it produces.

        Each column's name has its position in the script, such as `__nested__3` or, inside that, `__nested__3.1`.

        Returns:
          The data with those columns, and the script that uses them.
        """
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
        """Return a parsed script with the prefix `DESTINATION` on each field that only the destination schema has.

        Such a field is one the action creates, or one an earlier action created. Nested scripts are included.
        """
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
        """Return a field with the prefix `DESTINATION` on its name."""
        return field.model_copy(update={"name": f"{self.DESTINATION}{field.name}"})

    def rows(self) -> dict[int, list[int]]:
        """Return the row indexes in each script, by the action's position. An action without any is left out."""
        found = {}
        for place, script in enumerate(self.get_all()):
            parsed = self.parse(script=script)
            if isinstance(parsed, (MorphScriptModel, CategoryScriptModel)) and parsed.rows:
                found[place] = parsed.rows
        return found

    def reads(self) -> dict[str, int]:
        """Return the position of the first action to read each source field. A field no action reads is left out."""
        found = {}
        source = {field.name: field.uuid for field in self.schema_source.fields.get_all()}
        for place, script in enumerate(self.get_all()):
            for term in self.flatten(self.parse(script=script).source):
                if isinstance(term, FieldModel) and source.get(term.name) == term.uuid:
                    found.setdefault(term.name, place)
        return found

    def named(self) -> set[str]:
        """Return the name of every action the crosswalk performs, in capitals, including those in nested scripts."""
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
        """Return a script's source fields as one list, including those in nested scripts."""
        if not terms:
            return []
        if isinstance(terms, SchemaScriptModel):
            return self.flatten(terms.source)
        if isinstance(terms, (list, tuple)):
            return [found for term in terms for found in self.flatten(term)]
        return [terms]

    def melted(self) -> dict[int, dict[str, str]]:
        """Return the fields each action uses after an earlier action has pivoted them into rows, which is an error.

        Returns:
          The action that pivoted each field, by the position of the action that uses it. An action without any is left
          out.
        """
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
        """Return the destination fields each action uses before any action has created them, which is an error.

        Returns:
          The fields' names, by the position of the action that uses them. An action without any is left out.
        """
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

    def missing(self, *, columns: Iterable[str]) -> dict[int, list[str]]:
        """Return the source fields each action uses that are not among a data source's columns, which is an error.

        Parameters:
          columns: The names of the data source's columns.

        Returns:
          The fields' names, by the position of the action that uses them. An action without any is left out.
        """
        columns = set(columns)
        absent = {field.uuid for field in self.schema_source.fields.get_all() if field.name not in columns}
        found = {}
        for place, script in enumerate(self.get_all()):
            read = [term for term in self.flatten(self.parse(script=script).source) if isinstance(term, FieldModel)]
            if names := list(dict.fromkeys(term.name for term in read if term.uuid in absent)):
                found[place] = names
        return found

    def used_as_text(self) -> set[str]:
        """Return the names of the source fields whose values these actions use as text.

        An action uses a value as text if it assigns it to a text field, joins or separates it, or matches it as a
        source term. A value is included if a later action does so, through the destination field it was assigned to.
        """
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
        """Perform every action on a dataframe, in order.

        Parameters:
          df: The source data.
          each: A function to call after each action, with the action's position, its model, and the data so far.

        Returns:
          The data after every action, with each destination column's name prefixed by `DESTINATION`.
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
        """Set the schemas against which each action is validated.

        Parameters:
          schema_source: The source schema, as a [SchemaDefinition](schema.md).
          schema_destination: The destination schema, as a [SchemaDefinition](schema.md).

        Raises:
          ValueError: If either schema is missing, or a field's name begins with a prefix that whyqd reserves.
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
        """Return the action that a script performs.

        Parameters:
          script: The action's script.

        Returns:
          An instance of the action's class.

        Raises:
          ValueError: If the script does not begin with the name of an action.
        """
        action = self.parser.get_action_from_script(script=script)
        return self.parser.get_action_class(actn=action)()

    def get_action_parser(
        self, *, script: str, action: BaseSchemaAction | BaseMorphAction | BaseCategoryAction | None = None
    ) -> ActionParser | MorphParser | CategoryParser:
        """Return the parser for a script's kind of action, with the schemas set.

        Parameters:
          script: The action's script.
          action: An instance of the action's class, if you already have it.

        Returns:
          An `ActionParser`, `MorphParser`, or `CategoryParser`.

        Raises:
          ValueError: If the script does not begin with the name of an action.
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
        """Record that an action creates these destination fields."""
        if fields is None:
            return
        if not isinstance(fields, list):
            fields = [fields]
        for f in fields:
            # A script's name finds the source field first, where both schemas have one of that name
            target = self.schema_destination.fields.get(name=f.name) or f
            self.uncrossed = self.uncrossed - {target.uuid}

    def recount(self) -> None:
        """Determine again which destination fields no action creates, after an action is removed or replaced."""
        self.uncrossed = {field.uuid for field in self.schema_destination.get.fields}
        for action in self.multi:
            self.reconcile_crosswalk(fields=self.parse(script=action).destination)
