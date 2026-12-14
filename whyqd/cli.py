# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd` command line: each command calls the library on definitions kept in files, and nothing else is kept
between commands.

A command prints what it did as text for a person or, with `--json`, as JSON for a program. Cells of the data are printed
only by a command that says so in its help.
"""

from __future__ import annotations
import json
import warnings
from collections.abc import Callable
from enum import IntEnum
from pathlib import Path
from typing import Any, ClassVar, NoReturn, get_args

import click
from pydantic import BaseModel, Field, ValidationError

from whyqd.config.patterns import PythonPatterns
from whyqd.config.settings import settings
from whyqd.core import DataSourceDefinition, SchemaDefinition
from whyqd.core.crosswalk import CrosswalkDefinition
from whyqd.core.transform import ConformanceError, TransformDefinition
from whyqd.crud import CRUDAction
from whyqd.dtypes import FieldType, FindingKind, MimeType, SerialDate
from whyqd.models import (
    ActionEntryModel,
    ActionScriptModel,
    ConstraintsModel,
    CrosswalkModel,
    CrosswalkReportModel,
    DataSourceModel,
    DialectModel,
    FieldModel,
    FindingModel,
    LayoutModel,
    NumberFormatModel,
    PolicyModel,
    PreviewModel,
    ReportModel,
    RulesModel,
    ShownModel,
)
from whyqd.parsers.script import ScriptParser


class Exit(IntEnum):
    """How a command ends, as its exit code. Warnings, and findings a command was asked to report, end `DONE`."""

    DONE = 0  # The command did what it was asked
    REFUSED = 1  # The data, a definition, or a step was refused
    USAGE = 2  # The command itself was wrong, as Click reports it
    MISSING = 3  # An extra or an extension is not installed
    UNPROVED = 4  # The file is not the one recorded


class FieldFaults(BaseModel):
    """Why one field halted a transform, without what its cells hold."""

    field: str = Field(..., description="The schema field.")
    codes: list[str] = Field(..., description="Each fault's code, naming its documentation page.")
    cells: int = Field(0, description="How many cells are at fault.")
    first: int | None = Field(None, description="The first row at fault, as the file numbers it, from 1.")

    @classmethod
    def of(cls, report: ReportModel) -> list[FieldFaults]:
        """A report's faults, a field at a time."""
        faults: dict[str, list[FindingModel]] = {}
        for finding in report.findings:
            if finding.kind == FindingKind.FAULT.value:
                faults.setdefault(finding.field or "", []).append(finding)
        return [
            cls(
                field=field,
                codes=sorted({f.code for f in found}),
                cells=sum(f.count or 0 for f in found),
                first=min((row for f in found for row in f.fileRows), default=None),
            )
            for field, found in faults.items()
        ]

    def line(self, *, place: str) -> str:
        """The field's faults on a line."""
        where = "" if self.first is None else f", first at {place} {self.first}"
        return f"`{self.field}`: {self.cells} cells{where} ({', '.join(self.codes)})"


class Refusal(BaseModel):
    """Why a command was refused, and how it ended."""

    exit: int = Field(..., description="The exit code.")
    kind: str = Field(..., description="The exit code's name, such as `refused`.")
    code: str | None = Field(None, description="The message's code, stable across releases, where it has one.")
    message: str = Field(..., description="What was refused, and what to do.")
    fields: list[FieldFaults] | None = Field(None, description="For a transform that halted, where, a field at a time.")


class Refused(BaseModel):
    """What a command prints with `--json` when it is refused, in place of its result."""

    error: Refusal


class Derived(BaseModel):
    """What can be addressed in a file, and the data sources saved from it."""

    layouts: list[LayoutModel] = Field(..., description="Each sheet's layout, or the file's one.")
    written: list[str] = Field([], description="Each file written.")


class Written(BaseModel):
    """A definition a command wrote, and how many fields it holds."""

    written: str = Field(..., description="The file written.")
    fields: int = Field(..., description="How many fields the schema has.")


class ValueCount(BaseModel):
    """One of a column's values, and how many cells hold it."""

    value: str
    count: int


class Values(BaseModel):
    """A column's distinct values, the commonest first."""

    column: str = Field(..., description="The column's name.")
    distinct: int = Field(..., description="How many distinct values it holds.")
    blank: int = Field(..., description="How many of its cells are empty.")
    values: list[ValueCount] = Field(..., description="The values shown, up to the limit asked for.")


class Shown(BaseModel):
    """A field of a schema, its categories counted and, only where asked for, named."""

    field: FieldModel = Field(..., description="The field, without its categories unless they were asked for.")
    categories: int = Field(0, description="How many categories the field has.")


class Proved(BaseModel):
    """A data source whose file is the one it was derived from."""

    proved: str = Field(..., description="The data source's name.")


