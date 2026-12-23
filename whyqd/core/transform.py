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
    """The error raised when destination data do not conform to the destination schema.

    Its `report` lists every invalid value and constraint that was not met. It is a kind of `ValueError`.

    Parameters:
      message: The error message.
      report: The transform's report.
    """

    def __init__(self, message: str, *, report: ReportModel) -> None:
        super().__init__(message)
        self.report = report


class TransformDefinition(BaseDefinition):
    """Define a transform: perform a crosswalk on source data, and record both with the output.

    The saved transform contains the data source, the crosswalk, its schemas, and a checksum of the output, so that
    anyone with the source data can perform it again, and confirm that the output is the same.

    Parameters:
      transform: A saved transform's path, a dictionary conforming to the
        [TransformModel][whyqd.models.TransformModel], or the model.
      crosswalk: The crosswalk, as a [CrosswalkDefinition](crosswalk.md), a saved crosswalk's path, a dictionary, or the
        model.
      data_source: The data source, as a saved definition's path, a dictionary, or the model.
      term_lists: Term lists that the crosswalk's schemas reference, as `set` uses them.
      correspondences: Correspondences that the crosswalk's actions reference, as `set` uses them.
      fetch: Download a referenced term list or correspondence that you do not specify and have not stored.

    Examples:
      Every example here uses `world_bank.xlsx`, from [Import source data](../workflow/import.md):

      ```python
      import whyqd as qd

      datasource = qd.DataSourceDefinition()
      datasource.derive_model(
          source="world_bank.xlsx", mimetype="xlsx", sheet="Data", dialect={"skipRows": 3}
      )
      schema_source = qd.SchemaDefinition()
      schema_source.derive_model(data=datasource.get)
      crosswalk = qd.CrosswalkDefinition(
          schema_source=schema_source,
          schema_destination={
              "name": "urban_population",
              "fields": [
                  {"name": "country_code", "type": "string"},
                  {"name": "year", "type": "year"},
                  {"name": "population", "type": "integer"},
              ],
          },
      )
      years = datasource.column_names(letters="E:BL")
      crosswalk.actions.add_multi(
          terms=[
              "RENAME > 'country_code' < ['Country Code']",
              f"PIVOT_LONGER > ['year', 'population'] < {years}",
          ]
      )
      transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
      ```
    """

    # What a transform needs, by its name in a message, and the model's key for it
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
        """The transform's model, its data source and crosswalk included."""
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
        """Create the transform, or update it.

        An update replaces only what you specify. whyqd looks for each term list and correspondence that the crosswalk
        references in those you specify, then among your stored copies.

        Parameters:
          transform: A saved transform's path, a dictionary conforming to the
            [TransformModel][whyqd.models.TransformModel], or the model.
          crosswalk: The crosswalk, as a [CrosswalkDefinition](crosswalk.md), a saved crosswalk's path, a dictionary, or
            the model.
          data_source: The data source, as a saved definition's path, a dictionary, or the model.
          term_lists: Term lists that the crosswalk's schemas reference.
          correspondences: Correspondences that the crosswalk's actions reference.
          fetch: Download a referenced term list or correspondence that you do not specify and have not stored, from the
            address in the reference.

        Raises:
          ValueError: If the crosswalk has an invalid action, or a referenced term list or correspondence cannot be
            found, or is not the version referenced.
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
        """Perform the crosswalk on the source data, and validate the destination data.

        The destination data are then at `transform.data`, as a Polars dataframe, each column with the type of its
        field, and the report is at `transform.report`. Call `.to_pandas()` on the data for a pandas dataframe, which
        needs the `pandas` extra.

        Parameters:
          strict: Treat every warning as an error. This is not recorded in the transform.

        Raises:
          ConformanceError: If the destination data do not conform to the destination schema, or, with `strict`, if there
            is any warning.
          ValueError: If there is no data source or crosswalk, or the crosswalk is invalid for this data source.

        Examples:
          ```python
          transform.process()
          print(transform.data.head(2))
          ```

          ```text
          shape: (2, 3)
          ┌──────────────┬────────────┬────────────┐
          │ country_code ┆ year       ┆ population │
          │ ---          ┆ ---        ┆ ---        │
          │ str          ┆ date       ┆ i64        │
          ╞══════════════╪════════════╪════════════╡
          │ ABW          ┆ 1960-12-31 ┆ 27526      │
          │ ABW          ┆ 1961-12-31 ┆ 28141      │
          └──────────────┴────────────┴────────────┘
          ```
        """
        self.ready()
        # Imported here, as the package imports this module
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
        """Return each term list that a field references, then each correspondence that an action references, once."""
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
        """Return each extension the transform used, with its installed version and that of any data it depends on.

        These are the extension actions in the crosswalk, nested scripts included, and the extension types of the
        fields in either schema.
        """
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
        """Return the class that coerces each extension type in either schema, by the type's name."""
        return self.crosswalk.schema_source.types() | self.crosswalk.schema_destination.types()

    def writers(self) -> dict[str, Callable[[pl.Series], pl.Series]]:
        """Return the function that writes an extension type's values as text, by the destination field's name."""
        types = self.crosswalk.schema_destination.types()
        return {
            field.name: types[field.dtype.lower()].write
            for field in self.crosswalk.schema_destination.fields.get_all()
            if field.dtype.lower() in types
        }

    def diagnose(self, *, propose: bool = False) -> ReportModel:
        """Report what `process` would find, without producing any data.

        Nothing is changed, this definition included. The report lists every invalid value and every warning, where
        `process` would raise an error.

        Parameters:
          propose: Also propose a policy for each column whose values are coerced from text, such as how its dates are
            written. A column whose field already has a policy is left out. Review each proposal, and specify those you
            accept in the source schema.

        Returns:
          The report. If no one policy suits every value in a column, a fact describes why.

        Raises:
          ValueError: If there is no data source or crosswalk, or the crosswalk is invalid for this data source.

        Examples:
          ```python
          report = transform.diagnose(propose=True)
          print(len(report.findings), "findings,", len(report.proposals), "proposals")
          ```

          ```text
          0 findings, 0 proposals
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
                # Any other policy for a column of swapped dates would accept them as they are
                if name not in table.columns or name in corrected:
                    continue
                found = proposer.propose(field=name, cells=table[name], types=types[name], dtype=dtype)
                if isinstance(found, FindingModel):
                    report.findings.append(found)
                elif found is not None:
                    report.proposals.append(found)
        return report

    def preview(self, *, rows: int = settings.PREVIEW_ROWS) -> PreviewModel:
        """Return the first rows after each action, to confirm that each does what you expect.

        Nothing is changed, `transform.data` and `transform.report` included. Every action is performed on all of the
        source data, and only the rows returned are limited.

        For each action, the preview has the row indexes, the source fields it used, and the destination fields it
        created. It ends with the first rows of the destination data, and the report. If an action fails, the preview
        stops there, with the error.

        Parameters:
          rows: The number of rows to return after each action.

        Returns:
          The preview, as a [PreviewModel][whyqd.models.PreviewModel].

        Raises:
          ValueError: If there is no data source or crosswalk, or the crosswalk is invalid for this data source.

        Examples:
          ```python
          preview = transform.preview(rows=2)
          for action in preview.actions:
              print(action.wrote, action.height, "rows")
          print(preview.actions[0].frame)
          ```

          ```text
          ['country_code'] 264 rows
          ['year', 'population'] 15840 rows
          shape: (2, 3)
          ┌─────────┬──────────────┬──────────────┐
          │ __row__ ┆ Country Code ┆ country_code │
          │ ---     ┆ ---          ┆ ---          │
          │ u32     ┆ str          ┆ str          │
          ╞═════════╪══════════════╪══════════════╡
          │ 0       ┆ ABW          ┆ ABW          │
          │ 1       ┆ AFG          ┆ AFG          │
          └─────────┴──────────────┴──────────────┘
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
          ValueError: If either is missing. The message includes which.
        """
        missing = [name for name, part in self.PARTS.items() if not getattr(self.model, part)]
        if missing:
            them = "it" if len(missing) == 1 else "them"
            raise ValueError(
                f"The transform has no {' and '.join(missing)}, so it cannot run. Add {them} first. "
                "[whyqd:transform-unready]"
            )

    def typed(self) -> dict[str, str]:
        """Return the type to which each source field's values are coerced, by the field's name.

        The type is the source field's own, or the one an action needs, or that of the destination field an action maps
        it to. A field that already has a policy is left out.
        """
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
        """Perform the crosswalk, and return destination data that conform to the destination schema.

        Whether or not they conform, `transform.report` is then what was found.

        Parameters:
          source: The data source.
          strict: Treat every warning as an error.
          each: A function to call after each action, as `CRUDAction.transform_all` does.

        Raises:
          ConformanceError: If the data do not conform.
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
        conformance.warnings += self.crosswalk.crud.unlisted_findings(df=df)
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
        """Add a warning for each action that assigns a term its term list has retired.

        The message includes what replaces the term, or what to consider instead. It is not an error, as the version
        referenced still contains the term.
        """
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
        """Determine which source fields the crosswalk uses, and how their values are coerced.

        Returns:
          Four things: the policy for each destination field an action writes as text; the type an action needs from each
          source field; the name of every source field used; and the destination type of each source field that an action
          maps directly.

        Raises:
          ValueError: If a policy does not suit its field, or a source field's type conflicts with that of the
            destination field it is mapped to.
        """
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
                # A copy, so that the action's own policy does not change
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
        """Confirm that a saved transform produces its output from its source data.

        whyqd confirms that the source data and the output are the files recorded, and then performs the crosswalk again
        and compares the result with the output. If a CSV or an XLSX has been saved again, but every cell is the same,
        it is valid, with a warning.

        An output from whyqd 1.x is validated as 1.x did it, which needs the `verify-1x` extra.

        Parameters:
          transform: A saved transform's path, a dictionary, or the model.
          data_destination: The output file's path.
          mimetype_destination: The output file's format, if it is not the one recorded.
          data_source: The source file's path, if it is not the one recorded, or a data source, as a dictionary or the
            model.
          mimetype_source: The source file's format, if you specify its path and it is not the one recorded.
          term_lists: Term lists that the crosswalk's schemas reference.
          correspondences: Correspondences that the crosswalk's actions reference.
          fetch: Download a referenced term list or correspondence that you do not specify and have not stored, from the
            address in the reference.

        Returns:
          `True` if the transform is valid.

        Raises:
          ValueError: If the source data or the output have changed, the result is different, or a referenced term list
            or correspondence cannot be found, or is not the one recorded.
          ImportError: If the output is from whyqd 1.x, and the `verify-1x` extra is not installed.

        Examples:
          ```python
          transform.process()
          transform.save(path="urban.parquet")
          saved = qd.TransformDefinition()
          print(saved.validate(transform="urban.transform", data_destination="urban.parquet"))
          ```

          ```text
          True
          ```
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
        # An output from 1.x has a checksum of the table as 1.x printed it, so it must be opened as 1.x did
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
        """Return the error message for a transform that no longer produces its output.

        It includes each extension whose version, or whose data, is not the one recorded, as the likely cause.
        """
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
        """Return the transform's provenance as linked data, by [PROV-O](https://www.w3.org/TR/prov-o/).

        It describes the transform as an activity, with the data it used and produced, the crosswalk as its plan, and
        whyqd, with any extensions, as the software. To save it with the transform, specify `provenance=True` in `save`.

        Returns:
          A JSON-LD document, as a dictionary. It contains its own `@context`.

        Examples:
          ```python
          transform.process()
          print(transform.provenance()["@graph"][0]["@type"])
          ```

          ```text
          prov:Activity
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
        """Save the output, and the transform that produced it.

        Existing files are overwritten, and a folder that does not exist is created.

        Saving a CSV also saves its [CSV on the Web](https://www.w3.org/TR/tabular-metadata/) metadata beside it, as
        `<output>.csv-metadata.json`, as a CSV alone cannot record each column's type.

        Parameters:
          filename: A name for both files. The output's begins with the date, such as `2026-04-01-urban.parquet`, and the
            transform's is `urban.transform`. By default, the output has the names of the date, the destination schema,
            and the transform's UUID, and the transform has its own `name`.
          mimetype: The output's format: `parquet`, `feather`, `csv`, or, with the `excel` extra, `xlsx`. By default,
            the ending of `path`, or the last format you saved in, or else `parquet`.
          directory: The folder to save in. By default, `WHYQD_DIRECTORY` if it is set, otherwise the current folder.
          created_by: Your name, or that of whoever changed the definition, for its version history.
          hide_uuid: Leave out every UUID.
          format: The definition format. Specify `"1.x"` to share the transform with someone who has an older whyqd. By
            default, the current format.
          provenance: Also save the transform's provenance, as `<transform>.prov.jsonld`.
          path: The output file, exactly as named, instead of `directory` and `filename`. The transform has the same
            name, ending in `.transform`.

        Returns:
          `True` once saved.

        Raises:
          ValueError: If you have not run the transform, whyqd cannot save in that format, or the ending of `path` is
            not that of `mimetype`.
          ImportError: If you save an `xlsx`, and the `excel` extra is not installed.

        Examples:
          ```python
          from pathlib import Path

          transform.process()
          transform.save(path="output/urban.csv")
          print(sorted(file.name for file in Path("output").iterdir()))
          ```

          ```text
          ['urban.csv', 'urban.csv-metadata.json', 'urban.transform']
          ```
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
