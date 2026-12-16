# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd transform` commands."""

from __future__ import annotations

import json
import warnings
from pathlib import Path
from typing import Any

import click
from pydantic import BaseModel, Field

from whyqd.cli.options import AS_JSON, REPLACE, SAVED, References, referencing
from whyqd.cli.terminal import NOTHING, FieldErrors, Group, terminal
from whyqd.config.settings import settings
from whyqd.core.transform import TransformDefinition
from whyqd.dtypes import MimeType
from whyqd.models import FindingModel, PreviewModel, ReportModel, TransformModel


class Filled(BaseModel):
    """One field of an output, and how much of it holds something, without what it holds."""

    field: str = Field(..., description="The destination schema's field.")
    type: str = Field(..., description="Its type.")
    filled: int = Field(
        ...,
        description="How many rows have a value, which empty text or only spaces is not. For a list, at least one item.",
    )


class Warned(BaseModel):
    """One kind of warning a transform has, and where, without the values of its cells."""

    code: str = Field(..., description="The warning's code, which names its documentation page.")
    fields: list[str] = Field(..., description="The schema fields with this warning.")
    cells: int = Field(0, description="How many cells have it, over all of them.")

    @classmethod
    def of(cls, report: ReportModel) -> list[Warned]:
        """A report's findings, a code at a time."""
        alike: dict[str, list[FindingModel]] = {}
        for finding in report.findings:
            alike.setdefault(finding.code, []).append(finding)
        return [
            cls(
                code=code,
                fields=list(dict.fromkeys(f.field for f in found if f.field)),
                cells=sum(f.count or 0 for f in found),
            )
            for code, found in sorted(alike.items())
        ]

    def line(self) -> str:
        """The warning on a line, naming the first few of many fields."""
        many = f"{len(self.fields)} field{'s' if len(self.fields) != 1 else ''}"
        cells = f", {self.cells} cell{'s' if self.cells != 1 else ''}" if self.cells else ""
        named = FindingModel.listed([f"`{field}`" for field in self.fields], limit=terminal.ALIKE)
        return f"Warning: `{self.code}` in {many}{cells}: {named}."


class Ran(BaseModel):
    """What a transform produced, and the files saved."""

    rows: int = Field(..., description="The output's rows.")
    columns: int = Field(..., description="The output's columns.")
    fields: list[Filled] = Field(..., description="Each field in the output, in order.")
    warnings: list[Warned] = Field([], description="Each kind of warning, which `transform diagnose` describes.")
    written: list[str] = Field(
        ..., description="Each file saved: the output, its transform definition, and any others."
    )


class PreviewedAction(BaseModel):
    """One action as it ran, and the first rows after it."""

    action: int = Field(..., description="Its place among the crosswalk's actions, from 0.")
    script: str = Field(..., description="Its script.")
    height: int = Field(..., description="The table's rows after it, all of them.")
    rows: list[dict[str, Any]] = Field(
        ..., description="The first rows, by column: the row key, what it read, and wrote."
    )


class Previewed(BaseModel):
    """A transform of the first rows, action by action."""

    actions: list[PreviewedAction] = Field(..., description="Each action that ran.")
    conformed: list[dict[str, Any]] | None = Field(
        None, description="The output's first rows, if the transform produced it."
    )
    stopped: FindingModel | None = Field(None, description="The error with which an action stopped the transform.")
    failed: list[FieldErrors] = Field([], description="For a transform that failed, the errors in each field.")


class ValidatedTransform(BaseModel):
    """A transform whose source, actions, and output are those recorded."""

    validated: str = Field(..., description="The transform's name.")
    output: str = Field(..., description="The output it produces again.")


def filled(definition: TransformDefinition) -> list[Filled]:
    """Each field of a transform's output, and how many of its rows hold something."""
    # The run has loaded it, and a command that only reads definitions does without
    import polars as pl

    from whyqd.reading.reading import ReadingParser

    types = {field.name: field.dtype for field in definition.model.crosswalk.schemaDestination.fields}
    found = []
    for column in definition.data:
        held = column.drop_nulls()
        if column.dtype.base_type() == pl.List:
            held = held.filter(held.list.drop_nulls().list.len() > 0)
        elif column.dtype == pl.String:
            held = held.filter(~ReadingParser().is_blank(held))
        found.append(Filled(field=column.name, type=types[column.name], filled=len(held)))
    return found


