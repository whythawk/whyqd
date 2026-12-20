# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Iterable
from pathlib import Path

from whyqd.config.patterns import PythonPatterns
from whyqd.dtypes import FindingKind, TermChange
from whyqd.models import (
    ActionScriptModel,
    CatalogueModel,
    CategoryScriptModel,
    CorrespondenceModel,
    CrosswalkModel,
    CrosswalkReportModel,
    DataSourceModel,
    ExtensionModel,
    FindingModel,
    ProposalModel,
    SchemaModel,
    TermListModel,
)
from whyqd.core import SchemaDefinition
from whyqd.core.termlist import TermListDefinition
from whyqd.core.correspondence import CorrespondenceDefinition
from whyqd.crud import CRUDAction
from whyqd.core.base import BaseDefinition


class CrosswalkDefinition(BaseDefinition):
    """Define a crosswalk: the mapping of a source schema's fields to a destination schema's, as a series of actions.

    A crosswalk is between schemas, not data, so you can use it for any source data that has the same source schema.
    [Define a crosswalk](../workflow/crosswalk.md) describes how to design one.

    Parameters:
      crosswalk: A saved crosswalk's path, a dictionary conforming to the
        [CrosswalkModel][whyqd.models.CrosswalkModel], or the model.
      schema_source: The source schema, as a [SchemaDefinition](schema.md), a saved schema's path, a dictionary, or the
        model.
      schema_destination: The destination schema, in the same way.
      term_lists: Term lists that the schemas' fields reference, as `set` uses them.
      correspondences: Correspondences that the actions reference, as `set` uses them.
      fetch: Download a referenced term list or correspondence that you do not specify and have not stored.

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

    def __init__(
        self,
        *,
        crosswalk: CrosswalkModel | dict | Path | str | None = None,
        schema_source: SchemaDefinition | SchemaModel | dict | Path | str | None = None,
        schema_destination: SchemaDefinition | SchemaModel | dict | Path | str | None = None,
        term_lists: Iterable[TermListModel | TermListDefinition] = (),
        correspondences: Iterable[CorrespondenceModel | CorrespondenceDefinition] = (),
        fetch: bool = False,
    ) -> None:
        super().__init__(model_name="crosswalk")
        self.crud = CRUDAction()
        self.schema_source = SchemaDefinition()
        self.schema_destination = SchemaDefinition()
        self.set(
            crosswalk=crosswalk,
            schema_source=schema_source,
            schema_destination=schema_destination,
            term_lists=term_lists,
            correspondences=correspondences,
            fetch=fetch,
        )

    def _refresh_model_terms(self) -> None:
        """Update the model from this definition's actions."""
        if self.model:
            self.model.actions = self.crud.get_all()

    def _refresh_model_fields(self) -> None:
        """Update this definition's actions from the model."""
        self.crud.reset()
        if self.model and self.model.actions:
            self.crud.add_multi(terms=self.model.actions)

    @property
    def get(self) -> CrosswalkModel | None:
        """The crosswalk's model, its schemas and actions included."""
        self._refresh_model_terms()
        return self.model

    def set(
        self,
        *,
        crosswalk: CrosswalkModel | dict | Path | str | None = None,
        schema_source: SchemaDefinition | SchemaModel | dict | Path | str | None = None,
        schema_destination: SchemaDefinition | SchemaModel | dict | Path | str | None = None,
        drop: list[int] | None = None,
        term_lists: Iterable[TermListModel | TermListDefinition] = (),
        correspondences: Iterable[CorrespondenceModel | CorrespondenceDefinition] = (),
        fetch: bool = False,
    ) -> None:
        """Create the crosswalk, or update it.

        An update replaces only what you specify. If you replace a schema, every action is validated against the new one.

        whyqd looks for each term list and correspondence that the crosswalk references in those you specify, then among
        your stored copies.

        Parameters:
          crosswalk: A saved crosswalk's path, a dictionary conforming to the
            [CrosswalkModel][whyqd.models.CrosswalkModel], or the model.
          schema_source: The source schema, as a [SchemaDefinition](schema.md), a saved schema's path, a dictionary, or
            the model.
          schema_destination: The destination schema, in the same way.
          drop: The positions of actions to leave out, counted from 0, such as the invalid ones that `diagnose` proposes
            leaving out.
          term_lists: Term lists that the schemas' fields reference.
          correspondences: Correspondences that the `CATEGORISE` actions reference.
          fetch: Download a referenced term list or correspondence that you do not specify and have not stored, from the
            address in the reference.

        Raises:
          ValueError: If an action is invalid, or a referenced term list or correspondence cannot be found, or is not
            the version referenced.

        Examples:
          ```python
          crosswalk.set(crosswalk={"name": "urban", "title": "World Bank to urban"})
          print(crosswalk.get.title, len(crosswalk.get.actions))
          ```

          ```text
          World Bank to urban 2
          ```
        """
        # So that an update starts from the actions and the schemas as they are now
        self._refresh_model_terms()
        if self.model and self.model.schemaSource:
            self.model.schemaSource = self.schema_source.get
        if self.model and self.model.schemaDestination:
            self.model.schemaDestination = self.schema_destination.get
        self.model = self.definitions.build(kind=CrosswalkModel, source=crosswalk, model=self.model)
        self.crud.extend(extensions=self.model.extensions)
        self.crud.reference(
            given=[c.get if isinstance(c, CorrespondenceDefinition) else c for c in correspondences], fetch=fetch
        )
        if drop:
            self.model.actions = [action for place, action in enumerate(self.model.actions or []) if place not in drop]
        lists = {"term_lists": term_lists, "fetch": fetch}
        if self.model.schemaSource and not schema_source:
            self.schema_source.set(schema=self.model.schemaSource, **lists)
        elif schema_source:
            if isinstance(schema_source, SchemaDefinition):
                self.schema_source = schema_source
            else:
                self.schema_source.set(schema=schema_source, **lists)
            self.model.schemaSource = self.schema_source.get
        if self.model.schemaDestination and not schema_destination:
            self.schema_destination.set(schema=self.model.schemaDestination, **lists)
        elif schema_destination:
            if isinstance(schema_destination, SchemaDefinition):
                self.schema_destination = schema_destination
            else:
                self.schema_destination.set(schema=schema_destination, **lists)
            self.model.schemaDestination = self.schema_destination.get
        if self.model.schemaSource and self.model.schemaDestination:
            self.crud.set_schema(schema_source=self.schema_source, schema_destination=self.schema_destination)
            self._refresh_model_fields()

    def unmapped(self, *, data_source: DataSourceModel | dict | Path | str) -> dict[int, dict[str, int]]:
        """Return the unmapped terms in a data source, for each action that references a correspondence.

        An unmapped term is an error when you run the crosswalk. Map each one with `CorrespondenceDefinition.add`, to a
        destination term, or to `sssom:NoTermFound` if it has none. Then reference the correspondence's new version in
        the action.

        Parameters:
          data_source: The data source, as a saved definition's path, a dictionary, or the model.

        Returns:
          The number of cells that contain each unmapped term, by the action's position, counted from 0. The dictionary
          is empty if every source term is mapped.
        """
        table, _ = self.source_tables(data_source=data_source)
        return self.crud.unmapped(df=table)

    def unlisted(self, *, data_source: DataSourceModel | dict | Path | str) -> dict[str, dict[str, int]]:
        """Return the source terms in a data source that the source schema does not list as categories.

        If you use a crosswalk again, the new source may contain a term that the source schema, derived from an earlier
        source, does not list. No `CATEGORISE` action can assign it. Derive the field's categories again with
        `fields.set_categories`, update the crosswalk with `set`, and then assign each term that needs one.

        A term that the schema lists, but that no action assigns, was left out on purpose, so it is not returned.

        Parameters:
          data_source: The data source, as a saved definition's path, a dictionary, or the model.

        Returns:
          The number of cells that contain each unlisted term, by the name of the source field. The dictionary is empty
          if every term is listed.
        """
        _, coerced = self.source_tables(data_source=data_source)
        return self.crud.unlisted(df=coerced)

    def source_tables(self, *, data_source: DataSourceModel | dict | Path | str) -> tuple:
        """Open a data source's file, and return its values as text, and as a run coerces them for the actions."""
        from whyqd.reading.conformance import ConformanceParser
        from whyqd.sources.datasource import DataSourceParser

        table, types, _, _ = DataSourceParser().typed_table(source=self.source_model(data_source=data_source))
        conformance = ConformanceParser()
        conformance.extend(types=self.schema_source.types())
        coerced = conformance.source(
            table=table,
            types=types,
            fields=self.schema_source.fields.get_all(),
            missing=self.schema_source.get.missingValues,
            inputs={},
        )
        return table, coerced

    def source_model(self, *, data_source: DataSourceModel | dict | Path | str) -> DataSourceModel:
        """Return a data source's model, and import it first if it is saved."""
        if isinstance(data_source, DataSourceModel):
            return data_source
        return self.definitions.build(kind=DataSourceModel, source=data_source)

    @property
    def actions(self) -> CRUDAction:
        """The crosswalk's actions, to add, change, or remove, as [Actions](action.md) describes.

        Raises:
          ValueError: If you have not set both schemas.
        """
        if not self.model.schemaSource or not self.model.schemaDestination:
            raise ValueError(
                (
                    f"Crosswalk `{self.model.name}` needs a source schema and a destination schema. Set both before its "
                    "actions. [whyqd:crosswalk-schemas]"
                )
            )
        return self.crud

    @classmethod
    def catalogue(cls, *, extensions: list[ExtensionModel] | None = None) -> CatalogueModel:
        """Return every action you can use in a script, each with its templates and examples.

        Parameters:
          extensions: A crosswalk's extensions, to include their actions.

        Returns:
          The catalogue. Its `get` returns one action's entry by name.

        Examples:
          ```python
          entry = qd.CrosswalkDefinition.catalogue().get("RENAME")
          print(entry.templates)
          ```

          ```text
          ["RENAME > 'destination_field' < ['source_field']"]
          ```
        """
        from whyqd.parsers.catalogue import CatalogueParser

        actions = CRUDAction()
        actions.extend(extensions=extensions or [])
        return CatalogueParser().build(actions=actions.parser.known)

    def validate(self, *, data_source: DataSourceModel | dict | Path | str | None = None) -> bool:
        """Confirm that the crosswalk is valid, or raise its first error.

        This is the same check as `diagnose`, which reports every error at once. A warning does not make a crosswalk
        invalid.

        Parameters:
          data_source: The data source you will transform, as a saved definition's path, a dictionary, or the model, to
            validate the rows and source terms in the actions too.

        Returns:
          `True` if the crosswalk is valid.

        Raises:
          ValueError: If the crosswalk has an error. If it has several, the message includes how many.

        Examples:
          ```python
          print(crosswalk.validate())
          ```

          ```text
          True
          ```
        """
        report = self.examine(data_source=data_source, warned=False)
        errors = [finding for finding in report.findings if finding.kind == FindingKind.ERROR.value]
        if not errors:
            return True
        first, count = errors[0], len(errors)
        if count == 1:
            raise ValueError(str(first))
        where = "" if first.action is None else f", at action {first.action}"
        raise ValueError(
            (
                f"Crosswalk `{report.name}` has {count} errors. The first{where}: {first.message} Run `diagnose` to "
                f"report them all. [whyqd:{first.code}]"
            )
        )

    def diagnose(
        self,
        *,
        crosswalk: CrosswalkModel | dict | Path | str | None = None,
        schema_source: SchemaDefinition | SchemaModel | dict | Path | str | None = None,
        schema_destination: SchemaDefinition | SchemaModel | dict | Path | str | None = None,
        data_source: DataSourceModel | dict | Path | str | None = None,
        propose: bool = False,
        term_lists: Iterable[TermListModel | TermListDefinition] = (),
        correspondences: Iterable[CorrespondenceModel | CorrespondenceDefinition] = (),
        fetch: bool = False,
        moving_to: dict[str, TermListModel | TermListDefinition] | None = None,
    ) -> CrosswalkReportModel:
        """Report every error in a crosswalk at once, without running it.

        Nothing is changed, this definition included. An error is one of:

        - An action whose script is invalid.
        - An action that uses a field after an earlier action has pivoted it into rows, or a destination field before any
          action has created it.
        - A required destination field that no action creates.
        - With a data source, an action that specifies a row that is not in the data, or whose correspondence does not
          map one of the source terms, or may map one that the source schema does not list as a category.

        An action that assigns a retired term is a warning. With a data source, so is a source term that the source
        schema does not list, if the terms are written in the scripts.

        Specify `moving_to` before you reference another version of a term list, to find which actions, and which
        fields' defaults, it affects. A term that it removes, or whose term label it changes, is an error. A term that
        it retires is a warning.

        Parameters:
          crosswalk: A saved crosswalk's path, a dictionary, or the model. By default, this crosswalk.
          schema_source: The source schema, if the saved crosswalk does not contain it.
          schema_destination: The destination schema, if the saved crosswalk does not contain it.
          data_source: The data source you will transform, as a saved definition's path, a dictionary, or the model.
          propose: Also propose a correction, where there is one: to leave out an invalid action, to assign the term that
            replaces a retired one, or to use a term's IRI instead of its label.
          term_lists: Term lists that a saved crosswalk's schemas reference.
          correspondences: Correspondences that a saved crosswalk's actions reference.
          fetch: Download a term list or correspondence that a saved crosswalk references, if you do not specify it and
            have not stored it.
          moving_to: The other version of each term list, by the `source` in the fields' reference to it.

        Returns:
          The report. Its findings are in the order of the actions, followed by any that are not about one action.

        Raises:
          ValueError: If a term list in `moving_to` is not a version of the one referenced.

        Examples:
          ```python
          crosswalk.schema_destination.fields.add(
              term={"name": "region", "type": "string", "constraints": {"required": True}}
          )
          for finding in crosswalk.diagnose().findings:
              print(finding.kind, finding.code)
          ```

          ```text
          error crosswalk-required
          ```
        """
        return self.examine(
            crosswalk=crosswalk,
            schema_source=schema_source,
            schema_destination=schema_destination,
            data_source=data_source,
            propose=propose,
            term_lists=term_lists,
            correspondences=correspondences,
            fetch=fetch,
            moving_to=moving_to,
        )

    def examine(
        self,
        *,
        crosswalk: CrosswalkModel | dict | Path | str | None = None,
        schema_source: SchemaDefinition | SchemaModel | dict | Path | str | None = None,
        schema_destination: SchemaDefinition | SchemaModel | dict | Path | str | None = None,
        data_source: DataSourceModel | dict | Path | str | None = None,
        propose: bool = False,
        term_lists: Iterable[TermListModel | TermListDefinition] = (),
        correspondences: Iterable[CorrespondenceModel | CorrespondenceDefinition] = (),
        fetch: bool = False,
        moving_to: dict[str, TermListModel | TermListDefinition] | None = None,
        warned: bool = True,
    ) -> CrosswalkReportModel:
        """Return the report that `diagnose` describes, and whose errors `validate` raises.

        Parameters:
          warned: Open the data source's file even if it could cause only a warning. A run validates the crosswalk
            before it opens the file itself, so `validate` does not open it twice for a warning.
        """
        model = self.get if crosswalk is None else self.definitions.build(kind=CrosswalkModel, source=crosswalk)
        if crosswalk is None:
            # Its own schemas, as they have already found the term lists they reference
            schema_source = schema_source or self.schema_source
            schema_destination = schema_destination or self.schema_destination
            correspondences = [*self.crud.given, *self.crud.correspondences.values()]
        checked = CrosswalkDefinition()
        checked.set(
            crosswalk=model.model_copy(update={"actions": []}),
            schema_source=schema_source,
            schema_destination=schema_destination,
            term_lists=term_lists,
            correspondences=correspondences,
            fetch=fetch,
        )
        report = CrosswalkReportModel(name=model.name)
        places = []
        for place, action in enumerate(model.actions or []):
            try:
                checked.actions.add(term=action.model_copy())
                places.append(place)
            except ValueError as e:
                coded = PythonPatterns.MESSAGE.match(str(e))
                if not coded:
                    raise
                code, message = coded.group(2), coded.group(1)
                report.findings.append(FindingModel(code=code, kind=FindingKind.ERROR, message=message, action=place))
                if propose:
                    report.proposals.append(
                        ProposalModel(setting="drop", value=place, evidence=f"`{action.script}`: {message}")
                    )
        report.findings += checked.whole(places=places, data_source=data_source)
        referencing = any(action.correspondence for action in checked.crud.get_all())
        if data_source is not None and (referencing or (warned and checked.crud.categorised())):
            table, coerced = checked.source_tables(data_source=data_source)
            report.findings += checked.crud.unmapped_findings(df=table, places=places)
            report.findings += checked.crud.unlisted_findings(df=coerced)
        findings, proposals = checked.terms_named(places=places, moving_to=moving_to or {})
        report.findings += findings
        if propose:
            report.proposals += proposals
        report.findings.sort(key=lambda finding: (finding.action is None, finding.action or 0))
        return report

    def terms_named(
        self, *, places: list[int], moving_to: dict[str, TermListModel | TermListDefinition]
    ) -> tuple[list[FindingModel], list[ProposalModel]]:
        """Return a finding for each term in use that its term list has removed, relabelled, or retired.

        Parameters:
          places: Each action's position in the crosswalk.
          moving_to: The other version of each term list, by the `source` in the fields' reference to it. Any other term
            list is the version referenced.

        Returns:
          The findings, and a proposal for each that has a correction.

        Raises:
          ValueError: If no field references a term list in `moving_to`, or it is not a version of the one referenced.
        """
        moving = {s: m.get if isinstance(m, TermListDefinition) else m for s, m in moving_to.items()}
        schemas = (self.schema_source, self.schema_destination)
        referenced = {
            f.termList.source for schema in schemas for f in schema.fields.get_all() if f.termList is not None
        }
        for source, model in moving.items():
            if source not in referenced or (model.iri is not None and model.iri != source):
                raise ValueError(
                    (
                        f"`moving_to` specifies `{model.name}` for `{source}`, which no field references, or which is another "
                        "list. Specify it under the `source` that its fields reference. [whyqd:term-list-unmatched]"
                    )
                )
        kinds = {
            TermChange.REMOVED: FindingKind.ERROR,
            TermChange.RELABELLED: FindingKind.ERROR,
            TermChange.DEPRECATED: FindingKind.WARNING,
        }
        findings, proposals = [], []
        for schema, field, category, text, place in self.listed_terms(places=places):
            model = moving.get(field.termList.source, schema.term_lists[field.name])
            where = f"Action {place}" if place is not None else f"The default of field `{field.name}`"
            for change, says, instead in schema.lists.named(category=category, named=text, model=model):
                action = schema.lists.ACTIONS[change]
                message = f"{where} uses `{text}` of field `{field.name}` {says}. {action[0].upper()}{action[1:]}."
                findings.append(
                    FindingModel(code=change.value, kind=kinds[change], message=message, field=field.name, action=place)
                )
                if instead is not None:
                    proposals.append(
                        ProposalModel(setting="term", field=field.name, action=place, value=instead, evidence=message)
                    )
        return findings, proposals

    def listed_terms(self, *, places: list[int]) -> list[tuple]:
        """Return each term in use from a field that references a term list.

        A term is in use in an action's script, as a source or a destination term, or as a field's default.

        Parameters:
          places: Each action's position in the crosswalk.

        Returns:
          For each term, its schema, its field, its category, its text in the script, and the action's position, which
          is `None` for a default.
        """
        found = []
        for index, _, script in self.crud.placed():
            place = places[index]
            parsed = self.crud.parse(script=script)
            if not isinstance(parsed, CategoryScriptModel) or parsed.category is None:
                continue
            written = script.script if isinstance(script, ActionScriptModel) else script
            action = self.crud.get_action(script=written)
            terms = action.parse(script=written)
            if parsed.destination.termList is not None:
                named = self.crud.parser.get_literal(text=terms.category)
                found.append((self.schema_destination, parsed.destination, parsed.category, named, place))
            if parsed.assigned and parsed.source.termList is not None:
                parser = self.crud.get_action_parser(script=written, action=action)
                literals = parser.get_assigned_uniques(text=terms.source_category, action=action.name)
                found += [
                    (self.schema_source, parsed.source, c, n, place)
                    for c, n in zip(parsed.assigned, literals, strict=True)
                ]
        for schema in (self.schema_source, self.schema_destination):
            for field in schema.fields.get_all():
                if field.termList is not None and field.constraints and field.constraints.default:
                    found.append((schema, field, field.constraints.default, field.constraints.default.name, None))
        return found

    def whole(
        self, *, places: list[int], data_source: DataSourceModel | dict | Path | str | None
    ) -> list[FindingModel]:
        """Return the errors of the actions taken together, rather than of any one script.

        Parameters:
          places: Each action's position in the crosswalk.
          data_source: The data source, to validate the rows that the actions specify.
        """
        name, found = self.model.name, []

        def error(code: str, message: str, action: int | None = None) -> FindingModel:
            return FindingModel(code=code, kind=FindingKind.ERROR, message=message, action=action)

        for at, read in self.crud.melted().items():
            names = FindingModel.listed([f"`{field}`" for field in read], limit=None)
            by = FindingModel.listed(sorted({f"`{action}`" for action in read.values()}), limit=None)
            them = "them" if len(read) > 1 else "it"
            found.append(
                error(
                    "field-pivoted",
                    (
                        f"Action {places[at]} of crosswalk `{name}` reads {names} after {by} pivoted {them} into rows. Move "
                        f"action {places[at]} before it."
                    ),
                    places[at],
                )
            )
        for at, read in self.crud.unbuilt().items():
            names = FindingModel.listed([f"`{field}`" for field in read], limit=None)
            them = "them" if len(read) > 1 else "it"
            found.append(
                error(
                    "field-unbuilt",
                    (
                        f"Action {places[at]} of crosswalk `{name}` reads destination {names} before any action produces "
                        f"{them}. Move it after the action that produces {them}, or specify a source field."
                    ),
                    places[at],
                )
            )
        if data_source is not None and (named := self.crud.rows()):
            source = self.source_model(data_source=data_source)
            if source.index is None:
                found.append(
                    error(
                        "rows-uncounted",
                        (
                            f"`{source.name}` has no row count, so the rows the crosswalk specifies cannot be validated. Derive "
                            "it again."
                        ),
                    )
                )
            else:
                for at, rows in named.items():
                    if past := sorted({r for r in rows if not 0 <= r < source.index}):
                        found.append(
                            error(
                                "row-past-end",
                                (
                                    f"Action {places[at]} specifies row indexes {past} of `{source.name}`, whose {source.index} rows are "
                                    "indexed from 0. Correct the rows it specifies."
                                ),
                                places[at],
                            )
                        )
        if required := self.crud.validate(required=True):
            names = "`, `".join(field.name for field in required)
            found.append(
                error(
                    "crosswalk-required",
                    (
                        f"Crosswalk `{name}` has no action for the required destination fields `{names}`. Add an action for "
                        "each."
                    ),
                )
            )
        return found