class Terminal:
    """What every command shares: how it runs a step, prints the result, and reports a refusal."""

    # The refusals saying a file, or a record of it, is not what was recorded
    UNPROVED: ClassVar[frozenset[str]] = frozenset(
        {"source-changed", "checksum-none", "output-changed", "output-unreproduced", "references-unrecorded"}
    )
    # A run's warning that it found something to check, which a command says in its result or does not ask about
    CHECKS: ClassVar[str] = r".*\[whyqd:transform-warned\]$"

    def run(self, step: Callable[[], Any], *, as_json: bool, render: Callable[[Any], str]) -> None:
        """Call a step, and print what it returns or why it was refused. A warning of whyqd's, which its code marks,
        goes to standard error, so standard output holds the result alone; one of a library whyqd uses is left out,
        as nobody at a shell can act on it.

        Parameters:
          step: The call.
          as_json: Whether to print JSON rather than text.
          render: The result as text.
        """
        refused = None
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                result = step()
            except (ValueError, TypeError, OSError, ImportError) as error:
                refused = error
        for warning in caught:
            if PythonPatterns.MESSAGE.match(str(warning.message)):
                click.echo(f"Warning: {warning.message}", err=True)
        if refused is not None:
            self.refuse(refused, as_json=as_json)
        click.echo(self.json(result) if as_json else render(result))

    def refuse(self, error: Exception, *, as_json: bool) -> NoReturn:
        """Print why a step was refused, as text on standard error or as JSON on standard output, and exit."""
        message = self.message(error)
        coded = PythonPatterns.MESSAGE.match(message)
        text, code = coded.groups() if coded else (message, None)
        ends = Exit.REFUSED
        if isinstance(error, ImportError):
            ends = Exit.MISSING
        elif code in self.UNPROVED:
            ends = Exit.UNPROVED
        report = error.report if isinstance(error, ConformanceError) else None
        fields = FieldFaults.of(report) if report else []
        if as_json:
            refusal = Refusal(exit=ends.value, kind=ends.name.lower(), code=code, message=text, fields=fields or None)
            click.echo(self.json(Refused(error=refusal)))
        else:
            click.echo(f"Error: {message}", err=True)
            for field in fields:
                click.echo(f"  {field.line(place=report.place)}", err=True)
            if fields:
                click.echo("`whyqd transform diagnose` shows each, with what its cells hold.", err=True)
        click.get_current_context().exit(ends.value)

    def message(self, error: Exception) -> str:
        """An error's message in whyqd's own words: a model's refusal without the lines Pydantic writes around it, and
        a missing file's without its number."""
        if isinstance(error, ValidationError):
            found = error.errors()[0]
            if found["type"] == "value_error":
                return str(found["ctx"]["error"])
            return f"`{'.'.join(str(part) for part in found['loc'])}`: {found['msg']}"
        if isinstance(error, FileNotFoundError) and error.filename:
            return f"No file at `{error.filename}`. [whyqd:source-missing]"
        return str(error)

    def json(self, result: Any) -> str:
        """A result as JSON, each model by its own names, what it does not hold left out."""
        return json.dumps(self.plain(result), indent=2, ensure_ascii=False)

    def plain(self, result: Any) -> Any:
        """A result as plain JSON values."""
        if isinstance(result, BaseModel):
            return result.model_dump(mode="json", by_alias=True, exclude_none=True)
        return [self.plain(item) for item in result] if isinstance(result, list) else result

    def table(self, head: list[str], rows: list[list[Any]]) -> str:
        """Rows under a heading, each column as wide as its widest cell, a cell cut to a report's width and its line
        breaks shown as `\\n`."""
        width = settings.REPORT_CELL_WIDTH
        cells = [[str("" if c is None else c).replace("\r", "\\r").replace("\n", "\\n") for c in row] for row in rows]
        cells = [head, *([c if len(c) <= width else f"{c[: width - 1]}…" for c in row] for row in cells)]
        widths = [max(len(row[i]) for row in cells) for i in range(len(head))]
        return "\n".join("  ".join(c.ljust(w) for c, w in zip(row, widths, strict=True)).rstrip() for row in cells)

    def output(self, path: Path, *, replace: bool) -> Path:
        """Where to write, refused where a file is already there and is not to be replaced.

        Raises:
          ValueError: Naming the file.
        """
        if path.exists() and not replace:
            raise ValueError(
                f"`{path}` is already there. Name another `--output`, or add `--replace`. [whyqd:output-exists]"
            )
        return path


terminal = Terminal()
AS_JSON = click.option("--json", "as_json", is_flag=True, help="Print the result as JSON, for a program to read.")
REPLACE = click.option("--replace", is_flag=True, help="Write over a file already there.")
OUTPUT = click.option(
    "--output", type=click.Path(dir_okay=False, path_type=Path), help="The file to write, exactly as named."
)
SAVED = click.Path(exists=True, dir_okay=False, path_type=Path)
FORMATS = sorted(m.name.lower() for m in MimeType)
LIST_HELP = " Give the option once for each."
# The dialect's settings a person declares: what settled an encoding is whyqd's to record
DIALECT = {name: field for name, field in DialectModel.model_fields.items() if name not in ("sheet", "encodingStep")}


def kebab(name: str) -> str:
    """A setting's name as an option writes it: `skipRows` is `skip-rows`."""
    return PythonPatterns.CAMEL_BREAK.sub("-", name).lower()


def whole_numbers(context: click.Context, option: click.Parameter, value: str | None) -> list | None:
    """An option's numbers, written joined by commas."""
    if value is None:
        return None
    try:
        return [json.loads(part) for part in value.split(",")]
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
        elif name in ("rowsPerRecord", "columns"):
            kind |= {"callback": whole_numbers, "metavar": "NUMBERS"}
        elif choices := [c for a in get_args(field.annotation) for c in get_args(a)]:
            kind["type"] = click.Choice(choices)
        command = click.option(option, name, **kind)(command)
    command = click.option(
        "--format", "mimetype", type=click.Choice(FORMATS), help="The file's format, where its name does not say it."
    )(command)
    return click.option("--sheet", help="The sheet to read, in a workbook of several.")(command)


def declared(given: dict[str, Any], *, sheet: str | None = None) -> dict[str, Any]:
    """The dialect a command's options declare, what was not given left to its default."""
    dialect = {name: value for name, value in given.items() if value is not None}
    if dialect.get("trim") == "both":
        dialect["trim"] = True
    return dialect | ({"sheet": sheet} if sheet else {})


def named_format(path: Path, mimetype: str | None) -> str:
    """A file's format: the one given, or the one its name ends in.

    Raises:
      ValueError: For a name ending in none whyqd reads.
    """
    named = mimetype or path.suffix.removeprefix(".").lower()
    if named not in FORMATS:
        raise ValueError(
            f"`{path.name}` does not end in a format whyqd reads. Name one with `--format`: {', '.join(FORMATS)}. "
            "[whyqd:format-unknown]"
        )
    return named


def layouts_text(layouts: list[LayoutModel]) -> str:
    """Each layout on a line: the sheet, its header, its rows as the file numbers them and as a step does, and its
    columns."""
    place = layouts[0].place
    rows = [
        [
            layout.sheet or layout.name,
            "none"
            if layout.header is None
            else f"{place} {layout.header.first}"
            if layout.header.first == layout.header.last
            else f"{place}s {layout.header}",
            layout.rows or "none",
            layout.keys or "none",
            f"{layout.letters} ({len(layout.columns)})" if layout.letters else "none",
        ]
        for layout in layouts
    ]
    return terminal.table(
        ["Sheet" if layouts[0].sheet else "File", "Header", f"{place}s".capitalize(), "Keys", "Columns"], rows
    )


@click.group()
@click.version_option(package_name="whyqd")
def whyqd() -> None:
    """Move tabular data into a schema, deterministically and verifiably.

    The steps, in order: `source derive` reads a file and says what can be addressed in it; `schema derive` makes the
    schema of what it holds, whose fields `schema field` declares; `crosswalk new` joins it to a destination schema,
    and `crosswalk add` writes the steps between them; `transform run` builds the output, and `transform validate`
    proves it.

    Every definition is a file a command names, so the same commands give the same result. Keep the data open in another
    application as you work: `source derive` gives each sheet's rows and columns as that application numbers them, for
    comparing the two.
    """


