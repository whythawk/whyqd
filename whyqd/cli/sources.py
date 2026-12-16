# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd source` commands."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, get_args

import click
from pydantic import BaseModel, Field

from whyqd.cli.options import AS_JSON, LIMIT, LIST_HELP, MATCHING, OUTPUT, REPLACE, SAVED, holds, kebab, quoted
from whyqd.cli.schemas import policy_proposed
from whyqd.cli.terminal import NOTHING, Group, terminal
from whyqd.core import DataSourceDefinition, SchemaDefinition
from whyqd.dtypes import MimeType
from whyqd.models import DataSourceModel, DialectModel, DataStructureModel, ReportModel, ShownModel


class Derived(BaseModel):
    """What can be addressed in a file, and the data sources saved from it."""

    structures: list[DataStructureModel] = Field(..., description="Each sheet's structure, or the file's one.")
    written: list[str] = Field([], description="Each file written.")


class ValueCount(BaseModel):
    """One of a column's values, and how many cells hold it."""

    value: str
    count: int


class Values(BaseModel):
    """A column's distinct values, the commonest first."""

    column: str = Field(..., description="The column's name.")
    distinct: int = Field(..., description="How many distinct values it has.")
    blank: int = Field(..., description="How many of its cells are empty.")
    matching: int | None = Field(None, description="How many distinct values contain the text requested, if any.")
    values: list[ValueCount] = Field(..., description="The values shown, up to the limit.")


class ValidatedSource(BaseModel):
    """A data source whose file is the one it was derived from."""

    validated: str = Field(..., description="The data source's name.")


FORMATS = sorted(m.name.lower() for m in MimeType)
# The dialect's settings a person declares: what settled an encoding is whyqd's to record
DIALECT = {name: field for name, field in DialectModel.model_fields.items() if name not in ("sheet", "encodingMethod")}
# What is typed for a setting's value where a shell cannot pass the value itself
TYPED = {"trim": ("both", True), "quoteChar": ("null", None), "delimiter": (r"\t", "\t")}


def typed(name: str, value: Any) -> str:
    """The option that declares a setting, as a person types it."""
    option = f"--{kebab(name)}"
    if name in TYPED and value == TYPED[name][1]:
        value = TYPED[name][0]
    if isinstance(value, bool):
        return option if value else f"--no-{kebab(name)}"
    text = ",".join(map(str, value)) if isinstance(value, list) else str(value)
    return f"{option} {quoted(text)}"


def whole_numbers(context: click.Context, option: click.Parameter, value: str | None) -> list | None:
    """An option's numbers, written joined by commas, in brackets or without them."""
    if value is None:
        return None
    try:
        return [json.loads(part) for part in value.strip().removeprefix("[").removesuffix("]").split(",")]
    except ValueError as error:
        raise click.BadParameter("write numbers joined by commas, as `47,1`.") from error


def dialect_options(command: Callable) -> Callable:
    """Give a command an option for each setting of the dialect, named and described by its model."""
    for name, field in reversed(DIALECT.items()):
        kind: dict[str, Any] = {"help": field.description}
        option = f"--{kebab(name)}"
        if field.annotation is bool:
            option = f"{option}/--no-{kebab(name)}"
            kind["default"] = None
        elif field.annotation is int:
            kind["type"] = int
        elif name == "trim":
            kind |= {"is_flag": False, "flag_value": "both", "type": click.Choice(["both", "start", "end"])}
        elif name == "delimiter":
            kind["help"] += rf" `{TYPED[name][0]}` is a tab."
        elif name in ("rowsPerRecord", "columns"):
            kind |= {"callback": whole_numbers, "metavar": "NUMBERS"}
        elif choices := [c for a in get_args(field.annotation) for c in get_args(a)]:
            kind["type"] = click.Choice(choices)
        command = click.option(option, name, **kind)(command)
    command = click.option(
        "--format",
        "mimetype",
        type=click.Choice(FORMATS),
        help=("The file's format, if its name does not indicate it."),
    )(command)
    return click.option("--sheet", help="The sheet to open, in a workbook of several.")(command)


def declared(given: dict[str, Any], *, sheet: str | None = None) -> dict[str, Any]:
    """The dialect a command's options declare, what was not given left to its default."""
    dialect = {name: value for name, value in given.items() if value is not None}
    dialect |= {name: value for name, (text, value) in TYPED.items() if dialect.get(name) == text}
    return dialect | ({"sheet": sheet} if sheet else {})


def named_format(path: Path, mimetype: str | None) -> str:
    """A file's format: the one given, or the one its name ends in.

    Raises:
      ValueError: For a name ending in none whyqd reads.
    """
    named = mimetype or path.suffix.removeprefix(".").lower()
    if named not in FORMATS:
        raise ValueError(
            (
                f"`{path.name}` does not end in a format that whyqd reads. Specify one by `--format`: "
                f"{', '.join(FORMATS)}. [whyqd:format-unknown]"
            )
        )
    return named


