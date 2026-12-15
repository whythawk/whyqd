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
    filled: int = Field(..., description="How many rows hold a value; for a list, at least one item.")


class Ran(BaseModel):
    """What a transform built, and the files written."""

    rows: int = Field(..., description="The output's rows.")
    columns: int = Field(..., description="The output's columns.")
    fields: list[Filled] = Field(..., description="Each field the output holds, in its order.")
    checks: int = Field(..., description="How many things the run found to check, which `transform diagnose` lists.")
    codes: list[str] = Field([], description="The code of each kind of thing to check, naming its page.")
    written: list[str] = Field(..., description="Each file written: the output, its record, and any beside them.")


class PreviewedAction(BaseModel):
    """One action as it ran, and the first rows after it."""

    action: int = Field(..., description="Its place among the crosswalk's actions, from 0.")
    script: str = Field(..., description="Its script.")
    height: int = Field(..., description="The table's rows after it, all of them.")
    rows: list[dict[str, Any]] = Field(
        ..., description="The first rows, by column: the row key, what it read, and wrote."
    )


class Previewed(BaseModel):
    """A run on the first rows, step by step."""

    actions: list[PreviewedAction] = Field(..., description="Each action that ran.")
    conformed: list[dict[str, Any]] | None = Field(None, description="The output's first rows, where the run built it.")
    stopped: FindingModel | None = Field(None, description="The error that stopped the run at an action.")
    failed: list[FieldErrors] = Field([], description="Where the run failed, a field at a time.")


class ValidatedTransform(BaseModel):
    """A transform whose source, actions, and output are those recorded."""

    validated: str = Field(..., description="The transform's name.")
    output: str = Field(..., description="The output it builds again.")


def filled(definition: TransformDefinition) -> list[Filled]:
    """Each field of a transform's output, and how many of its rows hold something."""
    # The run has loaded it, and a command that only reads definitions does without
    import polars as pl

    types = {field.name: field.dtype for field in definition.model.crosswalk.schemaDestination.fields}
    found = []
    for column in definition.data:
        held = column.drop_nulls()
        if column.dtype.base_type() == pl.List:
            held = held.filter(held.list.drop_nulls().list.len() > 0)
        found.append(Filled(field=column.name, type=types[column.name], filled=len(held)))
    return found


@click.group(cls=Group)
def transform() -> None:
    """Run a crosswalk on a data source, and validate what it built."""


CROSSWALK = click.argument("crosswalk_file", type=SAVED, metavar="CROSSWALK")
SOURCE = click.argument("data", type=SAVED)


@transform.command("run")
@CROSSWALK
@SOURCE
@click.option(
    "--output",
    type=click.Path(dir_okay=False, path_type=Path),
    required=True,
    help="The output to write, exactly as named, in the format its name ends in: `.parquet`, `.feather`, `.csv`, or "
    "`.xlsx`.",
)
@click.option("--strict", is_flag=True, help="Fail on anything a plain run would only say to check.")
@click.option("--provenance", is_flag=True, help="Also write the record as PROV-O, beside it.")
@click.option("--name", help="The transform's name; its output's if not given.")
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
    """Run CROSSWALK on DATA, a saved data source, and write the output and its record.

    The output conforms to the destination schema, or nothing is written. Where it cannot, each field with an error is
    named with how many cells and the first row, and not what they hold: `transform diagnose` shows that. The record,
    the output's name ending in `.transform`, holds all that built it, for `transform validate`.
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
            checks=len(definition.report.findings),
            codes=sorted({finding.code for finding in definition.report.findings}),
            written=[str(output), str(record), *beside],
        )

    def render(ran: Ran) -> str:
        rows = [[f.field, f.type, f.filled] for f in ran.fields]
        lines = [f"{ran.rows} rows, {ran.columns} columns.", terminal.table(["Field", "Type", "Rows filled"], rows)]
        if ran.checks:
            found = ", ".join(ran.codes)
            lines.append(
                f"{ran.checks} to check ({found}): `whyqd transform diagnose {crosswalk_file} {data}` lists them."
            )
        return "\n".join([*lines, *(f"Wrote {path}." for path in ran.written)])

    terminal.run(call, as_json=as_json, render=render)


@transform.command("diagnose")
@CROSSWALK
@SOURCE
@click.option(
    "--propose", is_flag=True, help="Also propose how to read each column that takes a type; none is applied."
)
@AS_JSON
@referencing
def transform_diagnose(crosswalk_file: Path, data: Path, propose: bool, references: References, as_json: bool) -> None:
    """Report what running CROSSWALK on DATA would find, writing nothing. Prints cells of the data.

    Invalid cells are grouped by shape, each digit written as 9 and everything else as the cell has it, with how many
    there are and the first row, as the file numbers it.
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
    """Show the first rows after each action of CROSSWALK on DATA, writing nothing. Prints cells of the data.

    Each action shows the row key, the columns it read, and those it wrote; then the output, or why the run stopped.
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
@click.option("--output", type=SAVED, help="The output to check, where it is not where the record says.")
@click.option("--source", "origin", type=SAVED, help="The source's file, where it is not where the record says.")
@AS_JSON
@referencing
def transform_validate(
    file: Path, output: Path | None, origin: Path | None, references: References, as_json: bool
) -> None:
    """Prove the transform FILE records: that its source is the file it used, its output the file it wrote, and that
    running its actions again builds that output.

    Anything that is not what was recorded ends with exit code 4.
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
    """Print the record of the transform FILE as PROV-O, in JSON-LD: what it used, what it made, by what, and when."""
    terminal.run(
        lambda: TransformDefinition(transform=file, **references.every()).provenance(), as_json=True, render=str
    )
