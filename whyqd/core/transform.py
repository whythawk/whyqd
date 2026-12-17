# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import json
import tempfile
import warnings
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import ClassVar, TYPE_CHECKING

from whyqd.dtypes import (
    ChecksumContent,
    ConformanceFinding,
    ExtensionKind,
    FieldType,
    FindingKind,
    MimeType,
)
from whyqd.models import (
    ActionScriptModel,
    CategoryScriptModel,
    CorrespondenceModel,
    CrosswalkModel,
    DataSourceModel,
    FieldModel,
    FindingModel,
    PreviewModel,
    PreviewActionModel,
    ReferenceModel,
    ReportModel,
    TermListModel,
    TransformModel,
    UsedExtensionModel,
)
from whyqd.models.utc import UtcParser
from whyqd.core import CrosswalkDefinition
from whyqd.core.termlist import TermListDefinition
from whyqd.core.correspondence import CorrespondenceDefinition
from whyqd.core.base import BaseDefinition
from whyqd.config.settings import settings
from whyqd.parsers.provenance import ProvenanceParser

if TYPE_CHECKING:
    import polars as pl

    from whyqd.reading.extension import BaseExtensionType


class ConformanceError(ValueError):
    """A transform that cannot conform to its destination schema, and so is not built. `report` says why: every invalid
    cell and failed constraint the run found. A `ValueError`, so code catching that still catches it."""

    def __init__(self, message: str, *, report: ReportModel) -> None:
        super().__init__(message)
        self.report = report