def structures_text(structures: list[DataStructureModel]) -> str:
    """Each structure on a line: the sheet, its header, its rows as the file numbers them and as an action does, and its
    columns."""
    place = structures[0].place
    rows = [
        [
            structure.sheet or structure.name,
            "none"
            if structure.header is None
            else f"{place} {structure.header.first}"
            if structure.header.first == structure.header.last
            else f"{place}s {structure.header}",
            structure.rows or "none",
            structure.index or "none",
            f"{structure.letters} ({len(structure.columns)})" if structure.letters else "none",
        ]
        for structure in structures
    ]
    return terminal.table(
        ["Sheet" if structures[0].sheet else "File", "Header", f"{place}s".capitalize(), "Index", "Columns"], rows
    )


@click.group(cls=Group)
def source() -> None:
    """Derive a data source from a file, report its structure, and validate that the file is unchanged."""


@source.command("derive")
@click.argument("file", type=SAVED)
@click.option(
    "--all-sheets", is_flag=True, help=("Save a data source for every sheet, each opened with the default settings.")
)
@click.option("--name", "names", multiple=True, help="A column's name, to replace the one in the header." + LIST_HELP)
@dialect_options
@OUTPUT
@REPLACE
@AS_JSON
def source_derive(
    file: Path,
    all_sheets: bool,
    names: tuple[str, ...],
    sheet: str | None,
    mimetype: str | None,
    output: Path | None,
    replace: bool,
    as_json: bool,
    **given: Any,
) -> None:
    """Derive a data source from FILE, report its structure, and save it.

    For each sheet, it prints the header, the row numbers as a spreadsheet shows them, the row indexes a crosswalk
    action uses for the same rows, and the column letters. Compare them with the file open in another application, and
    specify whatever differs, such as `--skip-rows 3`.

    A workbook of several sheets needs `--sheet` or `--all-sheets`. Without either, its sheets are listed and nothing is
    saved. The data source is saved in the current folder, as FILE's name ending in `.data`, unless `--output` specifies
    another.
    """
    dialect = declared(given)
    if all_sheets and (sheet or dialect or names or output):
        raise click.UsageError(
            "`--all-sheets` accepts no setting, name, or output. To specify one, derive a single sheet."
        )
    several: list[DataStructureModel] = []

    def call() -> Derived:
        definition = DataSourceDefinition()
        kind = named_format(file, mimetype)
        definition.derive_model(
            source=file,
            mimetype=kind,
            dialect=dialect or None,
            names=list(names) or None,
            sheet=sheet,
        )
        models: list[DataSourceModel] = definition.get if isinstance(definition.get, list) else [definition.get]
        structures = definition.structure()
        if len(models) > 1 and not all_sheets:
            several.extend(structures)
            definition.one()
        paths = [
            output or Path(f"{file.stem}{f'-{structure.sheet}' if all_sheets and structure.sheet else ''}.data")
            for structure in structures
        ]
        for path in paths:
            terminal.output(path, replace=replace)
        for model, path in zip(models, paths, strict=True):
            DataSourceDefinition(source=model).save(path=path)
        return Derived(structures=structures, written=[str(path) for path in paths])

    def render(result: Derived) -> str:
        return "\n".join([structures_text(result.structures), *(f"Wrote {path}." for path in result.written)])

    try:
        terminal.run(call, as_json=as_json, render=render)
    finally:
        if several and not as_json:
            click.echo(structures_text(several))


@source.command("show")
@click.argument("data", type=SAVED)
@click.option("--rows", help="Row numbers, from 1 as a spreadsheet shows them, such as `5:8,12`.")
@click.option("--index", help="Row indexes, from 0 after the header, such as `3:6`.")
@click.option("--columns", "letters", help="Column letters, such as `A:D`. Every column by default.")
@AS_JSON
def source_show(data: Path, rows: str | None, index: str | None, letters: str | None, as_json: bool) -> None:
    """Show rows of DATA, a saved data source, each with its row number and its row index. Prints cells of the data.

    Specify the rows by `--rows` or by `--index`, but not both. `--rows` takes row numbers, counted from 1 as a
    spreadsheet shows them. `--index` takes row indexes, counted from 0 after the header.
    """

    def render(shown: ShownModel) -> str:
        head = [
            str(shown.place).capitalize(),
            "Index",
            *(f"{a} {b}" for a, b in zip(shown.letters, shown.columns, strict=True)),
        ]
        return terminal.table(
            head,
            [
                [row.rows.first if row.rows.first == row.rows.last else row.rows, row.index, *row.cells]
                for row in shown.rows
            ],
        )

    terminal.run(
        lambda: DataSourceDefinition(source=data).show(rows=rows, index=index, letters=letters),
        as_json=as_json,
        render=render,
    )