@click.group(cls=Group)
def transform() -> None:
    """Perform a crosswalk on source data, and validate the output."""


CROSSWALK = click.argument("crosswalk_file", type=SAVED, metavar="CROSSWALK")
SOURCE = click.argument("data", type=SAVED)


@transform.command("run")
@CROSSWALK
@SOURCE
@click.option(
    "--output",
    type=click.Path(dir_okay=False, path_type=Path),
    required=True,
    help=(
        "The output to save, exactly as named, in the format its name ends in: `.parquet`, `.feather`, `.csv`, or"
        " `.xlsx`."
    ),
)
@click.option("--strict", is_flag=True, help="Fail on anything that is otherwise a warning.")
@click.option(
    "--provenance", is_flag=True, help=("Also save the transform's provenance, as PROV-O, in the same folder.")
)
@click.option("--name", help="The transform's name. Its output's name by default.")
@REPLACE
@AS_JSON
@referencing
def transform_run(
    crosswalk_file: Path,
    data: Path,
    output: Path,
    strict: bool,
    provenance: bool,
    name: str | None,
    replace: bool,
    references: References,
    as_json: bool,
) -> None:
    """Perform CROSSWALK on DATA, a saved data source, and save the output and its transform definition.

    The output conforms to the destination schema, or nothing is saved. If it does not conform, the error reports each
    field, how many of its cells are invalid, and the first row, but not their values, which `transform diagnose` shows.
    The transform definition is saved as the output's name ending in `.transform`, and records everything `transform
    validate` needs.
    """

    def call() -> Ran:
        record = output.with_suffix(".transform")
        for path in (output, record):
            terminal.output(path, replace=replace)
        definition = TransformDefinition(
            transform={"name": name or output.stem}, crosswalk=crosswalk_file, data_source=data, **references.every()
        )
        warnings.filterwarnings("ignore", message=terminal.CHECKS)
        definition.process(strict=strict)
        definition.save(path=output, provenance=provenance)
        beside = [f"{output}{definition.reader.METADATA_SUFFIX}"] if output.suffix == MimeType.CSV.suffix else []
        beside += [f"{record}{definition.prov.SUFFIX}"] if provenance else []
        return Ran(
            rows=definition.data.height,
            columns=definition.data.width,
            fields=filled(definition),
            warnings=Warned.of(definition.report),
            written=[str(output), str(record), *beside],
        )

    def render(ran: Ran) -> str:
        rows = [[f.field, f.type, f.filled] for f in ran.fields]
        lines = [f"{ran.rows} rows, {ran.columns} columns.", terminal.table(["Field", "Type", "Rows filled"], rows)]
        if ran.warnings:
            lines += [warned.line() for warned in ran.warnings]
            lines.append(
                f"`whyqd transform diagnose {crosswalk_file} {data}` describes each, and prints cells of the data."
            )
        return "\n".join([*lines, *(f"Wrote {path}." for path in ran.written)])

    terminal.run(call, as_json=as_json, render=render)


@transform.command("diagnose")
@CROSSWALK
@SOURCE
@click.option(
    "--propose",
    is_flag=True,
    help=("Also propose a policy for each column that is coerced to a type. None is applied."),
)
@AS_JSON
@referencing
def transform_diagnose(crosswalk_file: Path, data: Path, propose: bool, references: References, as_json: bool) -> None:
    """Report every error and warning that performing CROSSWALK on DATA would find, and save nothing. Prints cells of
    the data.

    Invalid values are grouped by shape, with each digit shown as 9 and everything else as it is in the cell. Each
    group reports how many cells it has, and the number of the first row.
    """

    def render(report: ReportModel) -> str:
        lines = terminal.findings(report.findings)
        for proposal in report.proposals:
            value = json.dumps(terminal.plain(proposal)["value"], ensure_ascii=False)
            lines.append(f"Proposed for `{proposal.field}`: {value}. {proposal.evidence}")
        return "\n".join(lines) or NOTHING

    terminal.run(
        lambda: TransformDefinition(crosswalk=crosswalk_file, data_source=data, **references.every()).diagnose(
            propose=propose
        ),
        as_json=as_json,
        render=render,
    )