@whyqd.group()
def source() -> None:
    """Read a file, say what can be addressed in it, and prove it has not changed."""


@source.command("derive")
@click.argument("file", type=SAVED)
@click.option("--all-sheets", is_flag=True, help="Save a data source for every sheet, each read by the defaults.")
@click.option("--name", "names", multiple=True, help="A column's name, in place of the header's." + LIST_HELP)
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
    """Read FILE, say what can be addressed in it, and save its data source.

    For each sheet it prints the header, the rows as the file numbers them, the same rows as a crosswalk step numbers
    them (the keys), and the columns by their letters. Compare them with the file open in another application, and
    declare what differs, such as `--skip-rows 3`.

    A workbook of several sheets needs `--sheet` or `--all-sheets`; without either its sheets are listed and nothing is
    saved. The data source is written beside where the command runs, as FILE's name ending in `.data`, unless
    `--output` names it.
    """
    dialect = declared(given)
    if all_sheets and (sheet or dialect or names or output):
        raise click.UsageError("`--all-sheets` takes no setting, name, or output: derive a sheet alone to give one.")
    several: list[LayoutModel] = []

    def step() -> Derived:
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
        layouts = definition.layout()
        if len(models) > 1 and not all_sheets:
            several.extend(layouts)
            definition.one()
        paths = [
            output or Path(f"{file.stem}{f'-{layout.sheet}' if all_sheets and layout.sheet else ''}.data")
            for layout in layouts
        ]
        for path in paths:
            terminal.output(path, replace=replace)
        for model, path in zip(models, paths, strict=True):
            DataSourceDefinition(source=model).save(path=path)
        return Derived(layouts=layouts, written=[str(path) for path in paths])

    def render(result: Derived) -> str:
        return "\n".join([layouts_text(result.layouts), *(f"Wrote {path}." for path in result.written)])

    try:
        terminal.run(step, as_json=as_json, render=render)
    finally:
        if several and not as_json:
            click.echo(layouts_text(several))


@source.command("show")
@click.argument("data", type=SAVED)
@click.option("--rows", help="Rows as the file numbers them, from 1, such as `5:8,12`.")
@click.option("--keys", help="Rows as a crosswalk step numbers them, from 0 after the header, such as `3:6`.")
@click.option("--columns", "letters", help="Columns by their letters, such as `A:D`; every one if not given.")
@AS_JSON
def source_show(data: Path, rows: str | None, keys: str | None, letters: str | None, as_json: bool) -> None:
    """Show rows of DATA, a saved data source, each with both its numbers. Prints cells of the data.

    Name the rows by `--rows` or by `--keys`, never both: a spreadsheet counts a file's rows, and so does `--rows`; a
    program that reads the header apart counts from 0 after it, and so does `--keys`.
    """

    def render(shown: ShownModel) -> str:
        head = [
            str(shown.place).capitalize(),
            "Key",
            *(f"{a} {b}" for a, b in zip(shown.letters, shown.columns, strict=True)),
        ]
        return terminal.table(
            head,
            [
                [row.rows.first if row.rows.first == row.rows.last else row.rows, row.key, *row.cells]
                for row in shown.rows
            ],
        )

    terminal.run(
        lambda: DataSourceDefinition(source=data).show(rows=rows, keys=keys, letters=letters),
        as_json=as_json,
        render=render,
    )


@source.command("values")
@click.argument("data", type=SAVED)
@click.argument("column")
@click.option(
    "--limit", type=click.IntRange(min=1), default=settings.REPORT_PLACES, show_default=True, help="The most to show."
)
@AS_JSON
def source_values(data: Path, column: str, limit: int, as_json: bool) -> None:
    """Show the distinct values of COLUMN, with how many cells hold each, the commonest first. Prints cells of the data.

    DATA is a saved data source, and COLUMN a column's name.
    """

    def step() -> Values:
        definition = DataSourceDefinition(source=data)
        if column not in [c.name for c in definition.get.columns]:
            raise ValueError(
                f"`{definition.get.name}` has no column `{column}`. Correct the name. [whyqd:columns-absent]"
            )
        fields = SchemaDefinition()
        fields.derive_model(data=definition.get)
        table = definition.get_data()
        counts = fields.fields.labels(name=column, terms=table)
        common = sorted(counts.items(), key=lambda pair: -pair[1])[:limit]
        return Values(
            column=column,
            distinct=len(counts),
            blank=table[column].null_count(),
            values=[ValueCount(value=value, count=count) for value, count in common],
        )

    def render(found: Values) -> str:
        shown = terminal.table(["Cells", "Value"], [[v.count, v.value] for v in found.values])
        left = found.distinct - len(found.values)
        more = f"\n{left} more not shown: raise `--limit` to see them." if left else ""
        return f"{found.column}: {found.distinct} distinct, {found.blank} empty.\n{shown}{more}"

    terminal.run(step, as_json=as_json, render=render)


@source.command("diagnose")
@click.argument("file", type=SAVED)
@click.option("--propose", is_flag=True, help="Also propose settings that would read past a fault; none is applied.")
@click.option("--preview", is_flag=True, help="Also show the file's first and last rows. Prints cells of the data.")
@dialect_options
@AS_JSON
def source_diagnose(
    file: Path, propose: bool, preview: bool, sheet: str | None, mimetype: str | None, as_json: bool, **given: Any
) -> None:
    """Report how FILE reads, and what was found there, saving nothing.

    A fault is a file that cannot be read as written, or was read with a loss; a fact is something the file holds, for
    the crosswalk to act on. Prints cells of the data where it must: the first number or date of a column a
    spreadsheet shows otherwise than it stores, and, with `--propose`, the evidence for a setting.
    """

    def step() -> list[ReportModel]:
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

    terminal.run(step, as_json=as_json, render=render)


def report_text(report: ReportModel) -> str:
    """A report for a person: the settings declared or settled, each finding, and each proposal."""
    size = f"{report.height} {report.place}s, {report.width} columns"
    lines = [f"{report.sheet or Path(report.path).name}: {size}"]
    lines += [f"  {s.name} {s.value} ({s.source})" for s in report.settings if s.source != "default"]
    lines += [f"{f.kind.capitalize()}: {f}" for f in report.findings] or ["Nothing found."]
    lines += [f"Proposed: {p.setting} {p.value}. {p.evidence}" for p in report.proposals]
    return "\n".join([*lines, *([report.preview] if report.preview else [])])


