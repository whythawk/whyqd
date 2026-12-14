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
from whyqd.dtypes import FieldType, MimeType, SerialDate
from whyqd.models import (
    ConstraintsModel,
    DataSourceModel,
    DialectModel,
    FieldModel,
    LayoutModel,
    NumberFormatModel,
    PolicyModel,
    ReportModel,
    RulesModel,
    ShownModel,
)


class Exit(IntEnum):
    """How a command ends, as its exit code. Warnings, and findings a command was asked to report, end `DONE`."""

    DONE = 0  # The command did what it was asked
    REFUSED = 1  # The data, a definition, or a step was refused
    USAGE = 2  # The command itself was wrong, as Click reports it
    MISSING = 3  # An extra or an extension is not installed
    UNPROVED = 4  # The file is not the one recorded


class Refusal(BaseModel):
    """Why a command was refused, and how it ended."""

    exit: int = Field(..., description="The exit code.")
    kind: str = Field(..., description="The exit code's name, such as `refused`.")
    code: str | None = Field(None, description="The message's code, stable across releases, where it has one.")
    message: str = Field(..., description="What was refused, and what to do.")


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

    # What a refusal's code says the file is not what was recorded
    UNPROVED: ClassVar[frozenset[str]] = frozenset({"source-changed", "checksum-none"})

    def run(self, step: Callable[[], Any], *, as_json: bool, render: Callable[[Any], str]) -> None:
        """Call a step, and print what it returns or why it was refused. A warning goes to standard error, so standard
        output holds the result alone.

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
        if as_json:
            refusal = Refusal(exit=ends.value, kind=ends.name.lower(), code=code, message=text)
            click.echo(self.json(Refused(error=refusal)))
        else:
            click.echo(f"Error: {message}", err=True)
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


def declared(given: dict[str, Any], *, sheet: str | None) -> dict[str, Any]:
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
    schema of what it holds, whose fields `schema field` declares.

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
    dialect = declared(given, sheet=sheet)
    if all_sheets and (dialect or names or output):
        raise click.UsageError("`--all-sheets` takes no setting, name, or output: derive a sheet alone to give one.")
    several: list[LayoutModel] = []

    def step() -> Derived:
        definition = DataSourceDefinition()
        kind = named_format(file, mimetype)
        definition.derive_model(
            source=file,
            mimetype=kind,
            dialect=dialect or None,
            names={sheet: list(names)} if sheet and names else list(names) or None,
        )
        models: list[DataSourceModel] = definition.get if isinstance(definition.get, list) else [definition.get]
        layouts = definition.layout()
        if len(models) > 1 and not all_sheets:
            if sheet is None:
                several.extend(layouts)
                definition.one()
            held = definition.one(sheet=sheet)
            models, layouts = [held], [layout for layout in layouts if layout.sheet == sheet]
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
    the crosswalk to act on. With `--propose`, the evidence for a setting may quote the file.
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