@transform.command("preview")
@CROSSWALK
@SOURCE
@click.option(
    "--rows",
    "count",
    type=click.IntRange(min=1),
    default=settings.PREVIEW_ROWS,
    show_default=True,
    help="How many of the first rows to show after each action.",
)
@AS_JSON
@referencing
def transform_preview(crosswalk_file: Path, data: Path, count: int, references: References, as_json: bool) -> None:
    """Show the first rows after each action of CROSSWALK on DATA, and save nothing. Prints cells of the data.

    For each action, it shows the row key, the columns the action read, and those it wrote. It then shows the output, or
    the error on which the transform failed.
    """

    def first(frame: Any) -> list[dict[str, Any]]:
        # Polars writes its own types as JSON, which a date or a decimal in a row of Python values is not
        return json.loads(frame.write_json())

    def call() -> Previewed:
        definition = TransformDefinition(crosswalk=crosswalk_file, data_source=data, **references.every())
        found: PreviewModel = definition.preview(rows=count)
        return Previewed(
            actions=[
                PreviewedAction(action=s.action, script=s.script, height=s.height, rows=first(s.frame))
                for s in found.actions
            ],
            conformed=None if found.conformed is None else first(found.conformed),
            stopped=found.error,
            failed=FieldErrors.of(found.report) if found.report else [],
        )

    def shown(rows: list[dict[str, Any]]) -> str:
        return terminal.table(list(rows[0]), [list(row.values()) for row in rows]) if rows else "No rows."

    def render(found: Previewed) -> str:
        parts = [f"Action {s.action}: {s.script}\n{s.height} rows\n{shown(s.rows)}" for s in found.actions]
        if found.conformed is not None:
            parts.append(f"Output\n{shown(found.conformed)}")
        if found.stopped is not None:
            parts.append(f"Stopped: {found.stopped}")
        if found.failed:
            parts.append("\n".join(["Failed", *(f"  {field.line(place='row')}" for field in found.failed)]))
        return "\n\n".join(parts)

    terminal.run(call, as_json=as_json, render=render)


@transform.command("validate")
@click.argument("file", type=SAVED)
@click.option("--output", type=SAVED, help="The output to validate, if it is no longer where the transform records.")
@click.option(
    "--source", "origin", type=SAVED, help=("The source's file, if it is no longer where the transform records.")
)
@AS_JSON
@referencing
def transform_validate(
    file: Path, output: Path | None, origin: Path | None, references: References, as_json: bool
) -> None:
    """Validate the transform FILE: that its source and its output are the files it records, and that performing its
    crosswalk again produces the same output.

    If anything differs from what is recorded, the command fails with exit code 4.
    """

    def call() -> ValidatedTransform:
        definition, given = TransformDefinition(), references.every()
        held = definition.definitions.build(kind=TransformModel, source=file).dataDestination
        path = str(output or (held.path if held else ""))
        warnings.filterwarnings("ignore", message=terminal.CHECKS)
        definition.validate(transform=file, data_destination=path, data_source=origin, **given)
        return ValidatedTransform(validated=definition.get.name, output=path)

    terminal.run(
        call,
        as_json=as_json,
        render=lambda found: f"The source, the actions, and the output `{found.output}` are those recorded.",
    )


@transform.command("provenance")
@click.argument("file", type=SAVED)
@referencing
def transform_provenance(file: Path, references: References) -> None:
    """Print the provenance of the transform FILE, as PROV-O in JSON-LD: what it used, what it produced, by what, and
    when.
    """
    terminal.run(
        lambda: TransformDefinition(transform=file, **references.every()).provenance(), as_json=True, render=str
    )