@source.command("validate")
@click.argument("data", type=SAVED)
@AS_JSON
def source_validate(data: Path, as_json: bool) -> None:
    """Prove that the file DATA names is the one it was derived from, by its checksum.

    A file that differs ends with exit code 4. One saved again with no cell changed is proved, with a warning.
    """

    def step() -> Proved:
        definition = DataSourceDefinition(source=data)
        definition.validate()
        return Proved(proved=definition.get.name)

    terminal.run(step, as_json=as_json, render=lambda found: f"`{found.proved}` is the file recorded.")


@whyqd.group()
def schema() -> None:
    """Describe the fields data has or must have, and how each reads."""


@schema.command("derive")
@click.argument("data", type=SAVED)
@click.option("--name", help="The schema's name; its file's if not given.")
@OUTPUT
@REPLACE
@AS_JSON
def schema_derive(data: Path, name: str | None, output: Path | None, replace: bool, as_json: bool) -> None:
    """Make the schema of DATA, a saved data source: a field for each column, each text until declared otherwise.

    It is written as DATA's name ending in `.schema`, unless `--output` names it.
    """

    def step() -> Written:
        path = terminal.output(output or Path(f"{data.stem}.schema"), replace=replace)
        definition = SchemaDefinition()
        definition.set(schema={"name": name or path.stem})
        definition.derive_model(data=DataSourceDefinition(source=data).get)
        definition.save(path=path)
        return Written(written=str(path), fields=len(definition.fields.get_all()))

    terminal.run(step, as_json=as_json, render=lambda made: f"{made.fields} fields, each text.\nWrote {made.written}.")


NAMED = click.option(
    "--categories",
    "named",
    is_flag=True,
    help="Also name each category. Those taken from a source are cells of its data.",
)


def shown_field(field: FieldModel, *, named: bool) -> Shown:
    """A field as a command shows it, its categories left out unless they are to be named."""
    count = len(field.constraints.category) if field.constraints and field.constraints.category else 0
    if count and not named:
        field = field.model_copy(update={"constraints": field.constraints.model_copy(update={"category": None})})
    return Shown(field=field, categories=count)


@schema.command("set")
@click.argument("file", type=SAVED)
@click.option("--title", help="A name for people to read.")
@click.option("--description", help="What the schema describes.")
@click.option(
    "--missing-value",
    "missing",
    multiple=True,
    help="Text that stands for no value, such as `..`, in place of any declared before." + LIST_HELP,
)
@AS_JSON
def schema_set(file: Path, title: str | None, description: str | None, missing: tuple[str, ...], as_json: bool) -> None:
    """Change what FILE, a saved schema, declares of the whole table: its title, description, and missing values."""
    change = {"title": title, "description": description, "missingValues": list(missing) or None}
    change = {key: value for key, value in change.items() if value is not None}
    if not change:
        raise click.UsageError("Give something to change; `schema show` lists the schema.")

    def step() -> Written:
        definition = SchemaDefinition(source=file)
        for key, value in change.items():
            setattr(definition.get, key, value)
        definition.save(path=file)
        return Written(written=str(file), fields=len(definition.fields.get_all()))

    terminal.run(step, as_json=as_json, render=lambda made: f"Wrote {made.written}.")


@schema.command("show")
@click.argument("file", type=SAVED)
@NAMED
@AS_JSON
def schema_show(file: Path, named: bool, as_json: bool) -> None:
    """List the fields of FILE, a saved schema: each one's type, whether it is required, its categories, and how it reads."""

    def render(fields: list[Shown]) -> str:
        rows = [
            [
                shown.field.name,
                shown.field.dtype,
                "yes" if shown.field.constraints and shown.field.constraints.required else "",
                ", ".join(str(c.name) for c in shown.field.constraints.category)
                if named and shown.categories
                else shown.categories or "",
                policy_text(shown.field),
            ]
            for shown in fields
        ]
        return terminal.table(["Field", "Type", "Required", "Categories", "Reads by"], rows)

    def step() -> list[Shown]:
        return [shown_field(field, named=named) for field in SchemaDefinition(source=file).fields.get_all()]

    terminal.run(step, as_json=as_json, render=render)


def policy_text(field: FieldModel) -> str:
    """A field's policy as it is saved, on one line, or nothing."""
    if not field.policy:
        return ""
    return json.dumps(field.policy.model_dump(mode="json", by_alias=True, exclude_unset=True), ensure_ascii=False)


# A rule's option where its own name would mislead beside the others: a field's `currency` is a code, such as `GBP`, and a
# rule's is a mark in the text, such as `£`
RULES = {
    "currency": "currency-mark",
    "marks": "mark",
    "alternateFormats": "alternate-format",
}
# The rules an option gives; those holding lists of names, or a pattern for each kind of cell, are given by `--policy`
RULED = [name for name in RulesModel.model_fields if name not in ("monthNames", "dayPeriods", "cellFormats")]
NUMBERED = {"decimalChar": "decimal-char", "groupChar": "group-char", "pattern": "number-pattern"}
# What a policy option's value is passed under, before its part's name, so no part meets an option of the field's own
RULE, NUMBER = "rule_", "number_"


def policy_options(command: Callable) -> Callable:
    """Give a command an option for each part of a field's policy, named and described by its model."""
    for name in reversed(RULED):
        field = RulesModel.model_fields[name]
        option, kind = f"--{RULES.get(name, kebab(name))}", {"help": field.description}
        if field.annotation == list[str]:
            kind |= {"multiple": True, "help": field.description + LIST_HELP}
        elif name in ("exponent", "nonFinite"):
            option, kind["default"] = f"{option}/--no-{kebab(name)}", None
        elif name == "yearStart":
            kind["type"] = int
        elif name == "serial":
            kind["type"] = click.Choice([s.value for s in SerialDate])
        command = click.option(option, f"{RULE}{name}", **kind)(command)
    for name, option in reversed(NUMBERED.items()):
        command = click.option(f"--{option}", f"{NUMBER}{name}", help=NumberFormatModel.model_fields[name].description)(
            command
        )
    return command


