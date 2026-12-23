# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd describe` command."""

from __future__ import annotations

import inspect
import json
from collections.abc import Iterator
from typing import Any, ClassVar

import click
from pydantic import TypeAdapter

from whyqd.cli.citations import Cited
from whyqd.cli.references import Stored, Made, ShownCorrespondence, ShownList
from whyqd.cli.crosswalks import Actions, DerivedActions, Valid
from whyqd.cli.guidance import Guide, Topic
from whyqd.cli.schemas import Shown, Written
from whyqd.cli.sources import Derived, ValidatedSource, Values
from whyqd.cli.terminal import Exit, Failed, summary
from whyqd.cli.transforms import Previewed, Ran, ValidatedTransform
from whyqd.models import ActionEntryModel, CrosswalkReportModel, FindingModel, ReportModel, ShownModel
from whyqd.parsers.format import FormatParser

# What each command prints with `--json`, by its path
OUTPUTS: dict[tuple[str, ...], Any] = {
    ("guide",): Guide | Topic,
    ("source", "derive"): Derived,
    ("source", "show"): ShownModel,
    ("source", "values"): Values,
    ("source", "diagnose"): list[ReportModel],
    ("source", "validate"): ValidatedSource,
    ("schema", "derive"): Written,
    ("schema", "set"): Written,
    ("schema", "show"): list[Shown],
    ("schema", "field"): Shown,
    ("crosswalk", "new"): Actions,
    ("crosswalk", "set"): Actions,
    ("crosswalk", "add"): Actions,
    ("crosswalk", "derive"): DerivedActions,
    ("crosswalk", "show"): Actions,
    ("crosswalk", "remove"): Actions,
    ("crosswalk", "validate"): Valid,
    ("crosswalk", "diagnose"): CrosswalkReportModel,
    ("crosswalk", "actions"): list[ActionEntryModel],
    ("transform", "run"): Ran,
    ("transform", "diagnose"): ReportModel,
    ("transform", "preview"): Previewed,
    ("transform", "validate"): ValidatedTransform,
    ("termlist", "derive"): Made,
    ("termlist", "show"): ShownList,
    ("termlist", "changes"): list[FindingModel],
    ("termlist", "store"): Stored,
    ("correspondence", "new"): Made,
    ("correspondence", "derive"): Made,
    ("correspondence", "propose"): Made,
    ("correspondence", "add"): Made,
    ("correspondence", "review"): Made,
    ("correspondence", "show"): ShownCorrespondence,
    ("correspondence", "diagnose"): list[FindingModel],
    ("correspondence", "store"): Stored,
    ("cite",): Cited,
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
    EXITS: ClassVar[dict[str, int]] = {code.name.lower(): code.value for code in Exit}

    def __init__(self, root: click.Context) -> None:
        self.root = root

    def listed(self) -> dict[str, Any]:
        """Every command by its path, with the first sentence of its help, and the exit codes."""

        def within(command: click.Command, path: tuple[str, ...]) -> Iterator[tuple[str, str]]:
            subs = getattr(command, "commands", None)
            if subs is None:
                yield " ".join(path), summary(command)
            for name, sub in (subs or {}).items():
                yield from within(sub, (*path, name))

        return {
            "exit": self.EXITS,
            "commands": dict(within(self.root.command, ())),
            "more": "`whyqd describe` with a command, such as `whyqd describe source derive`, describes its options and the "
            "JSON Schema of what it prints; with `--all`, every command's.",
        }

    def described(self, *, path: tuple[str, ...]) -> dict[str, Any]:
        """The command `path` names, or every command, with the exit codes and what a command that fails prints.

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
            [*printed, (self.ERROR, self.MODE, TypeAdapter(Failed))], by_alias=True
        )
        return {
            "exit": self.EXITS,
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
    help="Print the JSON Schema of a definition's file instead.",
)
@click.option("--all", "every", is_flag=True, help="Describe every command in full, about 100 KB.")
def describe(path: tuple[str, ...], definition: str | None, every: bool) -> None:
    """Describe every command as JSON, or only the one named, such as `describe source show`.

    For one command, it describes its help, arguments, and options, the JSON Schema of what it prints with `--json`, the
    exit codes, and what it prints if it fails.
    """
    if sum(map(bool, (definition, path, every))) > 1:
        raise click.UsageError("Specify a command, or one of `--definition` and `--all`.")
    description = Description(click.get_current_context().find_root())
    if definition:
        found = FormatParser().json_schema(kind=definition)
    else:
        found = description.described(path=path) if path or every else description.listed()
    click.echo(json.dumps(found, ensure_ascii=False, separators=(",", ":")))
