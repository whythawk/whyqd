# SPDX-License-Identifier: BSD-3-Clause
"""How every command makes its call, prints its result, and reports an error."""

from __future__ import annotations

import json
import warnings
from collections.abc import Callable
from enum import IntEnum
from pathlib import Path
from typing import Any, ClassVar, NoReturn

import click
from pydantic import BaseModel, Field, ValidationError

from whyqd.config.patterns import PythonPatterns
from whyqd.config.settings import settings
from whyqd.core.transform import ConformanceError
from whyqd.dtypes import FindingKind, InvalidReason
from whyqd.models import FindingModel, ReportModel


class Group(click.Group):
    """A group whose help gives each command's first sentence whole, where Click cuts it to fit a line."""

    def format_commands(self, context: click.Context, formatter: click.HelpFormatter) -> None:
        rows = [(name, summary(command)) for name, command in sorted(self.commands.items())]
        with formatter.section("Commands"):
            formatter.write_dl(rows)


def summary(command: click.Command) -> str:
    """What a command does, the first sentence of its help."""
    return command.get_short_help_str(limit=1_000)


class Exit(IntEnum):
    """How a command ends, as its exit code. Warnings, and findings a command was asked to report, end `DONE`."""

    DONE = 0  # The command did what it was asked
    FAILED = 1  # The data, a definition, or an action has an error
    USAGE = 2  # The command itself was wrong, as Click reports it
    MISSING = 3  # An extra or an extension is not installed
    INVALID = 4  # The file is not the one recorded


class FieldErrors(BaseModel):
    """Why a transform failed at one field, without the letters or digits its cells hold."""

    field: str = Field(..., description="The schema field.")
    codes: list[str] = Field(..., description="Each error's code, which names its documentation page.")
    marks: list[str] | None = Field(
        None,
        description=(
            "For `undeclared-character`, what the field's policy does not specify, such as `,`, if it has no letters "
            "or digits."
        ),
    )
    cells: int = Field(0, description="How many cells have an error.")
    first: int | None = Field(
        None, description="The number of the first row with an error, as the file numbers it, from 1."
    )

    @classmethod
    def of(cls, report: ReportModel) -> list[FieldErrors]:
        """A report's errors, a field at a time."""
        errors: dict[str, list[FindingModel]] = {}
        for finding in report.findings:
            if finding.kind == FindingKind.ERROR.value:
                errors.setdefault(finding.field or "", []).append(finding)
        return [
            cls(
                field=field,
                codes=sorted({f.code for f in found}),
                marks=sorted(
                    {f.unspecified for f in found if f.unspecified and not any(c.isalnum() for c in f.unspecified)}
                )
                or None,
                cells=sum(f.count or 0 for f in found),
                first=min((row for f in found for row in f.fileRows), default=None),
            )
            for field, found in errors.items()
        ]

    def line(self, *, place: str) -> str:
        """The field's errors on a line."""
        where = "" if self.first is None else f", first at {place} {self.first}"
        named = f": {FindingModel.listed([f'`{mark}`' for mark in self.marks])}" if self.marks else ""
        codes = [f"{c}{named if c == InvalidReason.UNDECLARED_CHARACTER.value else ''}" for c in self.codes]
        return f"`{self.field}`: {self.cells} cell{'s' if self.cells != 1 else ''}{where} ({', '.join(codes)})"


class CommandError(BaseModel):
    """Why a command failed, and how it ended."""

    exit: int = Field(..., description="The exit code.")
    kind: str = Field(..., description="The exit code's name, such as `failed`.")
    code: str | None = Field(None, description="The error's code, the same in every release, if it has one.")
    message: str = Field(..., description="What the error is, and what to do.")
    advice: str | None = Field(
        None, description="The commands or options that correct it, if the message does not specify them."
    )
    fields: list[FieldErrors] | None = Field(None, description="For a transform that failed, the errors in each field.")


class Failed(BaseModel):
    """What a command prints with `--json` when it fails, in place of its result."""

    error: CommandError


