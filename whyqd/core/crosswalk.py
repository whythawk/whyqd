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
    """Create and manage a method to perform a schema to schema crosswalk.

    !!! tip "Strategy"
        Guidance on how to use this definition is in the strategies section on
        [Crosswalk Strategies](../strategies/crosswalk.md).

    Parameters:
      crosswalk: A dictionary conforming to the CrosswalkModel, or a path to a saved definition.
      schema_source: Path to a saved schema, or a dictionary conforming to one, or a definition.
      schema_destination: Path to a saved schema, or a dictionary conforming to one, or a definition.

    Examples:
      Create a new `CrosswalkDefinition` as follows:

      ```python
      import whyqd as qd

      crosswalk = qd.CrosswalkDefinition()
      crosswalk.set(schema_source=SCHEMA_SOURCE, schema_destination=SCHEMA_DESTINATION)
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
        """Refreshes the list of terms and connects them to the Form Model"""
        if self.model:
            self.model.actions = self.crud.get_all()

    def _refresh_model_fields(self) -> None:
        """Refreshes the list of terms and connects them to the Field CRUD"""
        self.crud.reset()
        if self.model and self.model.actions:
            self.crud.add_multi(terms=self.model.actions)

    @property
    def get(self) -> CrosswalkModel | None:
        """Get the crosswalk model.

        Returns:
          A Pydantic CrosswalkModel or None
        """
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
        """Update or create the crosswalk.

        Parameters:
          crosswalk: A dictionary conforming to the CrosswalkModel, or a path to a saved definition.
          schema_source: Path to a saved schema, or a dictionary conforming to one, or a definition.
          schema_destination: Path to a saved schema, or a dictionary conforming to one, or a definition.
          drop: The actions of `crosswalk` to leave out, by their place among its actions, from 0, as `diagnose`
            proposes for an invalid action. Save the crosswalk to keep it without them.
          term_lists: Term lists either schema's fields may reference, looked among before the stored copies.
          correspondences: Correspondences its `CATEGORISE` actions may reference, looked among before the stored
            copies.
          fetch: Fetch a referenced list or correspondence neither given nor stored, from where the reference says it
            is.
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
        """Each source term an action referencing a correspondence reads from its source column, in `data_source`, that
        the correspondence does not map, with the cells holding it, by the action's place among the actions, from 0:
        what a run fails on, as data, nothing cut short. Map each in the correspondence, to a term or to
        `sssom:NoTermFound` where it has none, give the correspondence a new release, and reference that release on the
        action, whose checksum has changed with its mappings.

        Mapping a source term is stating what it is, not finding it a term: a source term that is meaningless for the
        list, or has no term in it, is covered by `sssom:NoTermFound` with its reason, and its rows take the
        destination's default, or nothing; a lossy match maps to the nearer term with a broader predicate, such as
        `skos:broadMatch`.

        Parameters:
          data_source: The data source the crosswalk runs on.

        Returns:
          The unmapped source terms with their cells, by action; empty where every referenced correspondence maps its
          column.

        Examples:
          ```python
          crosswalk.unmapped(data_source=DATASOURCE)  # {3: {"operon": 4, " ": 2}}
          ```
        """
        return self.crud.unmapped(df=self.source_table(data_source=data_source))

    def source_table(self, *, data_source: DataSourceModel | dict | Path | str):
        """The data source's table, as whyqd reads it for a source schema."""
        from whyqd.sources.datasource import DataSourceParser

        source = (
            data_source
            if isinstance(data_source, DataSourceModel)
            else self.definitions.build(kind=DataSourceModel, source=data_source)
        )
        return DataSourceParser().get(source=source)

    @property
    def actions(self) -> CRUDAction:
        """Returns the active crud model for all Action operations. See [Action CRUD](action.md) for API.

        Returns:
          For all Action CRUD behaviours.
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
        """Every action a crosswalk's script can name: its grammar as templates, what it works on and reads, and
        scripts it parses. Built from the actions themselves, so it is always the code's own account.

        Parameters:
          extensions: A crosswalk's declared extensions, whose actions join whyqd's own; without them, whyqd's alone.

        Returns:
          The catalogue, an entry for each action by name.

        Examples:
          ```python
          import whyqd as qd

          entry = qd.CrosswalkDefinition.catalogue().get("SEPARATE")
          entry.templates  # ["SEPARATE > ['destination_field_1', 'destination_field_2', etc.] < 'by'::['source_field']"]
          entry.examples   # ["SEPARATE > ['new_1', 'new_2', 'new_3', 'new_4'] < ';;'::['separate_column']"]
          ```
        """
        from whyqd.parsers.catalogue import CatalogueParser

        actions = CRUDAction()
        actions.extend(extensions=extensions or [])
        return CatalogueParser().build(actions=actions.parser.known)

    def validate(self, *, data_source: DataSourceModel | dict | Path | str | None = None) -> bool:
        """Raise an error unless the crosswalk is valid: every action parses, every required destination field is built,
        no action reads a field an earlier action melted into rows, and, given a data source, every row an action names
        is in its file. The error raised is `diagnose`'s first, saying how many it found; a warning, such as an action
        assigning a retired term, never raises one.

        Parameters:
          data_source: The data source the crosswalk will run on, so the rows its actions name are checked.

        Raises:
          ValueError: If `diagnose` finds any error.

        Returns:
          A boolean `True` if the crosswalk is valid.
        """
        report = self.diagnose(data_source=data_source)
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
        """Every error of a crosswalk, found without raising one and without running it: each action that does not
        parse, each action reading a field an earlier action melted into rows, each required destination field no action
        builds, and, given a data source, each action naming a row past the end of its file. Each finding names its
        action, but for an unbuilt field, which has none. Nothing is applied, and this definition does not change:
        correct the actions, or load a saved crosswalk with `set`'s `drop`, naming the actions to leave out.

        An action naming a term its field's list retires is warned of, as a run warns. Given `moving_to`, another
        version of a list its fields reference, each action and default naming a term is read in that version: a term it
        removes, or a label it changes where an action names the term by its label, is an error; a term it retires, a
        warning. Nothing is moved: the wrangler references the version and changes the actions.

        Parameters:
          crosswalk: A saved crosswalk, by path, dictionary, or model; without one, this crosswalk.
          schema_source: The source schema, where the crosswalk does not hold it.
          schema_destination: The destination schema, where the crosswalk does not hold it.
          data_source: The data source the crosswalk will run on, so the rows its actions name are checked.
          propose: Also propose, for each action that does not parse, leaving it out; for each action naming a retired
            term with one replacement, that replacement; and for each action naming a term by a label that changes, its
            IRI.
          term_lists: Term lists a saved crosswalk's schemas may reference; this crosswalk's own are already read.
          correspondences: Correspondences a saved crosswalk's actions may reference; this crosswalk's own are already
            found.
          fetch: Fetch a list or correspondence a saved crosswalk references, neither given nor stored.
          moving_to: Another version of a list the schemas' fields reference, by the `source` of their reference.

        Returns:
          The report, its findings in the order of the actions, an unbuilt field's last.

        Raises:
          ValueError: Where an action's error carries no code, which is a bug in whyqd, not in the crosswalk; or a
            list in `moving_to` is not another version of the one its `source` names.

        Examples:
          ```python
          import whyqd as qd

          report = qd.CrosswalkDefinition().diagnose(crosswalk=CROSSWALK_PATH, data_source=DATASOURCE, propose=True)
          crosswalk = qd.CrosswalkDefinition()
          crosswalk.set(crosswalk=CROSSWALK_PATH, drop=[proposal.value for proposal in report.proposals])
          ```

          Before referencing a list's next version:

          ```python
          edam = qd.TermListDefinition(source="edam-1.26.termlist")
          report = crosswalk.diagnose(moving_to={edam.get.iri: edam}, propose=True)
          ```
        """
        model = self.get if crosswalk is None else self.definitions.build(kind=CrosswalkModel, source=crosswalk)
        if crosswalk is None:
            # Its schemas have read the term lists they reference, so they are checked against as they stand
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
        if data_source is not None and any(action.correspondence for action in checked.crud.get_all()):
            table = checked.source_table(data_source=data_source)
            report.findings += checked.crud.unmapped_findings(df=table, places=places)
        findings, proposals = checked.terms_named(places=places, moving_to=moving_to or {})
        report.findings += findings
        if propose:
            report.proposals += proposals
        report.findings.sort(key=lambda finding: (finding.action is None, finding.action or 0))
        return report

    def terms_named(
        self, *, places: list[int], moving_to: dict[str, TermListModel | TermListDefinition]
    ) -> tuple[list[FindingModel], list[ProposalModel]]:
        """Each term a category action or a field's default names, from a field referencing a list, read in that list,
        or in the version `moving_to` gives for its `source`: removed, named by a label that changes, or retired. Each
        action by the place `places` gives it.

        Raises:
          ValueError: If a list in `moving_to` is referenced by no field, or is not another version of the one
            referenced.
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
        """Each term named from a field referencing a list, as `(schema, field, category, as named, action)`: a category
        action's destination term, its source terms where its source references a list, and each such field's default,
        whose action is `None`. Each action by the place `places` gives it."""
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
        """The errors of this crosswalk's actions taken together, each by the place `places` gives its action: a field
        read after it was melted into rows, or before any action built it, a row past the end of the data source's file,
        and a required destination field no action builds."""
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
            source = (
                data_source
                if isinstance(data_source, DataSourceModel)
                else self.definitions.build(kind=DataSourceModel, source=data_source)
            )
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