class TransformDefinition(BaseDefinition):
    """Create and manage a transform to perform a schema to schema crosswalk on a tabular data source.

    Parameters:
      transform: Path to a transform definition, or a dictionary conforming to a transform model.
      crosswalk: A definition, or a dictionary conforming to the CrosswalkModel, or a path to a saved definition.
      data_source: Path to a tabular data source, or a dictionary conforming to a data source model.

    Examples:
      Create a new `TransformDefinition`, and perform a crosswalk, then save the definition and transformed data
      as follows:

      ```python
      import whyqd as qd

      transform = qd.TransformDefinition(crosswalk=CROSSWALK, data_source=DATASOURCE)
      transform.process()
      transform.save(directory=DIRECTORY)
      ```
    """

    # What a run needs, as a message names it, and the model's slot holding it
    PARTS: ClassVar[dict[str, str]] = {"data source": "dataSource", "crosswalk": "crosswalk"}

    def __init__(
        self,
        *,
        transform: TransformModel | dict | Path | str | None = None,
        crosswalk: CrosswalkDefinition | CrosswalkModel | dict | Path | str | None = None,
        data_source: DataSourceModel | dict | Path | str | None = None,
        term_lists: Iterable[TermListModel | TermListDefinition] = (),
        correspondences: Iterable[CorrespondenceModel | CorrespondenceDefinition] = (),
        fetch: bool = False,
    ) -> None:
        super().__init__(model_name="transform")
        self.data_source = None
        self.data = None
        self.report = None
        self.crosswalk = CrosswalkDefinition()
        self.utc = UtcParser()
        self.prov = ProvenanceParser()
        self.set(
            transform=transform,
            crosswalk=crosswalk,
            data_source=data_source,
            term_lists=term_lists,
            correspondences=correspondences,
            fetch=fetch,
        )
        self.destination_mimetype = settings.WHYQD_DEFAULT_MIMETYPE
        self.destination_path = Path(settings.WHYQD_DIRECTORY)

    @property
    def get(self) -> TransformModel | None:
        """Get the transform model.

        Returns:
          Pydantic TransformModel or None
        """
        return self.model

    def set(
        self,
        *,
        transform: TransformModel | dict | Path | str | None = None,
        crosswalk: CrosswalkDefinition | CrosswalkModel | dict | Path | str | None = None,
        data_source: DataSourceModel | dict | Path | str | None = None,
        term_lists: Iterable[TermListModel | TermListDefinition] = (),
        correspondences: Iterable[CorrespondenceModel | CorrespondenceDefinition] = (),
        fetch: bool = False,
    ) -> None:
        """Update or create the transform.

        Parameters:
          transform: Path to a transform definition, or a dictionary conforming to a transform model.
          crosswalk: A definition, or a dictionary conforming to the CrosswalkModel, or a path to a saved definition.
          data_source: Path to a tabular data source, or a dictionary conforming to a data source model.
          term_lists: Term lists the crosswalk's schemas may reference, looked among before the stored copies.
          correspondences: Correspondences the crosswalk's actions may reference, looked among before the stored copies.
          fetch: Fetch a referenced list or correspondence neither given nor stored, from where the reference says it
            is.
        """
        referenced = {"term_lists": term_lists, "correspondences": correspondences, "fetch": fetch}
        # So that an update starts from the crosswalk as it is now
        if self.model and self.model.crosswalk:
            self.model.crosswalk = self.crosswalk.get
        self.model = self.definitions.build(kind=TransformModel, source=transform, model=self.model)
        # And update the original data
        # https://fastapi.tiangolo.com/tutorial/body-updates/#partial-updates-with-patch
        if self.model.dataSource and not data_source:
            self.data_source = self.model.dataSource
        elif data_source:
            if isinstance(data_source, DataSourceModel):
                self.data_source = data_source
            else:
                self.data_source = self.definitions.build(kind=DataSourceModel, source=data_source)
            self.model.dataSource = self.data_source
        if self.model.crosswalk and not crosswalk:
            self.crosswalk.set(crosswalk=self.model.crosswalk, **referenced)
        elif crosswalk:
            if isinstance(crosswalk, CrosswalkDefinition):
                self.crosswalk = crosswalk
            else:
                self.crosswalk.set(crosswalk=crosswalk, **referenced)
            self.model.crosswalk = self.crosswalk.get

    def process(self, *, strict: bool = False) -> None:
        """Perform a crosswalk. The output is at `.data` once built, a Polars dataframe, each column of the destination
        field's type (`.data.to_pandas()` for pandas, with the `pandas` extra); what the run found is at `.report`.

        Parameters:
          strict: Treat every warning as an error, so a run either builds exactly what a plain run builds, with nothing
            to check, or fails. Never stored on a definition.

        Raises:
          ConformanceError: If the table cannot conform to the destination schema, or under `strict` a value was read
            with something to check.
          ValueError: If the crosswalk is not valid on this data source, as `CrosswalkDefinition.validate` says.
        """
        self.ready()
        # The package imports this module, so its version is read here, once it has loaded
        import whyqd

        self.model.started = self.utc.now()
        self.model.ended = None
        self.model.whyqd = whyqd.__version__
        self.model.extensions = []
        self.model.references = []
        self.crosswalk.validate(data_source=self.model.dataSource)
        self.data = None
        self.data = self.conform(source=self.model.dataSource, strict=strict)
        self.model.extensions = self.ran()
        self.model.references = self.referenced()
        self.model.ended = self.utc.now()

    def referenced(self) -> list[ReferenceModel]:
        """Each term list a field of either schema references, once, in the order the fields name them, then each
        correspondence an action references, in the order of the actions: what a run reads, each pinned by its
        checksum."""
        fields = [*self.crosswalk.schema_source.fields.get_all(), *self.crosswalk.schema_destination.fields.get_all()]
        referenced = [field.termList for field in fields if field.termList is not None]
        referenced += [
            action.correspondence for action in self.crosswalk.crud.get_all() if action.correspondence is not None
        ]
        references = {}
        for reference in referenced:
            references.setdefault(reference.checksum.checksumValue, reference)
        return list(references.values())

    def ran(self) -> list[UsedExtensionModel]:
        """Each extension the run used, at its installed version exact, with what it runs with apart from its code:
        each action the crosswalk performs, a nested script's included, and each type a field of either schema
        names."""
        actions = self.crosswalk.crud
        named = actions.named()
        used = [
            self.definitions.extensions.used(
                declaration=declared, data=actions.parser.known[declared.name.upper()][0]().data()
            )
            for declared in self.crosswalk.get.extensions
            if declared.kind == ExtensionKind.ACTION.value and declared.name.upper() in named
        ]
        for schema in (self.crosswalk.schema_source, self.crosswalk.schema_destination):
            types = schema.types()
            typed = {field.dtype.lower() for field in schema.fields.get_all()}
            used += [
                self.definitions.extensions.used(declaration=declared, data=types[declared.name.lower()].data())
                for declared in schema.get.extensions
                if declared.kind == ExtensionKind.TYPE.value and declared.name.lower() in typed
            ]
        return used

    def types(self) -> dict[str, BaseExtensionType]:
        """The reader of each extension type either schema declares, by its name."""
        return self.crosswalk.schema_source.types() | self.crosswalk.schema_destination.types()

    def writers(self) -> dict[str, Callable[[pl.Series], pl.Series]]:
        """How each destination field of an extension type writes itself as text, by the field's name."""
        types = self.crosswalk.schema_destination.types()
        return {
            field.name: types[field.dtype.lower()].write
            for field in self.crosswalk.schema_destination.fields.get_all()
            if field.dtype.lower() in types
        }

    def diagnose(self, *, propose: bool = False) -> ReportModel:
        """What a run would find, building nothing and changing nothing here: the report `process` would leave, each
        invalid cell and warning among its findings. With `propose`, for each column read as a type, the policy to
        declare on its source field where one reading reads every cell, and otherwise a fact saying why none can be.
        Nothing is applied: declare what you decide on the source schema's field.

        A column is read as the type its source field declares, or an action reads it as, or the destination field an
        action maps it to. A source field already declaring a policy is left as it is.

        Parameters:
          propose: Also propose a policy for each typed column.

        Returns:
          The report.

        Raises:
          ValueError: Without both a data source and a crosswalk, or where the crosswalk is not valid on this data
            source, as `CrosswalkDefinition.validate` says.

        Examples:
          ```python
          import whyqd as qd

          transform = qd.TransformDefinition(crosswalk=CROSSWALK, data_source=DATASOURCE)
          report = transform.diagnose(propose=True)
          for proposal in report.proposals:
              print(proposal.field, proposal.value, proposal.evidence)
          ```
        """
        from whyqd.reading.proposal import ProposalParser
        from whyqd.reading.swapped import SwappedDateParser

        self.ready()
        held = self.report
        self.crosswalk.validate(data_source=self.model.dataSource)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                self.conform(source=self.model.dataSource)
            except ConformanceError:
                pass
        report, self.report = self.report, held
        if propose:
            proposer, swapped = ProposalParser(), SwappedDateParser()
            table, types, _, _ = self.reader.typed_table(source=self.model.dataSource)
            typed = self.typed()
            corrected = {found.field for found in report.findings if found.code == swapped.CODE}
            for name in sorted(corrected):
                field = self.crosswalk.schema_source.fields.get(name=name)
                found = swapped.propose(
                    field=name,
                    cells=table[name],
                    types=types[name],
                    dtype=field.dtype if field.policy else typed.get(name),
                    policy=field.policy,
                )
                if found is not None:
                    report.proposals.append(found)
            for name, dtype in typed.items():
                # Any other policy for a column of swapped dates would confirm them as they are
                if name not in table.columns or name in corrected:
                    continue
                found = proposer.propose(field=name, cells=table[name], types=types[name], dtype=dtype)
                if isinstance(found, FindingModel):
                    report.findings.append(found)
                elif found is not None:
                    report.proposals.append(found)
        return report

    def preview(self, *, rows: int = settings.PREVIEW_ROWS) -> PreviewModel:
        """The run, step by step, on the first rows after each, so a script is corrected rather than guessed at. Each
        action runs on the whole table, as `process` runs it, and is then cut to `rows`. Building nothing and changing
        nothing here: `data` and `report` stay as they were.

        Each action shows the row key, the source fields it read, and the destination fields it wrote, by their own
        names; a field both read and written shows as written. Then the conformed table and the run's report, or, where
        the run fails, the report saying why. An action that fails at the run, such as a cell splitting into more parts
        than `SEPARATE` names, stops the preview there, every action before it shown.

        Parameters:
          rows: How many of the first rows to show after each action.

        Returns:
          The preview.

        Raises:
          ValueError: Without both a data source and a crosswalk, or where the crosswalk is not valid on this data
            source, as `CrosswalkDefinition.validate` says.

        Examples:
          ```python
          import whyqd as qd

          transform = qd.TransformDefinition(crosswalk=CROSSWALK, data_source=DATASOURCE)
          preview = transform.preview(rows=5)
          for action in preview.actions:
              print(action.action, action.script, action.height)
              print(action.frame)
          ```
        """
        import polars as pl

        from whyqd.config.patterns import PythonPatterns
        from whyqd.sources.row_key import RowKeyParser

        self.ready()
        self.crosswalk.validate(data_source=self.model.dataSource)
        crud, row_key, preview = self.crosswalk.crud, RowKeyParser(), PreviewModel()

        def kept(place: int, script: ActionScriptModel, df: pl.DataFrame) -> None:
            parsed = crud.parse(script=script)
            read = list(
                dict.fromkeys(term.name for term in crud.flatten(parsed.source) if isinstance(term, FieldModel))
            )
            written = parsed.destination if isinstance(parsed.destination, list) else [parsed.destination]
            wrote = [field.name for field in written if field is not None]
            shown = [pl.col(column) for column in df.columns if row_key.is_part(column)]
            shown += [pl.col(name) for name in read if name in df.columns and name not in wrote]
            shown += [
                pl.col(f"{crud.DESTINATION}{name}").alias(name)
                for name in wrote
                if f"{crud.DESTINATION}{name}" in df.columns
            ]
            preview.actions.append(
                PreviewActionModel(
                    action=place,
                    script=script.script,
                    read=read,
                    wrote=wrote,
                    height=df.height,
                    frame=df.head(rows).select(shown),
                )
            )

        held = self.report
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                preview.conformed = self.conform(source=self.model.dataSource, each=kept).head(rows)
            preview.report = self.report
        except ConformanceError as e:
            preview.report = e.report
        except ValueError as e:
            coded = PythonPatterns.MESSAGE.match(str(e))
            if not coded:
                raise
            preview.error = FindingModel(
                code=coded.group(2), kind=FindingKind.ERROR, message=coded.group(1), action=len(preview.actions)
            )
        finally:
            self.report = held
        return preview

    def ready(self) -> None:
        """Raise an error unless there are both a data source and a crosswalk.

        Raises:
          ValueError: Naming what is missing.
        """
        missing = [name for name, part in self.PARTS.items() if not getattr(self.model, part)]
        if missing:
            them = "it" if len(missing) == 1 else "them"
            raise ValueError(
                f"The transform has no {' and '.join(missing)}, so it cannot run. Add {them} first. "
                "[whyqd:transform-unready]"
            )

    def typed(self) -> dict[str, str]:
        """Each source field read as a type, and that type: the destination's where an action maps the field directly,
        an action's where it reads the field as one, and the field's own where it declares one. A field already
        declaring a policy is left out, its reading being the wrangler's."""
        from whyqd.reading.conformance import ConformanceParser

        destination_fields = self.crosswalk.schema_destination.fields.get_all()
        conformance = ConformanceParser()
        conformance.extend(types=self.types())
        _, inputs, _, mapped = self.reads(conformance=conformance, destination_fields=destination_fields)
        found = {**mapped, **inputs}
        for field in self.crosswalk.schema_source.fields.get_all():
            if field.policy is not None:
                found.pop(field.name, None)
            elif field.dtype != FieldType.STRING.value:
                found[field.name] = field.dtype
        return found

    def conform(
        self,
        *,
        source: DataSourceModel,
        strict: bool = False,
        each: Callable[[int, ActionScriptModel, pl.DataFrame], None] | None = None,
    ) -> pl.DataFrame:
        """The table the crosswalk builds from `source`, conforming to the destination schema, or a failure that leaves
        its reasons in `report`. Under `strict`, every warning is an error. `each` is called after each action, as
        `CRUDAction.transform_all` calls it.

        Raises:
          ConformanceError: If the table cannot conform.
        """
        import polars as pl

        from whyqd.reading.conformance import ConformanceParser

        conformance = ConformanceParser()
        conformance.extend(types=self.types())
        origin, destination = self.crosswalk.schema_source, self.crosswalk.schema_destination
        destination_fields = destination.fields.get_all()
        policies, inputs, read_fields, _ = self.reads(conformance=conformance, destination_fields=destination_fields)
        self.warn_retired(conformance=conformance)
        table, types, places, place = self.reader.typed_table(source=source)
        conformance.locate(places=places, place=place)
        df = conformance.source(
            table=table,
            types=types,
            fields=origin.fields.get_all(),
            missing=origin.get.missingValues,
            inputs=inputs,
            text=self.crosswalk.crud.used_as_text(),
            read_fields=read_fields,
        )
        df = self.crosswalk.crud.transform_all(df=df, each=each)
        conformance.settle_source(df=df, read_fields=read_fields)
        row_key = [c for c in df.columns if conformance.row_key.is_part(c)]
        prefix = self.crosswalk.crud.DESTINATION
        built = {c.removeprefix(prefix): c for c in df.columns if c.startswith(prefix)}
        df = df.select([*row_key, *[pl.col(column).alias(name) for name, column in built.items()]])
        names = [f.name for f in destination_fields if f.name in df.columns]
        df = conformance.destination(
            df=df.select([*row_key, *names]),
            fields=destination_fields,
            missing=destination.get.missingValues,
            policies=policies,
        )
        if strict:
            conformance.errors += [
                found.model_copy(update={"kind": FindingKind.ERROR}) for found in conformance.warnings
            ]
            conformance.warnings = []
        self.report = conformance.report(path=source.path, mime=source.mime)
        if conformance.errors:
            problems, fields = len(conformance.errors), len({f.field for f in conformance.errors})
            raise ConformanceError(
                (
                    f"`{source.name}` does not conform to `{destination.get.name}`: {problems} error"
                    f"{'s' if problems > 1 else ''} in {fields} field{'s' if fields > 1 else ''}. Correct each error in "
                    "the report, and run the transform again. [whyqd:transform-failed]"
                ),
                report=self.report,
            )
        if conformance.warnings:
            count = len(conformance.warnings)
            warnings.warn(
                (
                    f"`{source.name}` was transformed with {count} warning{'s' if count > 1 else ''}. Check each in the "
                    "report. [whyqd:transform-warned]"
                ),
                UserWarning,
                stacklevel=2,
            )
        return df.select(names)

    def warn_retired(self, *, conformance) -> None:
        """Warn where an action assigns a term its field's list has retired, naming what replaces it or what to consider
        instead; an error under `strict`. The version referenced holds the term, so assigning it is not wrong, only
        dated."""
        destination = self.crosswalk.schema_destination
        for _, _, script in self.crosswalk.crud.placed():
            parsed = self.crosswalk.crud.parse(script=script)
            if not isinstance(parsed, CategoryScriptModel) or parsed.category is None:
                continue
            term_list = destination.term_lists.get(parsed.destination.name)
            term = destination.lists.term(model=term_list, category=parsed.category) if term_list else None
            if term is None or not term.deprecated:
                continue
            instead = destination.lists.instead(term=term)
            conformance.warn(
                code=ConformanceFinding.TERM_DEPRECATED.value,
                field=parsed.destination.name,
                says=f"assigns `{parsed.category.name}`, retired in `{term_list.name}` {term_list.release}, {instead}",
                count=0,
                first=None,
            )

    def reads(self, *, conformance, destination_fields: list) -> tuple[dict, dict, set, dict]:
        """What the crosswalk's actions read: the policy each destination field's text is built under, the undeclared
        source fields an action reads as a type, every source field read, and the destination type of each source field
        an action maps directly. Each policy is checked against its field, and a source field against the destination it
        maps to."""
        by_name = {field.name: field for field in destination_fields}
        for field in destination_fields:
            if field.policy and (field.policy.format is not None or field.policy.rules is not None):
                raise ValueError(
                    (
                        f"Destination field `{field.name}` specifies how a publisher wrote its values, which a shared schema "
                        "cannot know. Move its `format` and `rules` to the source field or the action. "
                        "[whyqd:policy-on-destination]"
                    )
                )
        policies, inputs, read_fields, mapped = {}, {}, set(), {}
        for script in self.crosswalk.crud.get_all():
            parsed = self.crosswalk.crud.parse(script=script)
            action = self.crosswalk.crud.parser.get_action_class(actn=parsed.action)
            destinations = parsed.destination or []
            destinations = destinations if isinstance(destinations, list) else [destinations]
            sources = [term for term in self.crosswalk.crud.flatten(parsed.source) if isinstance(term, FieldModel)]
            read_fields |= {field.name for field in sources}
            if action.reads_as:
                read = sources[1::2] if action.dated else sources
                inputs |= {field.name: action.reads_as.value for field in read}
            if action.maps_directly:
                for target in destinations:
                    for field in sources[::2] if action.dated else sources:
                        if target.name in by_name:
                            conformance.conflict(source=field, destination=by_name[target.name])
                            mapped[field.name] = by_name[target.name].dtype
            policy = script.policy if isinstance(script, ActionScriptModel) else None
            if policy is not None:
                outputs = policy if isinstance(policy, dict) else {target.name: policy for target in destinations}
                # A copy is read, so the action keeps its policy as written
                outputs = {target: held.model_copy(deep=True) for target, held in outputs.items()}
                for target, held in outputs.items():
                    if target in by_name:
                        held.standardise(dtype=by_name[target].dtype)
                        held.check(name=target, dtype=by_name[target].dtype)
                policies |= outputs
        return policies, inputs, read_fields, mapped

    def validate(
        self,
        *,
        transform: TransformModel | dict | Path | str,
        data_destination: DataSourceModel | dict | Path | str,
        mimetype_destination: str | MimeType | None = None,
        data_source: DataSourceModel | dict | Path | str | None = None,
        mimetype_source: str | MimeType | None = None,
        term_lists: Iterable[TermListModel | TermListDefinition] = (),
        correspondences: Iterable[CorrespondenceModel | CorrespondenceDefinition] = (),
        fetch: bool = False,
    ) -> bool:
        """Verify a transform: the term lists and correspondences it records are those its crosswalk references, its
        source is the file it was built from, its output is the file it saved, and running its crosswalk again on the
        source builds that output. Each is found by the checksum referenced, so a stored copy changed or gone is an
        error as the transform loads.

        The output is the file saved by its byte hash, or, for CSV and XLSX, by its cells (`fp0`), with a warning. Run
        again, the output is written in the same format and compared: Parquet and Feather by their typed values, CSV and
        XLSX by their cells. An output saved by whyqd 1.x is checked as 1.x checked it, which needs the `verify-1x`
        extra.

        Parameters:
          transform: Path to a transform definition, or a dictionary conforming to a transform model.
          data_destination: The output file to check, by path.
          mimetype_destination: The output file's format, where it differs from the stored one.
          data_source: The source, where it is not the one the transform names: a data source, a dictionary of one,
            or the path of the same file elsewhere.
          mimetype_source: For a source given by path, its format, where it differs from the stored one.
          term_lists: Term lists the crosswalk's schemas may reference, looked among before the stored copies.
          correspondences: Correspondences the crosswalk's actions may reference, looked among before the stored copies.
          fetch: Fetch a referenced list or correspondence neither given nor stored, from where the reference says it
            is.

        Raises:
          ImportError: For an output saved by 1.x, if the `verify-1x` extra is not installed.
          ValueError: If a referenced list or correspondence is not found, or differs from the copy referenced; those
            recorded are not those referenced; the source or the output is not the file the transform used or saved; or
            the run builds another output.

        Returns:
          A boolean `True` on successful validation.
        """
        self.set(transform=transform, term_lists=term_lists, correspondences=correspondences, fetch=fetch)
        listed = {reference.model_dump_json() for reference in self.model.references}
        if listed != {reference.model_dump_json() for reference in self.referenced()}:
            raise ValueError(
                (
                    f"Transform `{self.model.name}` records term lists other than those its crosswalk references, so the "
                    "transform has been edited. Run it again, and save it. [whyqd:references-unrecorded]"
                )
            )
        # Validate source
        model = self.model.dataSource
        if isinstance(data_source, DataSourceModel):
            model = data_source
        elif isinstance(data_source, dict):
            model = self.definitions.build(kind=DataSourceModel, source=data_source)
        elif data_source is not None:
            moved = {"path": str(data_source)}
            if mimetype_source:
                moved["mime"] = self.reader.get_mimetype(mimetype=mimetype_source)
            model = model.model_copy(update=moved)
        self.reader.verify(source=model)
        if self.model.dataDestination is None:
            raise ValueError(
                (
                    "The transform records no saved output to validate. Run it, and save its output. "
                    "[whyqd:transform-unbuilt]"
                )
            )
        moved = {"path": str(data_destination)}
        if mimetype_destination:
            moved["mime"] = self.reader.get_mimetype(mimetype=mimetype_destination)
        output = self.model.dataDestination.model_copy(update=moved)
        changed = (
            f"`{output.name}` is not the output this transform saved. Validate the file it saved. "
            "[whyqd:output-changed]"
        )
        recorded = list(self.model.extensions)
        # An output 1.x saved holds the table 1.x printed, so it is read and hashed as 1.x did
        table = output.get_checksum(ChecksumContent.TABLE_1X)
        if table is None:
            try:
                self.reader.verify(source=output)
            except ValueError as e:
                raise ValueError(changed) from e
        else:
            v1 = self.reader.v1
            if v1.table(df=v1.read(source=output.path, mimetype=output.mime, preserve=output.preserve)) != table:
                raise ValueError(changed)
        self.crosswalk.validate(data_source=model)
        df = self.conform(source=model)
        unreproduced = self.unreproduced(source=model.name, output=output.name, recorded=recorded)
        if table is not None:
            if self.reader.v1.table(df=df.to_pandas()) != table:
                raise ValueError(unreproduced)
            return True
        mime = self.reader.get_mimetype(mimetype=output.mime)
        with tempfile.TemporaryDirectory() as directory:
            again = self.reader.set(df=df, source=Path(directory) / "again", mimetype=mime, writers=self.writers())
            path = self.reader.location.locate(source=output.path)
            if not self.reader.reproduces(saved=output, path=path, again=again):
                raise ValueError(unreproduced)
        return True

    def unreproduced(self, *, source: str, output: str, recorded: list[UsedExtensionModel]) -> str:
        """The error for an output a run does not build again, naming each extension that ran otherwise than the
        transform records, its version or its data, as a cause to look at first."""
        installed = {(e.kind, e.name): e for e in self.ran()}
        changed = [
            f"`{was.name}` ran as {was.version}{f' with data `{was.data}`' if was.data else ''}, and is now "
            f"{now.version}{f' with data `{now.data}`' if now.data else ''}"
            for was in recorded
            if (now := installed.get((was.kind, was.name))) and (now.version, now.data) != (was.version, was.data)
        ]
        cause = f" {'; '.join(changed)}." if changed else ""
        return (
            f"Performing the crosswalk again on `{source}` does not produce `{output}`.{cause} Find what changed "
            "since it was saved. [whyqd:output-unreproduced]"
        )

    def provenance(self) -> dict:
        """The transform's record as [PROV-O](https://www.w3.org/TR/prov-o/), in JSON-LD: the run an activity, what it
        used and generated, whyqd and each extension that ran as software agents, and the crosswalk as its plan.

        Built from the record each time, never stored with it; `save(provenance=True)` writes it beside the record.
        How each part is written: `whyqd.parsers.provenance.ProvenanceParser`.

        Returns:
          A JSON-LD document, its prefixes in its own `@context`, so it reads with nothing fetched.

        Examples:
          ```python
          transform.process()
          transform.provenance()["@graph"][0]["@type"]  # "prov:Activity"
          ```
        """
        return self.prov.document(model=self.model)

    def save(
        self,
        *,
        filename: str | None = None,
        mimetype: str | None = None,
        directory: str | Path | None = None,
        created_by: str | None = None,
        hide_uuid: bool = False,
        format: str | None = None,
        provenance: bool = False,
        path: str | Path | None = None,
    ) -> bool:
        """Save model as a json file, and save crosswalked destination dataframe as a chosen mimetype.

        !!! info
            **NOTE:** by default, transformed data are saved as `PARQUET` as this is the most efficient.

            Declare your mime type like so:

            ```python
            MIMETYPE = "csv" # upper- or lower-case is fine
            ```


        Parameters:
          directory:  Defaults to working directory
          filename:  Defaults to model name
          mimetype: **whyqd** supports saving to CSV, XLSX, Feather and Parquet files. Defaults to Parquet. A CSV is
                    saved with its CSV on the Web metadata beside it, `<file>.csv-metadata.json`, saying each column's
                    type and how a list's items are separated (`DataSourceParser.metadata`); a CSV cannot keep a
                    missing list apart from an empty one, which Parquet and Feather do.
          created_by:  Declare the model creator/updater
          hide_uuid:  Hide all UUIDs in the nested JSON output.
          format: The definition format to write, one of `settings.FORMAT_VERSIONS` (`whyqd.config.settings`).
                  Defaults to the current one.
          provenance: Also write the record as PROV-O (`provenance`) beside it, as `<record>.prov.jsonld`.
          path: The output file to write, exactly as named, in place of `directory` and `filename`; its ending gives
                its format where `mimetype` does not. The record is written beside it, its ending `.transform`.

        Returns:
          Boolean True if saved.

        Raises:
          ValueError: For a format whyqd does not write, or a `path` whose ending is not its format's, before anything
            is saved.
        """
        if self.data is None:
            raise ValueError("The transform has no output to save. Run it first. [whyqd:transform-unbuilt]")
        if path is not None:
            path = Path(path)
            mimetype = mimetype or path.suffix.removeprefix(".")
        mimetype = self.reader.get_mimetype(mimetype=mimetype or self.destination_mimetype)
        self.reader.writable(mimetype=mimetype)
        if path is not None and path.suffix != mimetype.suffix:
            raise ValueError(
                (
                    f"`{path.name}` would be saved as {mimetype.name}, whose files end in `{mimetype.suffix}`. Rename it "
                    "to match. [whyqd:output-ending]"
                )
            )
        self.destination_mimetype = mimetype
        if directory:
            self.destination_path = self.definitions.directory(directory)
        today = self.utc.now().date().isoformat()
        if path is not None:
            source = self.definitions.directory(path.parent) / path.name
        elif filename:
            source = self.destination_path / f"{today}-{filename}{mimetype.suffix}"
        else:
            source = (
                self.destination_path
                / f"{today}-{self.model.crosswalk.schemaDestination.name}-{self.model.uuid}{mimetype.suffix}"
            )
        written = self.reader.set(df=self.data, source=source, mimetype=mimetype, writers=self.writers())
        fields = [
            field for field in self.crosswalk.schema_destination.fields.get_all() if field.name in self.data.columns
        ]
        self.model.dataDestination = self.reader.get_source_data_model(
            source=written, mimetype=mimetype, fields=fields, rows=len(self.data)
        )
        if path is not None:
            record = source.with_suffix(f".{self.model_name}")
        else:
            record = self.definitions.directory(directory) / self.filename(filename)
        saved = super().save(created_by=created_by, hide_uuid=hide_uuid, format=format, path=record)
        record = record.resolve()
        if provenance:
            beside = record.with_name(f"{record.name}{self.prov.SUFFIX}")
            self.definitions.save(text=json.dumps(self.provenance(), ensure_ascii=False), path=beside)
        if mimetype == MimeType.CSV:
            metadata = self.reader.metadata(
                df=self.data,
                source=written,
                activity=self.prov.named(str(self.model.uuid)),
                record=record.relative_to(written.resolve().parent, walk_up=True).as_posix(),
                writers=self.writers(),
            )
            beside = written.with_name(f"{written.name}{self.reader.METADATA_SUFFIX}")
            self.definitions.save(text=json.dumps(metadata, ensure_ascii=False), path=beside)
        return saved