@schema.command("field")
@click.argument("file", type=SAVED)
@click.argument("name")
@click.option(
    "--type",
    "dtype",
    metavar="TYPE",
    help=f"The field's type: {', '.join(t.value for t in FieldType)}; or an extension's, named `ext_…`.",
)
@click.option("--title", help="A name for people to read.")
@click.option("--description", help="What the field holds.")
@click.option("--currency", help=FieldModel.model_fields["currency"].description)
@click.option("--required/--not-required", default=None, help=ConstraintsModel.model_fields["required"].description)
@click.option(
    "--format",
    "pattern",
    help="How the text is written: a date's pattern, such as `dd/MM/yyyy`, or a boolean's pair, such as `Y|N`.",
)
@click.option("--base", help=PolicyModel.model_fields["base"].description)
@policy_options
@click.option(
    "--policy",
    type=click.File("r", encoding=settings.FILE_ENCODING),
    help="A JSON file holding the whole of how the field reads, in place of what it had; any other option here is "
    "added to it.",
)
@click.option("--clear-policy", is_flag=True, help="Forget how the field read, before any other option is applied.")
@click.option(
    "--categories-from",
    type=SAVED,
    help="Take the field's categories from its column in this saved data source, without printing them.",
)
@click.option("--categories-as-boolean", is_flag=True, help="Give the field the categories `True` and `False`.")
@NAMED
@AS_JSON
def schema_field(
    file: Path,
    name: str,
    dtype: str | None,
    title: str | None,
    description: str | None,
    currency: str | None,
    required: bool | None,
    pattern: str | None,
    base: str | None,
    policy: Any,
    clear_policy: bool,
    categories_from: Path | None,
    categories_as_boolean: bool,
    named: bool,
    as_json: bool,
    **given: Any,
) -> None:
    """Show the field NAME of FILE, a saved schema, or change it by the options given.

    Only what an option gives is changed, and the schema is checked whole before it is saved, so a change refused
    leaves FILE as it was.

    A field reads as text until `--type` says otherwise. How its text is written is then declared: a date's pattern by
    `--format`, a number's marks by `--decimal-char` and `--group-char`, and anything else a cell may hold by the other
    options.
    """
    rules = {key.removeprefix(RULE): value for key, value in given.items() if key.startswith(RULE)}
    rules = {key: list(v) if isinstance(v, tuple) else v for key, v in rules.items() if v not in (None, ())}
    number = {key.removeprefix(NUMBER): v for key, v in given.items() if key.startswith(NUMBER) and v is not None}
    if number and pattern:
        raise click.UsageError("`--format` is for a date or a boolean, and `--decimal-char` and its kin for a number.")
    if categories_from and categories_as_boolean:
        raise click.UsageError("Give `--categories-from` or `--categories-as-boolean`, not both.")
    plain = {"type": dtype, "title": title, "description": description, "currency": currency}
    plain = {key: value for key, value in plain.items() if value is not None}
    changed = bool(plain or rules or number or pattern or base or policy or clear_policy or required is not None)

    def step() -> Shown:
        definition = SchemaDefinition(source=file)
        field = definition.fields.found(name=name)
        change: dict[str, Any] = {"name": name, "type": field.dtype, **plain}
        if policy or clear_policy or rules or number or pattern or base:
            held = json.load(policy) if policy else {}
            if not (policy or clear_policy) and field.policy:
                held = field.policy.model_dump(mode="json", by_alias=True, exclude_unset=True)
            if number:
                was = held.get("format")
                held["format"] = (was if isinstance(was, dict) else {}) | number
            elif pattern:
                held["format"] = pattern
            if base:
                held["base"] = base
            if rules:
                held["rules"] = (held.get("rules") or {}) | rules
            change["policy"] = held or None
        if required is not None:
            constraints = field.constraints or ConstraintsModel()
            change["constraints"] = constraints.model_copy(update={"required": required})
        if changed:
            definition.fields.update(term=change)
        if categories_from:
            definition.fields.set_categories(name=name, terms=DataSourceDefinition(source=categories_from).get_data())
        elif categories_as_boolean:
            definition.fields.set_categories(name=name, as_bool=True)
        if changed or categories_from or categories_as_boolean:
            definition.save(path=file)
        return shown_field(definition.fields.found(name=name), named=named)

    terminal.run(step, as_json=as_json, render=lambda shown: field_text(shown, named=named))


def field_text(shown: Shown, *, named: bool) -> str:
    """A field for a person: what it declares, a line each, and its categories, counted or named."""
    field, limits = shown.field, shown.field.constraints
    categories = ", ".join(str(c.name) for c in limits.category) if named and shown.categories else shown.categories
    lines = [
        ("type", field.dtype),
        ("title", field.title),
        ("description", field.description),
        ("currency", field.currency),
        ("required", "yes" if limits and limits.required else None),
        ("categories", categories or None),
        ("reads by", policy_text(field) or None),
    ]
    return "\n".join([field.name, *(f"  {name}: {value}" for name, value in lines if value is not None)])


class StepLine(BaseModel):
    """A step as it is given: its script, and the rows or columns it reads where they are named apart from it."""

    script: str
    rows: str | None = None
    keys: str | None = None
    columns: str | None = None

    @classmethod
    def read(cls, line: str) -> StepLine:
        """A step from a line of a file, its options after it as on the command line."""
        given = {}
        while found := PythonPatterns.STEP_OPTION.search(line):
            given[found.group(1)] = found.group(2)
            line = line[: found.start()]
        return cls(script=line.strip(), **given)

    def written(self, *, source: DataSourceDefinition | None) -> str:
        """The whole script, its rows as row keys and its columns by name.

        Raises:
          ValueError: For more than one of them, for rows or columns with no data source to find them in, or for any it
            does not have.
        """
        given = [name for name in ("rows", "keys", "columns") if getattr(self, name) is not None]
        if not given:
            return self.script
        if len(given) > 1:
            raise ValueError("Name what a step reads once: by `--rows`, `--keys`, or `--columns`. [whyqd:step-reads]")
        parser = ScriptParser()
        if self.keys is not None:
            # It loads Polars, which a command that only reads definitions does without
            from whyqd.sources.address import AddressParser

            spans = AddressParser().spans(text=self.keys)
            return parser.sourced(script=self.script, rows=[key for a, b in spans for key in range(a, b + 1)])
        if source is None:
            raise ValueError(
                f"`--{given[0]}` names what a file holds, so name its data source in `--data`. [whyqd:step-reads]"
            )
        if self.rows is not None:
            return parser.sourced(script=self.script, rows=source.row_keys(rows=self.rows))
        return parser.sourced(script=self.script, names=source.column_names(letters=self.columns))


class Step(BaseModel):
    """One step of a crosswalk, by its place."""

    step: int = Field(..., description="Its place among the crosswalk's steps, from 0, as a message names it.")
    script: str = Field(..., description="Its script.")
    reason: str | None = Field(None, description="Why it holds, where that was given.")


class Steps(BaseModel):
    """A crosswalk's steps, in the order they run."""

    crosswalk: str = Field(..., description="The crosswalk's name.")
    steps: list[Step] = Field(..., description="The steps a command lists or added.")


class Sound(BaseModel):
    """A crosswalk with no fault."""

    sound: str = Field(..., description="The crosswalk's name.")
    steps: int = Field(..., description="How many steps it has.")