@source.command("values")
@click.argument("data", type=SAVED)
@click.argument("column")
@MATCHING
@LIMIT
@AS_JSON
def source_values(data: Path, column: str, matching: str | None, limit: int, as_json: bool) -> None:
    """Show the distinct values of COLUMN, and how many cells contain each, the most common first. Prints cells of the
    data.

    DATA is a saved data source, and COLUMN is a column's name.
    """

    def call() -> Values:
        counts, blank = column_terms(data, column)
        kept = {value: count for value, count in counts.items() if holds(matching, value)}
        common = sorted(kept.items(), key=lambda pair: -pair[1])[:limit]
        return Values(
            column=column,
            distinct=len(counts),
            blank=blank,
            matching=None if matching is None else len(kept),
            values=[ValueCount(value=value, count=count) for value, count in common],
        )

    def render(found: Values) -> str:
        shown = terminal.table(["Cells", "Value"], [[v.count, v.value] for v in found.values])
        asked = "" if found.matching is None else f", {found.matching} matching"
        left = terminal.left(found.distinct if found.matching is None else found.matching, len(found.values))
        return f"{found.column}: {found.distinct} distinct{asked}, {found.blank} empty.\n{shown}{left}"

    terminal.run(call, as_json=as_json, render=render)


def column_terms(data: Path, column: str) -> tuple[dict[str, int], int]:
    """Each distinct value of a saved data source's column with how many cells hold it, and how many are empty.

    Raises:
      ValueError: For a column the data source does not have.
    """
    definition = DataSourceDefinition(source=data)
    if column not in [c.name for c in definition.get.columns]:
        raise ValueError(f"`{definition.get.name}` has no column `{column}`. Correct the name. [whyqd:columns-absent]")
    columns = SchemaDefinition()
    columns.derive_model(data=definition.get)
    table = definition.get_data()
    return columns.fields.source_terms(name=column, terms=table), table[column].null_count()


@source.command("diagnose")
@click.argument("file", type=SAVED)
@click.option(
    "--propose",
    is_flag=True,
    help=(
        "Also propose settings that would correct an error, and the command that would correct a column of swapped "
        "dates, where SCHEMA is the source schema. None is applied."
    ),
)
@click.option("--preview", is_flag=True, help="Also show the file's first and last rows. Prints cells of the data.")
@dialect_options
@AS_JSON
def source_diagnose(
    file: Path, propose: bool, preview: bool, sheet: str | None, mimetype: str | None, as_json: bool, **given: Any
) -> None:
    """Report every error and warning found in opening FILE, and save nothing.

    An error means that the file cannot be read as it is written, or that something was lost in reading it. A warning
    describes values that may be wrong in the file itself, to check with its publisher. A fact describes something the
    file contains, for a crosswalk to act on. Prints cells of the data where a report needs
    them: the first number or date in a column that a spreadsheet shows differently from how it is stored, and, with
    `--propose`, the evidence for a setting.
    """

    def call() -> list[ReportModel]:
        reports = DataSourceDefinition().diagnose(
            source=file,
            mimetype=named_format(file, mimetype),
            dialect=declared(given, sheet=sheet) or None,
            propose=propose,
        )
        if not preview:
            for report in reports:
                report.preview = None
        return reports

    def render(reports: list[ReportModel]) -> str:
        return "\n\n".join(report_text(report) for report in reports)

    terminal.run(call, as_json=as_json, render=render)


def report_text(report: ReportModel) -> str:
    """A report for a person: the settings declared or settled, each finding, and each proposal."""
    size = f"{report.height} {report.place}s, {report.width} columns"
    lines = [f"{report.sheet or Path(report.path).name}: {size}"]
    lines += [f"  {s.name} {s.value} ({s.source})" for s in report.settings if s.source != "default"]
    lines += terminal.findings(report.findings) or [NOTHING]
    lines += [
        policy_proposed(p) if p.field else f"Proposed: `{typed(p.setting, p.value)}`. {p.evidence}"
        for p in report.proposals
    ]
    return "\n".join([*lines, *([report.preview] if report.preview else [])])


@source.command("validate")
@click.argument("data", type=SAVED)
@AS_JSON
def source_validate(data: Path, as_json: bool) -> None:
    """Validate that the file DATA references is the one it was derived from, by its checksum.

    If the file differs, the command fails with exit code 4. If it was saved again with no cell changed, it is valid,
    with a warning.
    """

    def call() -> ValidatedSource:
        definition = DataSourceDefinition(source=data)
        definition.validate()
        return ValidatedSource(validated=definition.get.name)

    terminal.run(call, as_json=as_json, render=lambda found: f"`{found.validated}` is the file recorded.")
