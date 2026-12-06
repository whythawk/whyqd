# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Iterable
from pathlib import Path

from whyqd.config.patterns import PythonPatterns
from whyqd.dtypes import FindingKind
from whyqd.models import (
    CatalogueModel,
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
            fetch=fetch,
        )

    def _refresh_model_terms(self) -> None:
        """Refreshes the list of terms and connects them to the Form Model"""
        if self.model:
            self.model.actions = self.crud.get_all()

    def _refresh_model_fields(self) -> None:
        """Refreshes the list of terms and connects them to the Field CRUD"""
        if self.model and self.model.actions:
            self.crud.add_multi(terms=self.model.actions)
        if self.model and not self.model.actions:
            self.crud.reset()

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
        fetch: bool = False,
    ) -> None:
        """Update or create the crosswalk.

        Parameters:
          crosswalk: A dictionary conforming to the CrosswalkModel, or a path to a saved definition.
          schema_source: Path to a saved schema, or a dictionary conforming to one, or a definition.
          schema_destination: Path to a saved schema, or a dictionary conforming to one, or a definition.
          drop: The steps of `crosswalk` to leave out, by their place among its steps, from 0, as `diagnose`
            proposes for a step that would be refused. Save the crosswalk to keep it without them.
          term_lists: Term lists either schema's fields may cite, looked among before the held copies.
          fetch: Fetch a cited list neither given nor held, from where the citation says it is.
        """
        self.model = self.definitions.build(kind=CrosswalkModel, source=crosswalk, model=self.model)
        self.crud.extend(extensions=self.model.extensions)
        if drop:
            self.model.actions = [step for place, step in enumerate(self.model.actions or []) if place not in drop]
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

    @property
    def actions(self) -> CRUDAction:
        """Returns the active crud model for all Action operations. See [Action CRUD](action.md) for API.

        Returns:
          For all Action CRUD behaviours.
        """
        if not self.model.schemaSource or not self.model.schemaDestination:
            raise ValueError(
                f"Crosswalk `{self.model.name}` has no source and destination schemas yet. Set both before its steps. "
                "[whyqd:crosswalk-schemas]"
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
        """Refuse the crosswalk unless it is sound: every step parses, every required destination field is built, no
        step reads a field an earlier step melted into rows, and, given a data source, every row a step names is in
        its file. The refusal is `diagnose`'s first finding, saying how many it found.

        Parameters:
          data_source: The data source the crosswalk will run on, so the rows its steps name are checked.

        Raises:
          ValueError: If `diagnose` finds any fault.

        Returns:
          A boolean `True` if the crosswalk is sound.
        """
        report = self.diagnose(data_source=data_source)
        if not report.findings:
            return True
        first, count = report.findings[0], len(report.findings)
        if count == 1:
            raise ValueError(str(first))
        where = "" if first.step is None else f", at step {first.step}"
        raise ValueError(
            f"Crosswalk `{report.name}` has {count} faults. The first{where}: {first.message} Run `diagnose` to see "
            f"each. [whyqd:{first.code}]"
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
        fetch: bool = False,
    ) -> CrosswalkReportModel:
        """Every fault of a crosswalk, found without refusing and without running it: each step that does not parse,
        each step reading a field an earlier step melted into rows, each required destination field no step builds,
        and, given a data source, each step naming a row past the end of its file. Each finding names its step, but for
        an unbuilt field, which has none. Nothing is applied, and this definition does not change: correct the steps,
        or load a saved crosswalk with `set`'s `drop`, naming the steps to leave out.

        Parameters:
          crosswalk: A saved crosswalk, by path, dictionary, or model; without one, this crosswalk.
          schema_source: The source schema, where the crosswalk does not hold it.
          schema_destination: The destination schema, where the crosswalk does not hold it.
          data_source: The data source the crosswalk will run on, so the rows its steps name are checked.
          propose: Also propose, for each step that does not parse, leaving it out.
          term_lists: Term lists a saved crosswalk's schemas may cite; this crosswalk's own are already read.
          fetch: Fetch a list a saved crosswalk's schemas cite, neither given nor held.

        Returns:
          The report, its findings in the order of the steps, an unbuilt field's last.

        Raises:
          ValueError: Where a step's refusal carries no code, which is a fault in whyqd, not in the crosswalk.

        Examples:
          ```python
          import whyqd as qd

          report = qd.CrosswalkDefinition().diagnose(crosswalk=CROSSWALK_PATH, data_source=DATASOURCE, propose=True)
          crosswalk = qd.CrosswalkDefinition()
          crosswalk.set(crosswalk=CROSSWALK_PATH, drop=[proposal.value for proposal in report.proposals])
          ```
        """
        model = self.get if crosswalk is None else self.definitions.build(kind=CrosswalkModel, source=crosswalk)
        if crosswalk is None:
            # Its schemas have read the term lists they cite, so they are checked against as they stand
            schema_source = schema_source or self.schema_source
            schema_destination = schema_destination or self.schema_destination
        checked = CrosswalkDefinition()
        checked.set(
            crosswalk=model.model_copy(update={"actions": []}),
            schema_source=schema_source,
            schema_destination=schema_destination,
            term_lists=term_lists,
            fetch=fetch,
        )
        report = CrosswalkReportModel(name=model.name)
        places = []
        for place, step in enumerate(model.actions or []):
            try:
                checked.actions.add(term=step.model_copy())
                places.append(place)
            except ValueError as e:
                coded = PythonPatterns.MESSAGE.match(str(e))
                if not coded:
                    raise
                code, message = coded.group(2), coded.group(1)
                report.findings.append(FindingModel(code=code, kind=FindingKind.FAULT, message=message, step=place))
                if propose:
                    report.proposals.append(
                        ProposalModel(setting="drop", value=place, evidence=f"`{step.script}`: {message}")
                    )
        report.findings += checked.whole(places=places, data_source=data_source)
        report.findings.sort(key=lambda finding: (finding.step is None, finding.step or 0))
        return report

    def whole(
        self, *, places: list[int], data_source: DataSourceModel | dict | Path | str | None
    ) -> list[FindingModel]:
        """The faults of this crosswalk's steps taken together, each by the place `places` gives its step: a field read
        after it was melted into rows, a row past the end of the data source's file, and a required destination field
        no step builds."""
        name, found = self.model.name, []

        def fault(code: str, message: str, step: int | None = None) -> FindingModel:
            return FindingModel(code=code, kind=FindingKind.FAULT, message=message, step=step)

        for at, read in self.crud.melted().items():
            names = FindingModel.listed([f"`{field}`" for field in read], limit=None)
            by = FindingModel.listed(sorted({f"`{action}`" for action in read.values()}), limit=None)
            them = "them" if len(read) > 1 else "it"
            found.append(
                fault(
                    "field-pivoted",
                    f"Step {places[at]} of crosswalk `{name}` reads {names} after {by} turned {them} into rows. Move "
                    "it before that step.",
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
                    fault(
                        "rows-uncounted",
                        f"`{source.name}` has no row count, so the rows the crosswalk names cannot be checked. Derive "
                        "it again.",
                    )
                )
            else:
                for at, rows in named.items():
                    if past := sorted({r for r in rows if not 0 <= r < source.index}):
                        found.append(
                            fault(
                                "row-past-end",
                                f"Step {places[at]} names rows {past} of `{source.name}`, which has {source.index}, "
                                "numbered from 0. Check the rows it names.",
                                places[at],
                            )
                        )
        if required := self.crud.validate(required=True):
            names = "`, `".join(field.name for field in required)
            found.append(
                fault(
                    "crosswalk-required",
                    f"Crosswalk `{name}` has no step building required destination fields `{names}`. Add a step for "
                    "each.",
                )
            )
        return found
