# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd crosswalk` commands."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import click
from pydantic import BaseModel, Field

from whyqd.cli.options import AS_JSON, DATA, LIST_HELP, REPLACE, SAVED, References, referencing
from whyqd.cli.terminal import Group, terminal
from whyqd.config.patterns import PythonPatterns
from whyqd.config.settings import settings
from whyqd.core import DataSourceDefinition
from whyqd.core.correspondence import CorrespondenceDefinition
from whyqd.core.crosswalk import CrosswalkDefinition
from whyqd.core.termlist import TermListDefinition
from whyqd.crud import CRUDAction
from whyqd.models import ActionEntryModel, ActionScriptModel, CrosswalkModel, CrosswalkReportModel
from whyqd.parsers.correspondence import CorrespondenceParser
from whyqd.parsers.script import ScriptParser


class ScriptLine(BaseModel):
    """An action as it is given: its script, and the rows or columns it reads where they are named apart from it."""

    script: str
    rows: str | None = None
    index: str | None = None
    columns: str | None = None

    @classmethod
    def read(cls, line: str) -> ScriptLine:
        """An action from a line of a file, its options after it as on the command line."""
        given = {}
        while found := PythonPatterns.SCRIPT_OPTION.search(line):
            given[found.group(1)] = found.group(2)
            line = line[: found.start()]
        return cls(script=line.strip(), **given)

    def written(self, *, source: DataSourceDefinition | None) -> str:
        """The whole script, its rows as row indexes and its columns by name.

        Raises:
          ValueError: For more than one of them, for rows or columns with no data source to find them in, or for any it
            does not have.
        """
        given = [name for name in ("rows", "index", "columns") if getattr(self, name) is not None]
        if not given:
            return self.script
        if len(given) > 1:
            raise ValueError(
                "Name what an action reads once: by `--rows`, `--index`, or `--columns`. [whyqd:action-reads]"
            )
        parser = ScriptParser()
        if self.index is not None:
            # It loads Polars, which a command that only reads definitions does without
            from whyqd.sources.address import AddressParser

            spans = AddressParser().spans(text=self.index)
            return parser.sourced(script=self.script, rows=[key for a, b in spans for key in range(a, b + 1)])
        if source is None:
            raise ValueError(
                f"`--{given[0]}` names what a file holds, so name its data source in `--data`. [whyqd:action-reads]"
            )
        if self.rows is not None:
            return parser.sourced(script=self.script, rows=source.row_index(rows=self.rows))
        return parser.sourced(script=self.script, names=source.column_names(letters=self.columns))


class PlacedAction(BaseModel):
    """One action of a crosswalk, by its place."""

    action: int = Field(..., description="Its place among the crosswalk's actions, from 0, as a message names it.")
    script: str = Field(..., description="Its script.")
    reason: str | None = Field(None, description="Why it holds, where that was given.")


class Actions(BaseModel):
    """A crosswalk's actions, in the order they run."""

    crosswalk: str = Field(..., description="The crosswalk's name.")
    actions: list[PlacedAction] = Field(..., description="The actions a command lists or added.")


class Valid(BaseModel):
    """A crosswalk with no error."""

    valid: str = Field(..., description="The crosswalk's name.")
    actions: int = Field(..., description="How many actions it has.")


def listed_actions(model: CrosswalkModel, *, only: list[ActionScriptModel] | None = None) -> Actions:
    """A crosswalk's actions, or those of them in `only`, each by its place."""
    chosen = None if only is None else {action.uuid for action in only}
    return Actions(
        crosswalk=model.name,
        actions=[
            PlacedAction(action=place, script=action.script, reason=action.reason.comment if action.reason else None)
            for place, action in enumerate(model.actions)
            if chosen is None or action.uuid in chosen
        ],
    )


def actions_text(found: Actions) -> str:
    """Actions for a person, a line each, a long one whole, since an action is corrected from its script."""
    if not found.actions:
        return f"`{found.crosswalk}` has no actions."
    return "\n".join(f"{s.action}  {s.script}{f'  # {s.reason}' if s.reason else ''}" for s in found.actions)