def listed_steps(model: CrosswalkModel, *, only: list[ActionScriptModel] | None = None) -> Steps:
    """A crosswalk's steps, or those of them in `only`, each by its place."""
    chosen = None if only is None else {step.uuid for step in only}
    return Steps(
        crosswalk=model.name,
        steps=[
            Step(step=place, script=step.script, reason=step.reason.comment if step.reason else None)
            for place, step in enumerate(model.actions)
            if chosen is None or step.uuid in chosen
        ],
    )


def steps_text(found: Steps) -> str:
    """Steps for a person, a line each, a long one whole, since a step is corrected from what it says."""
    if not found.steps:
        return f"`{found.crosswalk}` has no steps."
    return "\n".join(f"{s.step}  {s.script}{f'  # {s.reason}' if s.reason else ''}" for s in found.steps)


DATA = click.option(
    "--data", type=SAVED, help="The saved data source the crosswalk runs on, to check its rows, and to find them by."
)


@whyqd.group()
def crosswalk() -> None:
    """Write the steps that take a source schema's fields to a destination schema's."""


@crosswalk.command("new")
@click.option("--source", "origin", type=SAVED, required=True, help="The source schema, a saved file.")
@click.option("--destination", type=SAVED, required=True, help="The destination schema, a saved file.")
@click.option("--name", help="The crosswalk's name; its file's if not given.")
@click.option(
    "--output",
    type=click.Path(dir_okay=False, path_type=Path),
    required=True,
    help="The file to write, exactly as named.",
)
@REPLACE
@AS_JSON
def crosswalk_new(
    origin: Path, destination: Path, name: str | None, output: Path, replace: bool, as_json: bool
) -> None:
    """Start a crosswalk, with no steps, from a source schema to a destination schema.

    The crosswalk holds a copy of both, so a schema changed afterwards is given to it again by `crosswalk set`.
    """

    def step() -> Steps:
        path = terminal.output(output, replace=replace)
        definition = CrosswalkDefinition()
        definition.set(crosswalk={"name": name or path.stem}, schema_source=origin, schema_destination=destination)
        definition.save(path=path)
        return listed_steps(definition.get)

    terminal.run(step, as_json=as_json, render=lambda made: f"Wrote {output}, with no steps.")


@crosswalk.command("set")
@click.argument("file", type=SAVED)
@click.option("--source", "origin", type=SAVED, help="The source schema, a saved file.")
@click.option("--destination", type=SAVED, help="The destination schema, a saved file.")
@AS_JSON
def crosswalk_set(file: Path, origin: Path | None, destination: Path | None, as_json: bool) -> None:
    """Give the crosswalk FILE a schema again, after the schema's own file has changed, and keep its steps.

    The crosswalk holds a copy of each schema. Its steps are read against the new one, and a step that no longer fits
    is refused, leaving FILE as it was.
    """
    if not (origin or destination):
        raise click.UsageError("Give `--source`, `--destination`, or both.")

    def step() -> Steps:
        # A schema given is laid over the copy held, which would keep what the new one leaves out
        held = saved_crosswalk(file)
        if origin:
            held.schemaSource = None
        if destination:
            held.schemaDestination = None
        definition = CrosswalkDefinition()
        definition.set(crosswalk=held, schema_source=origin, schema_destination=destination)
        definition.save(path=file)
        return listed_steps(definition.get)

    terminal.run(step, as_json=as_json, render=lambda made: f"Wrote {file}, its {len(made.steps)} steps kept.")


@crosswalk.command("add")
@click.argument("file", type=SAVED)
@click.argument("step", required=False)
@click.option(
    "--file",
    "steps",
    type=click.File("r", encoding="utf-8-sig"),
    help="Add every step of this text file, a step a line, in order, in place of STEP.",
)
@click.option(
    "--rows", help="The rows the step names, as the file numbers them, such as `1:15,145:181`; with `--data`."
)
@click.option("--keys", help="The rows the step names, as whyqd numbers them, from 0 after the header, such as `0:14`.")
@click.option("--columns", help="The columns the step reads, by their letters, such as `E:BL`; with `--data`.")
@DATA
@click.option("--before", type=click.IntRange(min=0), help="Add it before the step at this place, and not last.")
@click.option("--reason", help="Why the step holds, kept with it.")
@click.option(
    "--policy",
    type=click.File("r", encoding=settings.FILE_ENCODING),
    help="A JSON file saying how to read the text the step builds, for `UNITE`, `NEW`, or `SEPARATE`.",
)
@AS_JSON
def crosswalk_add(
    file: Path,
    step: str | None,
    steps: Any,
    rows: str | None,
    keys: str | None,
    columns: str | None,
    data: Path | None,
    before: int | None,
    reason: str | None,
    policy: Any,
    as_json: bool,
) -> None:
    """Add a step to the crosswalk FILE: STEP, or every step of a text file by `--file`. `crosswalk actions` lists what
    a step may say.

    STEP is one argument, so put it in double quotes: "RENAME > 'name' < ['Name']". A shell reads `$`, a backtick, a
    double quote, and `%` inside them, and may run what a backtick holds: put a step naming a column that holds any of
    those in a file. Never copy such a name into a command from a file you did not write.

    A step naming many rows or columns is written up to them, and they are named apart:

    \b
        whyqd crosswalk add rates.crosswalk "DELETE_ROWS" --rows 1:15,145:181 --data rates.data
        whyqd crosswalk add rates.crosswalk "PIVOT_LONGER > ['year', 'value']" --columns E:BL --data rates.data

    In a `--file`, those options follow a step on its line. A blank line is passed over, and one starting with `#`. A
    step refused names its line, and none is added.

    A refusal naming a category lists its field's others, which may be cells of the data.
    """
    if (step is None) == (steps is None):
        raise click.UsageError("Give STEP, or a file of steps by `--file`.")
    if steps and any(given is not None for given in (rows, keys, columns, reason, policy)):
        raise click.UsageError(
            "With `--file`, name rows and columns on each step's line; it takes no reason or policy."
        )

    def call() -> Steps:
        source = DataSourceDefinition(source=data) if data else None
        definition = CrosswalkDefinition(crosswalk=file)
        lines = [(None, StepLine(script=step or "", rows=rows, keys=keys, columns=columns))]
        if steps:
            lines = [
                (number, StepLine.read(line))
                for number, line in enumerate(steps.read().splitlines(), 1)
                if line.strip() and not line.lstrip().startswith("#")
            ]
        added = []
        for place, (number, line) in enumerate(lines):
            try:
                term = ActionScriptModel(
                    script=line.written(source=source),
                    reason={"comment": reason} if reason else None,
                    policy=json.load(policy) if policy else None,
                )
                definition.actions.add(term=term, before=None if before is None else before + place)
            except ValueError as error:
                raise ValueError(step_refusal(error, line=number)) from error
            added.append(term)
        definition.save(path=file)
        return listed_steps(definition.get, only=added)

    terminal.run(
        call, as_json=as_json, render=lambda made: f"Added:\n{steps_text(made)}" if made.steps else "No steps."
    )


