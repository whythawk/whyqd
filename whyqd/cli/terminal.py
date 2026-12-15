# SPDX-License-Identifier: BSD-3-Clause
"""How every command makes its call, prints its result, and reports a refusal."""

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
from whyqd.dtypes import FindingKind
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
    REFUSED = 1  # The data, a definition, or an action was refused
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
    advice: str | None = Field(None, description="The commands or options that do it, where the message names none.")
    fields: list[FieldFaults] | None = Field(None, description="For a transform that halted, where, a field at a time.")


class Refused(BaseModel):
    """What a command prints with `--json` when it is refused, in place of its result."""

    error: Refusal


class Terminal:
    """What every command shares: how it makes its call, prints the result, and reports a refusal."""

    # The refusals saying a file, or a record of it, is not what was recorded
    UNPROVED: ClassVar[frozenset[str]] = frozenset(
        {"source-changed", "checksum-none", "output-changed", "output-unreproduced", "references-unrecorded"}
    )
    # A run's warning that it found something to check, which a command says in its result or does not ask about
    CHECKS: ClassVar[str] = r".*\[whyqd:transform-warned\]$"
    # What to type, by a refusal's code, where the library's message cannot say it
    ADVICE: ClassVar[dict[str, str]] = {
        "cited-missing": "A definition names the version of what it cites, and does not hold it. Add `--cited FILE`, "
        "its saved file, to each command; or keep a copy, once, by `whyqd termlist hold FILE` or `whyqd "
        "correspondence hold FILE`, in the folder the environment variable `WHYQD_HELD` names, where every command "
        "looks.",
        "field-no-categories": "Take a source field's from its data: `whyqd schema field SCHEMA FIELD --categories-from "
        "DATA`. Then give the crosswalk that schema again, as it keeps a copy: `whyqd crosswalk set CROSSWALK --source "
        "SCHEMA`.",
        "rows-numbering": "Add `--rows 5:8`, as the file numbers them from 1, or `--keys 3:6`, as an action does from 0.",
    }
    # How many findings of one kind are each given a line; of more, the first is, and the other fields are named
    ALIKE: ClassVar[int] = 3

    def run(self, call: Callable[[], Any], *, as_json: bool, render: Callable[[Any], str]) -> None:
        """Call `call`, and print what it returns or why it was refused. A warning of whyqd's, which its code marks,
        goes to standard error, so standard output holds the result alone; one of a library whyqd uses is left out,
        as nobody at a shell can act on it.

        Parameters:
          call: What to call.
          as_json: Whether to print JSON rather than text.
          render: The result as text.
        """
        refused = None
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                result = call()
            except (ValueError, TypeError, OSError, ImportError) as error:
                refused = error
        for warning in caught:
            if PythonPatterns.MESSAGE.match(str(warning.message)):
                click.echo(f"Warning: {warning.message}", err=True)
        if refused is not None:
            self.refuse(refused, as_json=as_json)
        click.echo(self.json(result) if as_json else render(result))

    def refuse(self, error: Exception, *, as_json: bool) -> NoReturn:
        """Print why a command was refused, as text on standard error or as JSON on standard output, and exit."""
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
        advice = self.ADVICE.get(code or "")
        if as_json:
            refusal = Refusal(
                exit=ends.value, kind=ends.name.lower(), code=code, message=text, advice=advice, fields=fields or None
            )
            click.echo(self.json(Refused(error=refusal)))
        else:
            click.echo(f"Error: {message}", err=True)
            if advice:
                click.echo(advice, err=True)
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

    def left(self, every: int, shown: int) -> str:
        """A line saying how many of a list are not shown, or nothing."""
        return f"\n{every - shown} more not shown: raise `--limit`, or narrow by `--matching`." if every > shown else ""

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
NOTHING = "Nothing found."