@click.group(cls=Group)
def crosswalk() -> None:
    """Write the actions that take a source schema's fields to a destination schema's."""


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
@referencing
def crosswalk_new(
    origin: Path,
    destination: Path,
    name: str | None,
    output: Path,
    replace: bool,
    references: References,
    as_json: bool,
) -> None:
    """Start a crosswalk, with no actions, from a source schema to a destination schema.

    The crosswalk holds a copy of both, so a schema changed afterwards is given to it again by `crosswalk set`.
    """

    def call() -> Actions:
        path = terminal.output(output, replace=replace)
        definition = CrosswalkDefinition(
            crosswalk={"name": name or path.stem},
            schema_source=origin,
            schema_destination=destination,
            **references.every(),
        )
        definition.save(path=path)
        return listed_actions(definition.get)

    terminal.run(call, as_json=as_json, render=lambda made: f"Wrote {output}, with no actions.")


@crosswalk.command("set")
@click.argument("file", type=SAVED)
@click.option("--source", "origin", type=SAVED, help="The source schema, a saved file.")
@click.option("--destination", type=SAVED, help="The destination schema, a saved file.")
@AS_JSON
@referencing
def crosswalk_set(
    file: Path, origin: Path | None, destination: Path | None, references: References, as_json: bool
) -> None:
    """Give the crosswalk FILE a schema again, after the schema's own file has changed, and keep its actions.

    The crosswalk holds a copy of each schema. Its actions are read against the new one, and an action that no longer
    fits is an error, leaving FILE as it was.
    """
    if not (origin or destination):
        raise click.UsageError("Give `--source`, `--destination`, or both.")

    def call() -> Actions:
        # A schema given is laid over the stored copy, which would keep what the new one leaves out
        held = saved_crosswalk(file)
        if origin:
            held.schemaSource = None
        if destination:
            held.schemaDestination = None
        definition = CrosswalkDefinition(
            crosswalk=held, schema_source=origin, schema_destination=destination, **references.every()
        )
        definition.save(path=file)
        return listed_actions(definition.get)

    terminal.run(call, as_json=as_json, render=lambda made: f"Wrote {file}, its {len(made.actions)} actions kept.")