def step_refusal(error: ValueError, *, line: int | None) -> str:
    """Why a step was refused, with its line in a file of steps, or, for a field not found in a step given to a shell,
    what the shell may have done."""
    message = terminal.message(error)
    coded = PythonPatterns.MESSAGE.match(message)
    if not coded:
        return message
    text, code = coded.groups()
    if line is not None:
        text = f"Line {line}: {text}"
    elif code == "field-unknown":
        text += " If it is right as you typed it, a shell may have changed it: add the step by `--file`."
    return f"{text} [whyqd:{code}]"


@crosswalk.command("steps")
@click.argument("file", type=SAVED)
@AS_JSON
def crosswalk_steps(file: Path, as_json: bool) -> None:
    """List the steps of the crosswalk FILE, in the order they run, each by its place from 0."""

    def step() -> Steps:
        return listed_steps(saved_crosswalk(file))

    terminal.run(step, as_json=as_json, render=steps_text)


def saved_crosswalk(path: Path) -> CrosswalkModel:
    """A saved crosswalk as it stands, its steps unread, so one with a step whyqd would refuse can still be listed and
    mended."""
    return CrosswalkDefinition().definitions.build(kind=CrosswalkModel, source=path)


@crosswalk.command("remove")
@click.argument("file", type=SAVED)
@click.argument("place", type=click.IntRange(min=0), metavar="STEP")
@AS_JSON
def crosswalk_remove(file: Path, place: int, as_json: bool) -> None:
    """Remove a step of the crosswalk FILE. STEP is its place, from 0, as `crosswalk steps` lists it.

    Each step after it moves up one.
    """

    def step() -> Steps:
        count = len(saved_crosswalk(file).actions)
        if place >= count:
            raise ValueError(CRUDAction.absent(place=place, count=count))
        definition = CrosswalkDefinition()
        definition.set(crosswalk=file, drop=[place])
        definition.save(path=file)
        return listed_steps(definition.get)

    terminal.run(step, as_json=as_json, render=steps_text)


@crosswalk.command("validate")
@click.argument("file", type=SAVED)
@DATA
@AS_JSON
def crosswalk_validate(file: Path, data: Path | None, as_json: bool) -> None:
    """Refuse the crosswalk FILE unless it is sound: every step reads, and every required field is built.

    With `--data`, the rows its steps name are checked too, and the labels of any correspondence it cites, which a
    refusal may list from the data. `crosswalk diagnose` gives every fault at once.
    """

    def step() -> Sound:
        definition = CrosswalkDefinition(crosswalk=file)
        definition.validate(data_source=data)
        return Sound(sound=definition.get.name, steps=len(definition.get.actions))

    terminal.run(step, as_json=as_json, render=lambda found: f"`{found.sound}` is sound: {found.steps} steps.")


@crosswalk.command("diagnose")
@click.argument("file", type=SAVED)
@DATA
@click.option("--propose", is_flag=True, help="Also propose what would mend a step; nothing is applied.")
@AS_JSON
def crosswalk_diagnose(file: Path, data: Path | None, propose: bool, as_json: bool) -> None:
    """Report every fault of the crosswalk FILE at once, each with its step, changing nothing.

    A fault in a category lists its field's others, and with `--data` the labels a correspondence does not cover: either
    may be cells of the data.
    """

    def render(report: CrosswalkReportModel) -> str:
        lines = [f"{f.kind.capitalize()}{'' if f.step is None else f', step {f.step}'}: {f}" for f in report.findings]
        lines += [
            f"Proposed, step {p.step if p.step is not None else p.value}: {p.setting}. {p.evidence}"
            for p in report.proposals
        ]
        return "\n".join(lines) or f"`{report.name}` has no fault."

    terminal.run(
        lambda: CrosswalkDefinition().diagnose(crosswalk=file, data_source=data, propose=propose),
        as_json=as_json,
        render=render,
    )


@crosswalk.command("actions")
@click.argument("name", required=False)
@AS_JSON
def crosswalk_actions(name: str | None, as_json: bool) -> None:
    """List the actions a step may start with, or say how one, NAME, is written, with examples."""

    def step() -> list[ActionEntryModel]:
        catalogue = CrosswalkDefinition.catalogue()
        if name is None:
            return catalogue.actions
        if (entry := catalogue.get(name)) is None:
            raise ValueError(f"`{name}` is not an action. `whyqd crosswalk actions` lists them. [whyqd:action-unknown]")
        return [entry]

    def render(entries: list[ActionEntryModel]) -> str:
        if name is None:
            width = max(len(entry.name) for entry in entries)
            return "\n".join(f"{entry.name.ljust(width)}  {entry.description}" for entry in entries)
        (entry,) = entries
        parts = [entry.name, f"  {entry.description}", "", "Written as:", *(f"  {t}" for t in entry.templates)]
        return "\n".join([*parts, "", "For example:", *(f"  {e}" for e in entry.examples)])

    terminal.run(step, as_json=as_json, render=render)


class Ran(BaseModel):
    """What a transform built, and the files written."""

    rows: int = Field(..., description="The output's rows.")
    columns: int = Field(..., description="The output's columns.")
    checks: int = Field(..., description="How many things the run found to check, which `transform diagnose` lists.")
    written: list[str] = Field(..., description="Each file written: the output, its record, and any beside them.")


class PreviewedStep(BaseModel):
    """One step as it ran, and the first rows after it."""

    step: int = Field(..., description="Its place among the crosswalk's steps, from 0.")
    script: str = Field(..., description="Its script.")
    height: int = Field(..., description="The table's rows after it, all of them.")
    rows: list[dict[str, Any]] = Field(
        ..., description="The first rows, by column: the row key, what it read, and wrote."
    )


class Previewed(BaseModel):
    """A run on the first rows, step by step."""

    steps: list[PreviewedStep] = Field(..., description="Each step that ran.")
    conformed: list[dict[str, Any]] | None = Field(None, description="The output's first rows, where the run built it.")
    stopped: FindingModel | None = Field(None, description="The refusal that stopped the run at a step.")
    halted: list[FieldFaults] = Field([], description="Where the run halted, a field at a time.")


