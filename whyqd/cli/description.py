# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd describe` command."""

from __future__ import annotations

import inspect
import json
from typing import Any, ClassVar

import click
from pydantic import TypeAdapter

from whyqd.cli.citations import Held, Made, ShownCorrespondence, ShownList
from whyqd.cli.crosswalks import Sound, Steps
from whyqd.cli.schemas import Shown, Written
from whyqd.cli.sources import Derived, Proved, Values
from whyqd.cli.terminal import Exit, Refused
from whyqd.cli.transforms import Previewed, Ran, Reproduced
from whyqd.models import ActionEntryModel, CrosswalkReportModel, FindingModel, ReportModel, ShownModel
from whyqd.parsers.format import FormatParser

# What each command prints with `--json`, by its path
OUTPUTS: dict[tuple[str, ...], Any] = {
    ("source", "derive"): Derived,
    ("source", "show"): ShownModel,
    ("source", "values"): Values,
    ("source", "diagnose"): list[ReportModel],
    ("source", "validate"): Proved,
    ("schema", "derive"): Written,
    ("schema", "set"): Written,
    ("schema", "show"): list[Shown],
    ("schema", "field"): Shown,
    ("crosswalk", "new"): Steps,
    ("crosswalk", "set"): Steps,
    ("crosswalk", "add"): Steps,
    ("crosswalk", "steps"): Steps,
    ("crosswalk", "remove"): Steps,
    ("crosswalk", "validate"): Sound,
    ("crosswalk", "diagnose"): CrosswalkReportModel,
    ("crosswalk", "actions"): list[ActionEntryModel],
    ("transform", "run"): Ran,
    ("transform", "diagnose"): ReportModel,
    ("transform", "preview"): Previewed,
    ("transform", "validate"): Reproduced,
    ("termlist", "derive"): Made,
    ("termlist", "show"): ShownList,
    ("termlist", "changes"): list[FindingModel],
    ("termlist", "hold"): Held,
    ("correspondence", "derive"): Made,
    ("correspondence", "propose"): Made,
    ("correspondence", "add"): Made,
    ("correspondence", "show"): ShownCorrespondence,
    ("correspondence", "gaps"): list[FindingModel],
    ("correspondence", "hold"): Held,
}


class Description:
    """The command line described for a program that drives it, each model it prints written once, under `$defs`.

    Parameters:
      root: The command line's own context.
    """

    # What a program needs of Click's own account of a parameter
    KEPT: ClassVar[tuple[str, ...]] = ("name", "param_type_name", "opts", "secondary_opts", "required", "help")
    # Options every command takes, described once
    SHARED: ClassVar[frozenset[str]] = frozenset({"--json", "--help"})
    ERROR: ClassVar[tuple[str, ...]] = ("error",)
    # Pydantic's name for a model's JSON as it is written, where a default may be left out
    MODE: ClassVar[str] = "serialization"

    def __init__(self, root: click.Context) -> None:
        self.root = root

    def described(self, *, path: tuple[str, ...]) -> dict[str, Any]:
        """The command `path` names, or every command, with the exit codes and what a refusal prints.

        Raises:
          UsageError: For a command there is none of.
        """
        command, info = self.root.command, self.root.to_info_dict()["command"]
        for name in path:
            if name not in getattr(command, "commands", {}):
                raise click.UsageError(f"There is no command `{' '.join(path)}`; `describe` alone lists every one.")
            command, info = command.commands[name], info["commands"][name]
        printed = [(at, self.MODE, TypeAdapter(kind)) for at, kind in OUTPUTS.items() if at[: len(path)] == path]
        schemas, shared = TypeAdapter.json_schemas(
            [*printed, (self.ERROR, self.MODE, TypeAdapter(Refused))], by_alias=True
        )
        return {
            "exit": {code.name.lower(): code.value for code in Exit},
            "error": schemas[(self.ERROR, self.MODE)],
            "command": self.command(info, at=path, schemas=schemas),
            "$defs": shared.get("$defs", {}),
        }

    def command(self, info: dict[str, Any], *, at: tuple[str, ...], schemas: dict) -> dict[str, Any]:
        """One command: its help, its arguments and options, what it prints, and its subcommands."""
        found = {
            "name": info["name"],
            # As its docstring reads, without Click's mark for lines it is not to wrap
            "help": inspect.cleandoc(info["help"]).replace("\b\n", ""),
            "params": [self.parameter(p) for p in info["params"] if not self.SHARED & set(p["opts"])],
        }
        if (at, self.MODE) in schemas:
            found["output"] = schemas[(at, self.MODE)]
        if subs := info.get("commands"):
            found["commands"] = {name: self.command(sub, at=(*at, name), schemas=schemas) for name, sub in subs.items()}
        return found

    def parameter(self, info: dict[str, Any]) -> dict[str, Any]:
        """One argument or option, without what only repeats Click's defaults."""
        kept = {key: info[key] for key in self.KEPT if info.get(key)}
        kept["type"] = info["type"]["name"]
        if choices := info["type"].get("choices"):
            kept["choices"] = choices
        if isinstance(info.get("default"), str | int | float) and not isinstance(info["default"], bool):
            kept["default"] = info["default"]
        return kept | {flag: True for flag in ("multiple", "is_flag") if info.get(flag)}


@click.command()
@click.argument("path", nargs=-1, metavar="[COMMAND]...")
@click.option(
    "--definition",
    type=click.Choice(list(FormatParser.KINDS)),
    help="Print in its place the JSON Schema of a definition's file.",
)
def describe(path: tuple[str, ...], definition: str | None) -> None:
    """Print the command line as JSON, for a program that drives it, or the command named, such as `describe source show`.

    It gives each command's help, its arguments and options, and the JSON Schema of what it prints with `--json`; then
    the exit codes, and what a refused command prints.
    """
    if definition and path:
        raise click.UsageError("Name a command, or a `--definition`, not both.")
    found = (
        FormatParser().json_schema(kind=definition)
        if definition
        else Description(click.get_current_context().find_root()).described(path=path)
    )
    click.echo(json.dumps(found, ensure_ascii=False, separators=(",", ":")))
