# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Iterable
from pathlib import Path

from whyqd.config.patterns import PythonPatterns
from whyqd.config.settings import settings
from whyqd.dtypes import FieldType, FindingKind, TermChange
from whyqd.models import (
    ActionScriptModel,
    CatalogueModel,
    CategoryScriptModel,
    CorrespondenceModel,
    CrosswalkModel,
    CrosswalkReportModel,
    DataSourceModel,
    ExtensionModel,
    FieldModel,
    FindingModel,
    MappingModel,
    ProposalModel,
    SchemaModel,
    SchemaScriptModel,
    TermListModel,
)
from whyqd.core import SchemaDefinition
from whyqd.core.termlist import TermListDefinition
from whyqd.core.correspondence import CorrespondenceDefinition
from whyqd.crud import CRUDAction
from whyqd.crosswalk.actions.collate import Action as Collate
from whyqd.crosswalk.base import BaseCategoryAction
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

        Raises:
          ValueError: If an action reads a column that the data source does not have.
        """
        self.confirm_columns(data_source=data_source)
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

        Raises:
          ValueError: If an action reads a column that the data source does not have.
        """
        self.confirm_columns(data_source=data_source)
        _, coerced = self.source_tables(data_source=data_source)
        return self.crud.unlisted(df=coerced)

    def confirm_columns(self, *, data_source: DataSourceModel | dict | Path | str) -> None:
        """Raise an error for the first action that reads a column the data source does not have."""
        places = list(range(len(self.crud.get_all())))
        if missing := self.missing_columns(places=places, data_source=data_source):
            raise ValueError(str(missing[0]))

    def missing_columns(
        self, *, places: list[int], data_source: DataSourceModel | dict | Path | str
    ) -> list[FindingModel]:
        """Return an error for each action that reads a column the data source does not have.

        Parameters:
          places: Each action's position in the crosswalk.
          data_source: The data source you will transform, as a saved definition's path, a dictionary, or the model.
        """
        source = self.source_model(data_source=data_source)
        found = []
        for at, read in self.crud.missing(columns=[column.name for column in source.columns]).items():
            names = FindingModel.listed([f"`{name}`" for name in read], limit=None)
            several = len(read) > 1
            found.append(
                FindingModel(
                    code="column-missing",
                    kind=FindingKind.ERROR,
                    message=(
                        f"Action {places[at]} of crosswalk `{self.model.name}` reads {names}, but `{source.name}` has no such "
                        f"column{'s' if several else ''}. If {'their names have' if several else 'its name has'} changed, "
                        "remove the action, update the source schema, and add the action again."
                    ),
                    field=None if several else read[0],
                    action=places[at],
                )
            )
        return found

    def derive_actions(
        self,
        *,
        correspondence: CorrespondenceDefinition | CorrespondenceModel | dict | Path | str,
        source: str | None = None,
    ) -> list[FindingModel]:
        """Derive a `RENAME` for each column that a column correspondence maps to a destination field.

        This is the reverse of `CorrespondenceDefinition.derive_model`: use it for a new source whose column names you
        have proposed from a correspondence, and reviewed. The actions are added last, in the order of the source
        schema's columns. Each has the reason of its mapping, which references the correspondence.

        A mapping from a column this source does not have, or to `sssom:NoTermFound`, derives nothing. Neither does one
        that you have not reviewed, one of several for a column or a field, one to a field with categories, which needs
        `CATEGORISE`, or one whose column or field an action already uses. Each of those is reported.

        Parameters:
          correspondence: The column correspondence, for this crosswalk's destination schema.
          source: Where the correspondence is saved, if it is private, for each action's reference to it.

        Returns:
          A finding for each kind of mapping that no action is derived from. The list is empty if every mapping derives
          one.

        Raises:
          ValueError: If the correspondence is not for this crosswalk's destination schema, or maps to a field it does
            not have, or has no IRI and you do not specify `source`.

        Examples:
          Derive the column correspondence of the crosswalk at the top of this page, then the actions it maps, for
          another crosswalk with the same schemas:

          ```python
          columns = qd.CorrespondenceDefinition()
          columns.derive_model(crosswalk=crosswalk, release="2026-04")
          another = qd.CrosswalkDefinition(
              schema_source=crosswalk.schema_source.get, schema_destination=crosswalk.schema_destination.get
          )
          findings = another.derive_actions(correspondence=columns, source="world_bank.correspondence")
          print([action.script for action in another.get.actions], findings)
          ```

          ```text
          ["RENAME > 'country_code' < ['Country Code']"] []
          ```
        """
        model = (
            correspondence.get
            if isinstance(correspondence, CorrespondenceDefinition)
            else CorrespondenceDefinition(source=correspondence).get
        )
        parser = self.crud.correspondence_parser
        reference = parser.reference(model=model, source=source)
        actions, findings = parser.actions(crosswalk=self, model=model, reference=reference)
        for action in actions:
            self.actions.add(term=action)
        return findings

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
            validate the columns, rows, and source terms in the actions too.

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
        - With a data source, an action that specifies a column or a row that is not in the data, or whose correspondence
          does not map one of the source terms, or may map one that the source schema does not list as a category.

        An action that assigns a retired term is a warning. With a data source, so is a source term that the source
        schema does not list, if the terms are written in the scripts.

        Specify `moving_to` before you reference another version of a term list, to find which actions, and which
        fields' defaults, it affects. A term that it removes, or whose term label it changes, is an error. A term that
        it retires is a warning.

        Specify a term correspondence in `correspondences` to find the source fields whose names are its terms, such
        as a column `SSB` for the term `SBR`. Each that no action reads is a fact, which names the destination fields
        that can have the term. You choose the field; with only one, `propose` proposes the `CATEGORISE`.

        Parameters:
          crosswalk: A saved crosswalk's path, a dictionary, or the model. By default, this crosswalk.
          schema_source: The source schema, if the saved crosswalk does not contain it.
          schema_destination: The destination schema, if the saved crosswalk does not contain it.
          data_source: The data source you will transform, as a saved definition's path, a dictionary, or the model.
          propose: Also propose a correction, where there is one: to leave out an invalid action, to assign the term that
            replaces a retired one, to use a term's IRI instead of its term label, or to assign the term a source field is
            named for.
          term_lists: Term lists that a saved crosswalk's schemas reference.
          correspondences: Correspondences that the actions reference, and term correspondences whose terms may name
            source fields.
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
          warned: Report warnings and facts as well as errors, opening the data source's file for them where needed. A
            run validates the crosswalk before it opens the file itself, so `validate`, which reports errors alone,
            neither opens it twice nor checks what cannot be one.
        """
        model = self.get if crosswalk is None else self.definitions.build(kind=CrosswalkModel, source=crosswalk)
        if crosswalk is None:
            # Its own schemas, as they have already found the term lists they reference
            schema_source = schema_source or self.schema_source
            schema_destination = schema_destination or self.schema_destination
            correspondences = [*correspondences, *self.crud.given, *self.crud.correspondences.values()]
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
        if warned:
            # Each returns warnings and facts alone, which `validate` never reports, and each parses every action again
            report.findings += checked.assigned_terms(places=places, data_source=data_source)
            report.findings += checked.list_items(places=places)
            findings, proposals = checked.term_columns()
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

    def term_columns(self) -> tuple[list[FindingModel], list[ProposalModel]]:
        """Return a fact for each source field that no action reads whose name a term correspondence maps to a term.

        A term correspondence counts if it is among those specified for the crosswalk, and its term list is one that
        a destination field references. Each such field is a candidate. With exactly one, the proposal is the
        `CATEGORISE` that assigns the term to every row where the source field has a value.

        Returns:
          The findings, and a proposal for each source field with one candidate.
        """
        given = [*self.crud.given, *self.crud.correspondences.values()]
        schema = self.crud.correspondence_parser.schema(crosswalk=self)
        named = {}
        for model in given:
            if model.object.checksum == schema.checksum:
                for mapping in model.mappings:
                    if mapping.target != MappingModel.NO_TERM:
                        named.setdefault(mapping.subjectLabel, (model, mapping.target))
        read = self.crud.reads()
        destination = self.schema_destination.fields.get_all()
        q, parser = self.crud.parser.QUOTE, self.crud.parser
        findings, proposals = [], []
        for field in self.schema_source.fields.get_all():
            if field.name in read:
                continue
            for model in given:
                candidates = [
                    f.name for f in destination if f.termList and f.termList.checksum == model.object.checksum
                ]
                mapping = next(
                    (m for m in model.mappings if m.subjectLabel == field.name and m.target != MappingModel.NO_TERM),
                    None,
                )
                if not candidates or mapping is None:
                    continue
                listed = FindingModel.listed([f"`{name}`" for name in candidates], limit=None)
                which = f"destination field {listed}" if len(candidates) == 1 else f"destination fields {listed}"
                message = (
                    f"Source field `{field.name}` is named for `{mapping.target}`, a term of {which}, in correspondence "
                    f"`{model.name}` ({model.release}). No action reads it."
                )
                if len(candidates) > 1:
                    message += " Choose one."
                if field.name in named:
                    columns, target = named[field.name]
                    message += f" Correspondence `{columns.name}` also maps it to field `{target}`."
                if not BaseCategoryAction().typed(field):
                    message += " Its type is text; specify a number, a date, or a boolean first."
                terms = field.constraints.category if field.constraints else None
                if not terms or not all(isinstance(term.name, bool) for term in terms):
                    message += " Set its categories to `True` and `False` before you assign it."
                findings.append(
                    FindingModel(code="column-term", kind=FindingKind.FACT, message=message, field=field.name)
                )
                if len(candidates) == 1:
                    script = (
                        f"CATEGORISE {parser.DESTINATION} {q}{candidates[0]}{q}{parser.PARAMETER}{q}{mapping.target}{q} "
                        f"{parser.SOURCE} {q}{field.name}{q}{parser.PARAMETER}{parser.OPEN}True{parser.CLOSE}"
                    )
                    proposals.append(
                        ProposalModel(setting="action", field=candidates[0], value=script, evidence=message)
                    )
        return findings, proposals

    def assigned_terms(
        self, *, places: list[int], data_source: DataSourceModel | dict | Path | str | None = None
    ) -> list[FindingModel]:
        """Return a finding for each way the `CATEGORISE` actions together may assign other than intended.

        - A warning for a text field that an action reads by whether it has a value, as `0`, `N`, and `-` each count as
          one. With a data source, it shows the field's most frequent values.
        - A fact for a source term, or a field read by whether it has a value, assigned several terms in a list field,
          so that each such row has them all.
        - A warning for several terms assigned to a field of one value, from several source fields or from one source
          term, so that the last replaces the others. With a data source, it counts the rows, and is left out if there are
          none.

        Parameters:
          places: Each action's position in the crosswalk.
          data_source: The data source you will transform, as a saved definition's path, a dictionary, or the model.
        """
        assigned = [
            (places[place], parsed)
            for place, _, script in self.crud.placed()
            if isinstance(parsed := self.crud.parse(script=script), CategoryScriptModel) and parsed.category is not None
        ]
        if data_source is not None:
            # An action whose column is missing is an error, which `whole` reports
            columns = {column.name for column in self.source_model(data_source=data_source).columns}
            assigned = [(place, parsed) for place, parsed in assigned if parsed.source.name in columns]
        if not assigned:
            return []
        import polars as pl

        category = BaseCategoryAction()
        opened = []
        findings = []

        def table(coerced: bool) -> pl.DataFrame:
            if not opened:
                opened.extend(self.source_tables(data_source=data_source))
            return opened[coerced]

        def actions(at: list[int]) -> str:
            at = list(dict.fromkeys(at))
            return f"Action{'s' if len(at) > 1 else ''} {FindingModel.listed([str(p) for p in at], limit=None)}"

        def matched(parsed: CategoryScriptModel) -> pl.Series:
            values = table(coerced=True)[parsed.source.name]
            if parsed.presence is None:
                return category.text(values, parsed.source).is_in([str(term.name) for term in parsed.assigned or []])
            present = category.present(values, parsed.source)
            return present if parsed.presence else ~present

        by_text = {}
        for place, parsed in assigned:
            if parsed.presence is not None and not category.typed(parsed.source):
                by_text.setdefault(parsed.source.name, []).append((place, parsed))
        for name, read in by_text.items():
            terms = FindingModel.listed(list(dict.fromkeys(f"`{p.category.name}`" for _, p in read)), limit=None)
            fields = FindingModel.listed(list(dict.fromkeys(f"`{p.destination.name}`" for _, p in read)), limit=None)
            message = (
                f"{actions([place for place, _ in read])} assign{'' if len(read) > 1 else 's'} {terms} to {fields} by "
                f"whether `{name}` has a value, but the field is text, so `0`, `N`, and `-` each count as one. Specify "
                "its type as a number, a date, or a boolean."
            )
            if data_source is not None:
                values = table(coerced=False)[name].cast(pl.String)
                held = values.filter(category.present(values, read[0][1].source))
                counts = held.value_counts(sort=True)
                shown = [f"`{value}` ({n})" for value, n in counts.iter_rows()]
                listed = FindingModel.listed(shown, limit=settings.REPORT_EXAMPLES)
                numbered = held.str.strip_chars().cast(pl.Float64, strict=False)
                zero = int((numbered.is_null() | (numbered == 0)).sum())
                message += (
                    f" {len(held)} cells have a value, most often {listed}; as a number, {zero} would be zero or empty."
                )
            findings.append(FindingModel(code="presence-text", kind=FindingKind.WARNING, message=message, field=name))
        by_field = {}
        for place, parsed in assigned:
            by_field.setdefault(parsed.destination.name, []).append((place, parsed))
        for name, writing in by_field.items():
            by_term = {}
            for place, parsed in writing:
                keys = (
                    [parsed.presence] if parsed.presence is not None else [str(t.name) for t in parsed.assigned or []]
                )
                for key in keys:
                    by_term.setdefault((parsed.source.name, key), []).append((place, parsed))
            repeated = {key: at for key, at in by_term.items() if len({str(p.category.name) for _, p in at}) > 1}
            if writing[0][1].destination.dtype == FieldType.LIST.value:
                grouped = {}
                for (source, key), at in repeated.items():
                    grouped.setdefault((source, tuple(place for place, _ in at)), []).append((key, at))
                for (source, at), keyed in grouped.items():
                    terms = list(dict.fromkeys(f"`{p.category.name}`" for _, p in keyed[0][1]))
                    key = keyed[0][0]
                    if isinstance(key, bool):
                        whence = f"wherever `{source}` has {'a' if key else 'no'} value"
                    else:
                        whence = f"from {FindingModel.listed([f'`{k}`' for k, _ in keyed])} in `{source}`"
                    every = "both" if len(terms) == 2 else "them all"
                    message = (
                        f"{actions(list(at))} assign {FindingModel.listed(terms, limit=None)} to `{name}` {whence}, so "
                        f"every such row has {every}."
                    )
                    findings.append(
                        FindingModel(code="terms-together", kind=FindingKind.FACT, message=message, field=name)
                    )
                continue
            sources = {parsed.source.name for _, parsed in writing}
            if len(sources) < 2 and not repeated:
                continue
            at = [place for place, _ in writing] if len(sources) > 1 else [p for a in repeated.values() for p, _ in a]
            at = list(dict.fromkeys(at))
            if len(at) == 2:
                each, where, others = "both", "both apply", "other"
            else:
                each, where, others = "each", "several apply", "others"
            message = (
                f"{actions(at)} {each} assign a term to `{name}`, which contains one value, so where {where}, action "
                f"{max(at)}'s replaces the {others}. Specify the field as a list, or pivot the columns into rows."
            )
            if data_source is not None:
                applying = [matched(parsed).cast(pl.Int32) for place, parsed in writing if place in at]
                rows = int((sum(applying) > 1).sum())
                if not rows:
                    continue
                message += f" It applies in {rows} row{'s' if rows != 1 else ''}."
            findings.append(
                FindingModel(code="category-overwritten", kind=FindingKind.WARNING, message=message, field=name)
            )
        return findings

    def list_items(self, *, places: list[int]) -> list[FindingModel]:
        """Return a fact for each list field, describing what fills each of its items.

        Lists filled item by item, such as terms and their amounts, can then be read side by side. Each `CATEGORISE` adds one item, a `CATEGORISE` with a correspondence one for each term it maps, and a
        `COLLATE` one for each source term. A field that another action writes, or that a `COLLATE` fills from a list,
        has items the schemas cannot count, so it is left out.

        Parameters:
          places: Each action's position in the crosswalk.
        """
        listed = {f.name for f in self.schema_destination.fields.get_all() if f.dtype == FieldType.LIST.value}
        items, uncounted = {}, set()
        for index, written, script in self.crud.placed():
            parsed, place = self.crud.parse(script=script), places[index]
            names = [f.name for f in self.crud.flatten(parsed.destination) if isinstance(f, FieldModel)]
            for name in listed.intersection(names):
                # Each item: what fills it, its action, the term a correspondence assigns, and whether a field fills it
                if isinstance(parsed, CategoryScriptModel) and parsed.category is not None:
                    if written.correspondence is not None:
                        cited = self.crud.correspondence(reference=written.correspondence)
                        label = f"from correspondence `{cited.name}` ({cited.release}) at action {place}"
                        items.setdefault(name, []).append((label, place, f"`{parsed.category.name}`", False))
                    else:
                        items.setdefault(name, []).append((f"from `{parsed.source.name}`", place, None, True))
                elif parsed.action.name == Collate().name:
                    for term in parsed.source:
                        if isinstance(term, FieldModel) and term.dtype == FieldType.LIST.value:
                            uncounted.add(name)
                        label = f"`{term.name}`" if isinstance(term, FieldModel) else "empty"
                        label = f"a nested `{term.action.name}`" if isinstance(term, SchemaScriptModel) else label
                        items.setdefault(name, []).append((label, place, None, False))
                else:
                    uncounted.add(name)

        def span(numbers: list[int]) -> str:
            first, last = numbers[0], numbers[-1]
            if first == last:
                return str(first)
            return f"{first} and {last}" if last == first + 1 else f"{first} to {last}"

        findings = []
        for name, filled in items.items():
            if name in uncounted:
                continue
            groups = []
            for number, (label, place, term, by_field) in enumerate(filled, start=1):
                if groups and groups[-1][0] == label:
                    _, numbers, at, terms, _ = groups[-1]
                    numbers.append(number)
                    at.append(place)
                    terms.append(term)
                else:
                    groups.append((label, [number], [place], [term], by_field))
            one = len({place for _, place, _, _ in filled}) == 1
            collated = all(term is None and not by_field for _, _, term, by_field in filled)
            parts = []
            for label, numbers, at, terms, by_field in groups:
                at = list(dict.fromkeys(at))
                actions = span(at) if parts else f"action{'s' if len(at) > 1 else ''} {span(at)}"
                if terms[0] is not None:
                    parts.append(f"{span(numbers)} {label}: {FindingModel.listed(terms, limit=None)}")
                else:
                    parts.append(f"{span(numbers)} {label}" + ("" if one and not by_field else f" ({actions})"))
            whence = f", from action {filled[0][1]}" if one and collated else ""
            message = f"Field `{name}` has {len(filled)} items{whence}: {FindingModel.listed(parts, limit=None)}."
            findings.append(FindingModel(code="list-items", kind=FindingKind.FACT, message=message, field=name))
        return findings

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
            if script is parsed:
                # Expanded from a correspondence, which names its term by IRI or code, and its source terms by name
                named = parsed.category.iri or parsed.category.code
                literals = [c.name for c in parsed.assigned or []]
            else:
                written = script.script if isinstance(script, ActionScriptModel) else script
                action = self.crud.get_action(script=written)
                terms = action.parse(script=written)
                named = self.crud.parser.get_literal(text=terms.category)
                if parsed.assigned and parsed.source.termList is not None:
                    parser = self.crud.get_action_parser(script=written, action=action)
                    literals = parser.get_assigned_uniques(text=terms.source_category, action=action.name)
            if parsed.destination.termList is not None:
                found.append((self.schema_destination, parsed.destination, parsed.category, named, place))
            if parsed.assigned and parsed.source.termList is not None:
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
          data_source: The data source, to validate the columns and rows that the actions specify.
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
        if data_source is not None:
            found += self.missing_columns(places=places, data_source=data_source)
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