class Reproduced(BaseModel):
    """A transform whose source, steps, and output are those recorded."""

    proved: str = Field(..., description="The transform's name.")
    output: str = Field(..., description="The output it builds again.")


@whyqd.group()
def transform() -> None:
    """Run a crosswalk on a data source, and prove what it built."""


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
@click.option("--strict", is_flag=True, help="Halt on anything a plain run would only say to check.")
@click.option("--provenance", is_flag=True, help="Also write the record as PROV-O, beside it.")
@click.option("--name", help="The transform's name; its output's if not given.")
@REPLACE
@AS_JSON
def transform_run(
    crosswalk_file: Path,
    data: Path,
    output: Path,
    strict: bool,
    provenance: bool,
    name: str | None,
    replace: bool,
    as_json: bool,
) -> None:
    """Run CROSSWALK on DATA, a saved data source, and write the output and its record.

    The output conforms to the destination schema, or nothing is written. Where it cannot, each field at fault is named
    with how many cells and the first row, and not what they hold: `transform diagnose` shows that. The record, the
    output's name ending in `.transform`, holds all that built it, for `transform validate`.
    """

    def step() -> Ran:
        record = output.with_suffix(".transform")
        for path in (output, record):
            terminal.output(path, replace=replace)
        definition = TransformDefinition(
            transform={"name": name or output.stem}, crosswalk=crosswalk_file, data_source=data
        )
        warnings.filterwarnings("ignore", message=terminal.CHECKS)
        definition.process(strict=strict)
        definition.save(path=output, provenance=provenance)
        beside = [f"{output}{definition.reader.METADATA_SUFFIX}"] if output.suffix == MimeType.CSV.suffix else []
        beside += [f"{record}{definition.prov.SUFFIX}"] if provenance else []
        return Ran(
            rows=definition.data.height,
            columns=definition.data.width,
            checks=len(definition.report.findings),
            written=[str(output), str(record), *beside],
        )

    def render(ran: Ran) -> str:
        lines = [f"{ran.rows} rows, {ran.columns} columns."]
        if ran.checks:
            lines.append(f"{ran.checks} to check: `whyqd transform diagnose {crosswalk_file} {data}` lists them.")
        return "\n".join([*lines, *(f"Wrote {path}." for path in ran.written)])

    terminal.run(step, as_json=as_json, render=render)


@transform.command("diagnose")
@CROSSWALK
@SOURCE
@click.option(
    "--propose", is_flag=True, help="Also propose how to read each column that takes a type; none is applied."
)
@AS_JSON
def transform_diagnose(crosswalk_file: Path, data: Path, propose: bool, as_json: bool) -> None:
    """Report what running CROSSWALK on DATA would find, writing nothing. Prints cells of the data.

    Cells at fault are grouped by shape, each digit written as 9 and everything else as the cell has it, with how many
    there are and the first row, as the file numbers it.
    """

    def render(report: ReportModel) -> str:
        lines = [f"{f.kind.capitalize()}: {f}" for f in report.findings]
        for proposal in report.proposals:
            value = json.dumps(terminal.plain(proposal)["value"], ensure_ascii=False)
            lines.append(f"Proposed for `{proposal.field}`: {value}. {proposal.evidence}")
        return "\n".join(lines) or "Nothing found."

    terminal.run(
        lambda: TransformDefinition(crosswalk=crosswalk_file, data_source=data).diagnose(propose=propose),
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
    help="How many of the first rows to show after each step.",
)
@AS_JSON
def transform_preview(crosswalk_file: Path, data: Path, count: int, as_json: bool) -> None:
    """Show the first rows after each step of CROSSWALK on DATA, writing nothing. Prints cells of the data.

    Each step shows the row key, the columns it read, and those it wrote; then the output, or why the run stopped.
    """

    def first(frame: Any) -> list[dict[str, Any]]:
        # Polars writes its own types as JSON, which a date or a decimal in a row of Python values is not
        return json.loads(frame.write_json())

    def step() -> Previewed:
        found: PreviewModel = TransformDefinition(crosswalk=crosswalk_file, data_source=data).preview(rows=count)
        return Previewed(
            steps=[
                PreviewedStep(step=s.step, script=s.script, height=s.height, rows=first(s.frame)) for s in found.steps
            ],
            conformed=None if found.conformed is None else first(found.conformed),
            stopped=found.refusal,
            halted=FieldFaults.of(found.report) if found.report else [],
        )

    def shown(rows: list[dict[str, Any]]) -> str:
        return terminal.table(list(rows[0]), [list(row.values()) for row in rows]) if rows else "No rows."

    def render(found: Previewed) -> str:
        parts = [f"Step {s.step}: {s.script}\n{s.height} rows\n{shown(s.rows)}" for s in found.steps]
        if found.conformed is not None:
            parts.append(f"Output\n{shown(found.conformed)}")
        if found.stopped is not None:
            parts.append(f"Stopped: {found.stopped}")
        if found.halted:
            parts.append("\n".join(["Halted", *(f"  {field.line(place='row')}" for field in found.halted)]))
        return "\n\n".join(parts)

    terminal.run(step, as_json=as_json, render=render)


@transform.command("validate")
@click.argument("file", type=SAVED)
@click.option("--output", type=SAVED, help="The output to check, where it is not where the record says.")
@click.option("--source", "origin", type=SAVED, help="The source's file, where it is not where the record says.")
@AS_JSON
def transform_validate(file: Path, output: Path | None, origin: Path | None, as_json: bool) -> None:
    """Prove the transform FILE records: that its source is the file it used, its output the file it wrote, and that
    running its steps again builds that output.

    Anything that is not what was recorded ends with exit code 4.
    """

    def step() -> Reproduced:
        held = TransformDefinition(transform=file).get.dataDestination
        path = str(output or (held.path if held else ""))
        definition = TransformDefinition()
        warnings.filterwarnings("ignore", message=terminal.CHECKS)
        definition.validate(transform=file, data_destination=path, data_source=origin)
        return Reproduced(proved=definition.get.name, output=path)

    terminal.run(
        step,
        as_json=as_json,
        render=lambda found: f"The source, the steps, and the output `{found.output}` are those recorded.",
    )


@transform.command("provenance")
@click.argument("file", type=SAVED)
def transform_provenance(file: Path) -> None:
    """Print the record of the transform FILE as PROV-O, in JSON-LD: what it used, what it made, by what, and when."""
    terminal.run(lambda: TransformDefinition(transform=file).provenance(), as_json=True, render=str)