@crosswalk.command("add")
@click.argument("file", type=SAVED)
@click.argument("script", required=False)
@click.option(
    "--file",
    "scripts",
    type=click.File("r", encoding="utf-8-sig"),
    help="Add every action of this text file, an action a line, in order, in place of SCRIPT.",
)
@click.option(
    "--rows", help="The rows the action names, as the file numbers them, such as `1:15,145:181`; with `--data`."
)
@click.option(
    "--index", help="The rows the action names, as whyqd numbers them, from 0 after the header, such as `0:14`."
)
@click.option("--columns", help="The columns the action reads, by their letters, such as `E:BL`; with `--data`.")
@DATA
@click.option("--before", type=click.IntRange(min=0), help="Add it before the action at this place, and not last.")
@click.option("--reason", help="Why the action holds, kept with it.")
@click.option(
    "--policy",
    type=click.File("r", encoding=settings.FILE_ENCODING),
    help="A JSON file saying how to read the text the action builds, for `UNITE`, `NEW`, or `SEPARATE`.",
)
@click.option(
    "--correspondence",
    type=SAVED,
    help="For `CATEGORISE > 'destination' < 'source'`, the saved correspondence that maps its terms, which it references.",
)
@click.option(
    "--correspondence-source",
    metavar="PATH",
    help="Where the correspondence is kept, for its reference; its IRI if not given, or for a private one its file.",
)
@AS_JSON
@referencing
def crosswalk_add(
    file: Path,
    script: str | None,
    scripts: Any,
    rows: str | None,
    index: str | None,
    columns: str | None,
    data: Path | None,
    before: int | None,
    reason: str | None,
    policy: Any,
    correspondence: Path | None,
    correspondence_source: str | None,
    references: References,
    as_json: bool,
) -> None:
    """Add an action to the crosswalk FILE: SCRIPT, or every action of a text file by `--file`. `crosswalk actions`
    lists the actions there are.

    SCRIPT is one argument, so put it in double quotes: "RENAME > 'name' < ['Name']". A shell reads `$`, a backtick, a
    double quote, and `%` inside them, and may run what a backtick holds: put an action naming a column that holds any
    of those in a file. Never copy such a name into a command from a file you did not write.

    An action naming many rows or columns is written up to them, and they are named apart:

    \b
        whyqd crosswalk add rates.crosswalk "DELETE_ROWS" --rows 1:15,145:181 --data rates.data
        whyqd crosswalk add rates.crosswalk "PIVOT_LONGER > ['year', 'value']" --columns E:BL --data rates.data

    In a `--file`, those options follow an action on its line. A blank line is passed over, and one starting with `#`.
    An action with an error names its line, and none is added.

    An error naming a category lists its field's others, or of many the nearest, which may be cells of the data.
    """
    if (script is None) == (scripts is None):
        raise click.UsageError("Give SCRIPT, or a file of actions by `--file`.")
    if scripts and any(given is not None for given in (rows, index, columns, reason, policy, correspondence)):
        raise click.UsageError(
            "With `--file`, name rows and columns on each action's line; it takes no reason, policy, or correspondence."
        )

    def call() -> Actions:
        source = DataSourceDefinition(source=data) if data else None
        given, referenced = references.every(), None
        if correspondence:
            held = CorrespondenceDefinition(source=correspondence)
            given["correspondences"].append(held)
            referenced = held.reference(source=correspondence_source or held.get.iri or str(correspondence))
        definition = CrosswalkDefinition(crosswalk=file, **given)
        lines = [(None, ScriptLine(script=script or "", rows=rows, index=index, columns=columns))]
        if scripts:
            lines = [
                (number, ScriptLine.read(line))
                for number, line in enumerate(scripts.read().splitlines(), 1)
                if line.strip() and not line.lstrip().startswith("#")
            ]
        added = []
        for place, (number, line) in enumerate(lines):
            try:
                term = ActionScriptModel(
                    script=line.written(source=source),
                    reason={"comment": reason} if reason else None,
                    policy=json.load(policy) if policy else None,
                    correspondence=referenced,
                )
                definition.actions.add(term=term, before=None if before is None else before + place)
            except ValueError as error:
                raise ValueError(script_error(error, line=number)) from error
            added.append(term)
        definition.save(path=file)
        if referenced:
            references.owed(by=file, copy=correspondence, parser=CorrespondenceParser(), reference=referenced)
        return listed_actions(definition.get, only=added)

    terminal.run(
        call, as_json=as_json, render=lambda made: f"Added:\n{actions_text(made)}" if made.actions else "No actions."
    )


def script_error(error: ValueError, *, line: int | None) -> str:
    """The error in an action's script, with its line in a file of actions, or, for a field not found in an action
    given to a shell, what the shell may have done."""
    message = terminal.message(error)
    coded = PythonPatterns.MESSAGE.match(message)
    if not coded:
        return message
    text, code = coded.groups()
    if line is not None:
        text = f"Line {line}: {text}"
    elif code == "field-unknown":
        text += " If it is right as you typed it, a shell may have changed it: add the action by `--file`."
    return f"{text} [whyqd:{code}]"


@crosswalk.command("show")
@click.argument("file", type=SAVED)
@AS_JSON
def crosswalk_show(file: Path, as_json: bool) -> None:
    """List the actions of the crosswalk FILE, in the order they run, each by its place from 0."""

    def call() -> Actions:
        return listed_actions(saved_crosswalk(file))

    terminal.run(call, as_json=as_json, render=actions_text)


def saved_crosswalk(path: Path) -> CrosswalkModel:
    """A saved crosswalk as it stands, its actions unread, so one with an invalid action can still be listed
    and mended."""
    return CrosswalkDefinition().definitions.build(kind=CrosswalkModel, source=path)