class Terminal:
    """What every command shares: how it makes its call, prints the result, and reports an error."""

    # The errors saying a file, or a record of it, is not what was recorded
    INVALID: ClassVar[frozenset[str]] = frozenset(
        {"source-changed", "checksum-none", "output-changed", "output-unreproduced", "references-unrecorded"}
    )
    # The errors reporting an extension not installed, which exit as an extra not installed does
    UNINSTALLED: ClassVar[frozenset[str]] = frozenset({"extension-missing", "extension-not-provided"})
    # A run's warning that it found something to check, which a command says in its result or does not ask about
    CHECKS: ClassVar[str] = r".*\[whyqd:transform-warned\]$"
    # What to type, by an error's code, where the library's message cannot say it
    ADVICE: ClassVar[dict[str, str]] = {
        "reference-missing": (
            "A definition references a term list or correspondence, but does not contain it. Specify its saved "
            "file by `--reference FILE` in each command, or store a copy once, by `whyqd termlist store FILE` or "
            "`whyqd correspondence store FILE`, in the folder the environment variable `WHYQD_STORE` specifies, "
            "where every command looks."
        ),
        "field-no-categories": (
            "Derive a source field's categories from its data: `whyqd schema field SCHEMA FIELD "
            "--categories-from DATA`. Then update the crosswalk's copy of that schema: `whyqd crosswalk set "
            "CROSSWALK --source SCHEMA`."
        ),
        "definition-other-kind": (
            "Each command saves one kind: `whyqd source derive` a data source, `whyqd schema derive` a source schema "
            "from that data source, `whyqd crosswalk new` a crosswalk between two schemas, and `whyqd transform run` a "
            "transform."
        ),
        "rows-numbering": "Specify `--rows 5:8`, by row number from 1, or `--index 3:6`, by row index from 0.",
    }
    # How many findings of one kind are each given a line; of more, the first is, and the other fields are named
    ALIKE: ClassVar[int] = 3

    def run(self, call: Callable[[], Any], *, as_json: bool, render: Callable[[Any], str]) -> None:
        """Call `call`, and print what it returns or why it failed. A warning of whyqd's, which its code marks,
        goes to standard error, so standard output holds the result alone; one of a library whyqd uses is left out,
        as nobody at a shell can act on it.

        Parameters:
          call: What to call.
          as_json: Whether to print JSON rather than text.
          render: The result as text.
        """
        failed = None
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                result = call()
            except (ValueError, TypeError, OSError, ImportError) as error:
                failed = error
        for warning in caught:
            if PythonPatterns.MESSAGE.match(str(warning.message)):
                click.echo(f"Warning: {warning.message}", err=True)
        if failed is not None:
            self.fail(failed, as_json=as_json)
        click.echo(self.json(result) if as_json else render(result))

    def fail(self, error: Exception, *, as_json: bool) -> NoReturn:
        """Print why a command failed, as text on standard error or as JSON on standard output, and exit."""
        message = self.message(error)
        coded = PythonPatterns.MESSAGE.match(message)
        text, code = coded.groups() if coded else (message, None)
        ends = Exit.FAILED
        if isinstance(error, ImportError) or code in self.UNINSTALLED:
            ends = Exit.MISSING
        elif code in self.INVALID:
            ends = Exit.INVALID
        report = error.report if isinstance(error, ConformanceError) else None
        fields = FieldErrors.of(report) if report else []
        advice = self.ADVICE.get(code or "")
        if as_json:
            detail = CommandError(
                exit=ends.value, kind=ends.name.lower(), code=code, message=text, advice=advice, fields=fields or None
            )
            click.echo(self.json(Failed(error=detail)))
        else:
            click.echo(f"Error: {message}", err=True)
            if advice:
                click.echo(advice, err=True)
            for field in fields:
                click.echo(f"  {field.line(place=report.place)}", err=True)
            if fields:
                click.echo("`whyqd transform diagnose` shows each, and prints cells of the data.", err=True)
        click.get_current_context().exit(ends.value)

    def message(self, error: Exception) -> str:
        """An error's message in whyqd's own words: a model's error without the lines Pydantic writes around it, and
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

    def line(self, value: Any) -> str:
        """A value on one line, its line breaks shown as `\\n`."""
        return str("" if value is None else value).replace("\r", "\\r").replace("\n", "\\n")

    def table(self, head: list[str], rows: list[list[Any]], *, whole: bool = False) -> str:
        """Rows under a heading, each on one line and each column as wide as its widest cell, a cell cut to a report's
        width unless `whole`."""
        width = settings.REPORT_CELL_WIDTH
        cells = [[self.line(c) for c in row] for row in rows]
        cells = [head, *([c if whole or len(c) <= width else f"{c[: width - 1]}…" for c in row] for row in cells)]
        widths = [max(len(row[i]) for row in cells) for i in range(len(head))]
        return "\n".join("  ".join(c.ljust(w) for c, w in zip(row, widths, strict=True)).rstrip() for row in cells)

    def findings(self, found: list[FindingModel]) -> list[str]:
        """Each finding on a line, but many fields with one code on a line for the first and another naming the rest."""
        alike: dict[tuple, list[FindingModel]] = {}
        for place, finding in enumerate(found):
            alike.setdefault((finding.kind, finding.code) if finding.field else (place,), []).append(finding)
        lines = []
        for group in alike.values():
            each = group if len(group) <= self.ALIKE else group[:1]
            lines += [f"{finding.kind.capitalize()}: {finding}" for finding in each]
            if rest := group[len(each) :]:
                named = ", ".join(f"`{finding.field}`" for finding in rest[: settings.REPORT_PLACES])
                more = f", and {len(rest) - settings.REPORT_PLACES} more" if len(rest) > settings.REPORT_PLACES else ""
                lines.append(f"  The same in {len(rest)} other fields, each counted by `--json`: {named}{more}.")
        return lines

    def left(self, every: int, shown: int, *, whole: bool = False) -> str:
        """A line reporting how many of a list are not shown, or nothing; `whole` where the command has `--all`."""
        if every <= shown:
            return ""
        add = " add `--all`," if whole else ""
        return f"\n{every - shown} more not shown: raise `--limit`,{add} or narrow by `--matching`."

    def cut(self, rows: list[list[Any]], *, named: dict[int, tuple[str, str]]) -> str:
        """A line reporting how many cells a table cuts, or nothing, for a command with `--all`: `named` has the
        place of each column to count, and what one of its cells, and several, are called."""
        width, found = settings.REPORT_CELL_WIDTH, []
        for place, (one, many) in named.items():
            if count := sum(len(self.line(row[place])) > width for row in rows):
                found.append(f"{count} {one if count == 1 else many}")
        listed = FindingModel.listed(found, limit=None)
        return f"\nCut at {width} characters: {listed}. Add `--all` to show them whole." if found else ""

    def output(self, path: Path, *, replace: bool) -> Path:
        """Where to write, an error where a file is already there and is not to be replaced.

        Raises:
          ValueError: Naming the file.
        """
        if path.exists() and not replace:
            raise ValueError(
                (
                    f"`{path}` already exists. Specify another `--output`, or add `--replace` to overwrite it. "
                    "[whyqd:output-exists]"
                )
            )
        return path


terminal = Terminal()
NOTHING = "Nothing found."