@crosswalk.command("remove")
@click.argument("file", type=SAVED)
@click.argument("place", type=click.IntRange(min=0), metavar="ACTION")
@AS_JSON
@referencing
def crosswalk_remove(file: Path, place: int, references: References, as_json: bool) -> None:
    """Remove an action of the crosswalk FILE. ACTION is its place, from 0, as `crosswalk show` lists it.

    Each action after it moves up one.
    """

    def call() -> Actions:
        count = len(saved_crosswalk(file).actions)
        if place >= count:
            raise ValueError(CRUDAction.absent(place=place, count=count))
        definition = CrosswalkDefinition()
        definition.set(crosswalk=file, drop=[place], **references.every())
        definition.save(path=file)
        return listed_actions(definition.get)

    terminal.run(call, as_json=as_json, render=actions_text)


@crosswalk.command("validate")
@click.argument("file", type=SAVED)
@DATA
@AS_JSON
@referencing
def crosswalk_validate(file: Path, data: Path | None, references: References, as_json: bool) -> None:
    """Raise an error unless the crosswalk FILE is valid: every action reads, and every required field is built.

    With `--data`, the rows its actions name are checked too, and the source terms of any correspondence it references,
    which a error may list from the data. `crosswalk diagnose` gives every error at once.
    """

    def call() -> Valid:
        definition = CrosswalkDefinition(crosswalk=file, **references.every())
        definition.validate(data_source=data)
        return Valid(valid=definition.get.name, actions=len(definition.get.actions))

    terminal.run(call, as_json=as_json, render=lambda found: f"`{found.valid}` is valid: {found.actions} actions.")


@crosswalk.command("diagnose")
@click.argument("file", type=SAVED)
@DATA
@click.option("--propose", is_flag=True, help="Also propose what would mend an action; nothing is applied.")
@click.option(
    "--moving-to",
    type=SAVED,
    multiple=True,
    help="Another version of a term list a field references, saved: say which actions name a term it changes."
    + LIST_HELP,
)
@AS_JSON
@referencing
def crosswalk_diagnose(
    file: Path, data: Path | None, propose: bool, moving_to: tuple[Path, ...], references: References, as_json: bool
) -> None:
    """Report every error of the crosswalk FILE at once, each with its action, changing nothing.

    An error in a category lists its field's others, or of many the nearest, and with `--data` the source terms a
    correspondence does not map: either may be cells of the data.

    Before a field references a term list's next version, `--moving-to` reads each action in it: a term it removes, or a
    label it changes, is an error, and a term it retires a warning.
    """

    def moving() -> dict[str, TermListDefinition]:
        lists = [TermListDefinition(source=path) for path in moving_to]
        model = saved_crosswalk(file)
        fields = [f for s in (model.schemaSource, model.schemaDestination) if s for f in s.fields if f.termList]
        # A private list has no IRI to be told by, so it is the one referenced where a single list is
        private = {f.termList.source for f in fields}
        return {t.get.iri or (next(iter(private)) if len(private) == 1 else t.get.name): t for t in lists}

    def render(report: CrosswalkReportModel) -> str:
        lines = [
            f"{f.kind.capitalize()}{'' if f.action is None else f', action {f.action}'}: {f}" for f in report.findings
        ]
        # An action to leave out is proposed by its place alone, and a term by the one to name in its action
        lines += [
            f"Proposed, action {p.value}: remove it."
            if p.action is None
            else f"Proposed, action {p.action}: name `{p.value}`."
            for p in report.proposals
        ]
        return "\n".join(lines) or f"`{report.name}` has no error."

    terminal.run(
        lambda: CrosswalkDefinition().diagnose(
            crosswalk=file, data_source=data, propose=propose, moving_to=moving(), **references.every()
        ),
        as_json=as_json,
        render=render,
    )


@crosswalk.command("actions")
@click.argument("name", required=False)
@AS_JSON
def crosswalk_actions(name: str | None, as_json: bool) -> None:
    """List the actions a crosswalk may use, or describe one, NAME, with its template and examples."""

    def call() -> list[ActionEntryModel]:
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

    terminal.run(call, as_json=as_json, render=render)
