# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd crosswalk` commands."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import click
from pydantic import BaseModel, Field

from whyqd.cli.options import (
    AS_JSON,
    DATA,
    LIST_HELP,
    REPLACE,
    SAVED,
    References,
    specified,
    extending,
    quoted,
    referencing,
)
from whyqd.cli.terminal import Group, terminal
from whyqd.config.patterns import PythonPatterns
from whyqd.config.settings import settings
from whyqd.core import DataSourceDefinition
from whyqd.core.correspondence import CorrespondenceDefinition
from whyqd.core.crosswalk import CrosswalkDefinition
from whyqd.core.termlist import TermListDefinition
from whyqd.crud import CRUDAction
from whyqd.dtypes import ExtensionKind
from whyqd.models import ActionEntryModel, ActionScriptModel, CrosswalkModel, CrosswalkReportModel, FindingModel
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
                "Specify what an action reads only once: by `--rows`, `--index`, or `--columns`. [whyqd:action-reads]"
            )
        parser = ScriptParser()
        if self.index is not None:
            # It loads Polars, which a command that only reads definitions does without
            from whyqd.sources.address import AddressParser

            spans = AddressParser().spans(text=self.index)
            return parser.sourced(script=self.script, rows=[key for a, b in spans for key in range(a, b + 1)])
        if source is None:
            raise ValueError(
                (
                    f"`--{given[0]}` specifies part of a file, so specify its data source by `--data`. "
                    "[whyqd:action-reads]"
                )
            )
        if self.rows is not None:
            return parser.sourced(script=self.script, rows=source.row_index(rows=self.rows))
        return parser.sourced(script=self.script, names=source.column_names(letters=self.columns))


class PlacedAction(BaseModel):
    """One action of a crosswalk, by its place."""

    action: int = Field(..., description="Its place among the crosswalk's actions, from 0, as a message refers to it.")
    script: str = Field(..., description="Its script.")
    reason: str | None = Field(None, description="The reason for it, if specified.")


class Actions(BaseModel):
    """A crosswalk's actions, in the order they run."""

    crosswalk: str = Field(..., description="The crosswalk's name.")
    actions: list[PlacedAction] = Field(..., description="The actions a command lists or added.")


class DerivedActions(Actions):
    """The actions a correspondence derived, and what it left out."""

    findings: list[FindingModel] = Field([], description="Each kind of mapping no action was derived from, and why.")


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


EXTENSION_ACTION = extending(ExtensionKind.ACTION)
CORRESPONDENCE_SOURCE = click.option(
    "--correspondence-source",
    metavar="PATH",
    help="The correspondence's location, for its reference. Its IRI by default, or the file of a private one.",
)


@click.group(cls=Group)
def crosswalk() -> None:
    """Define the actions that map a source schema to a destination schema."""


@crosswalk.command("new")
@click.option("--source", "origin", type=SAVED, required=True, help="The source schema, a saved file.")
@click.option("--destination", type=SAVED, required=True, help="The destination schema, a saved file.")
@click.option("--name", help="The crosswalk's name. Its file's name by default.")
@click.option(
    "--output",
    type=click.Path(dir_okay=False, path_type=Path),
    required=True,
    help="The file to write, exactly as named.",
)
@EXTENSION_ACTION
@REPLACE
@AS_JSON
@referencing
def crosswalk_new(
    origin: Path,
    destination: Path,
    name: str | None,
    output: Path,
    extensions: tuple[str, ...],
    replace: bool,
    references: References,
    as_json: bool,
) -> None:
    """Create a crosswalk, with no actions, from a source schema to a destination schema.

    The crosswalk contains a copy of both schemas. If you change either afterwards, update the copy by `crosswalk set`.
    """

    def call() -> Actions:
        path = terminal.output(output, replace=replace)
        using = specified(extensions, kind=ExtensionKind.ACTION, held=[])
        definition = CrosswalkDefinition(
            crosswalk={"name": name or path.stem, "extensions": using},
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
@EXTENSION_ACTION
@AS_JSON
@referencing
def crosswalk_set(
    file: Path,
    origin: Path | None,
    destination: Path | None,
    extensions: tuple[str, ...],
    references: References,
    as_json: bool,
) -> None:
    """Update a schema in the crosswalk FILE, after the schema's own file has changed, or specify an extension action
    it will use, and preserve its actions.

    The crosswalk contains a copy of each schema. Its actions are validated against the new one. If an action no longer
    conforms, the command fails, and FILE is unchanged.
    """
    if not (origin or destination or extensions):
        raise click.UsageError("Specify `--source`, `--destination`, `--extension`, or several.")

    def call() -> Actions:
        # A schema given is laid over the stored copy, which would keep what the new one leaves out
        held = saved_crosswalk(file)
        held.extensions = specified(extensions, kind=ExtensionKind.ACTION, held=held.extensions)
        if origin:
            held.schemaSource = None
        if destination:
            held.schemaDestination = None
        definition = CrosswalkDefinition(
            crosswalk=held, schema_source=origin, schema_destination=destination, **references.every()
        )
        definition.save(path=file)
        return listed_actions(definition.get)

    terminal.run(call, as_json=as_json, render=lambda made: f"Wrote {file}, its {len(made.actions)} actions preserved.")


@crosswalk.command("add")
@click.argument("file", type=SAVED)
@click.argument("script", required=False)
@click.option(
    "--file",
    "scripts",
    type=click.File("r", encoding="utf-8-sig"),
    help="Add every action in this text file, in order, instead of SCRIPT. Write one action per line.",
)
@click.option("--rows", help="The rows the action reads, by their row numbers, such as `1:15,145:181`. Needs `--data`.")
@click.option(
    "--index", help="The rows the action reads, by their row indexes, from 0 after the header, such as `0:14`."
)
@click.option("--columns", help="The columns the action reads, by their letters, such as `E:BL`. Needs `--data`.")
@DATA
@click.option("--before", type=click.IntRange(min=0), help="Add it before the action at this place, instead of last.")
@click.option("--reason", help="The reason for the action, saved with it.")
@click.option(
    "--policy",
    type=click.File("r", encoding=settings.FILE_ENCODING),
    help="A JSON file containing the policy by which to coerce the text that `UNITE`, `NEW`, or `SEPARATE` produces.",
)
@click.option(
    "--correspondence",
    type=SAVED,
    help="For `CATEGORISE > 'destination' < 'source'`, the saved correspondence that maps its terms, to reference.",
)
@CORRESPONDENCE_SOURCE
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
    """Add an action to the crosswalk FILE: SCRIPT, or every action in a text file by `--file`. `crosswalk actions`
    lists the actions available.

    SCRIPT is one argument, so write it in double quotes: "RENAME > 'name' < ['Name']". Inside them, a shell interprets
    `$`, a backtick, a double quote, and `%`, and may run the text between backticks. If a column's name contains any of
    these, write its action in a file. Never copy such a name into a command from a file you did not write.

    For an action that reads many rows or columns, write the script without them, and specify them by an option:

    \b
        whyqd crosswalk add rates.crosswalk "DELETE_ROWS" --rows 1:15,145:181 --data rates.data
        whyqd crosswalk add rates.crosswalk "PIVOT_LONGER > ['year', 'value']" --columns E:BL --data rates.data

    In a file, write these options after the action, on the same line. Blank lines, and lines starting with `#`, are
    ignored. If any action has an error, the error reports its line, and no action is added.

    An error in a category lists the field's other categories, or the nearest of many, which may be cells of the data.
    """
    if (script is None) == (scripts is None):
        raise click.UsageError("Give SCRIPT, or a file of actions by `--file`.")
    if scripts and any(given is not None for given in (rows, index, columns, reason, policy, correspondence)):
        raise click.UsageError(
            "With `--file`, specify rows and columns on each action's line. It accepts no reason, policy, or correspondence."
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


@crosswalk.command("derive")
@click.argument("file", type=SAVED)
@click.option(
    "--correspondence",
    type=SAVED,
    required=True,
    help="A saved column correspondence for the crosswalk's destination schema, whose mappings you have reviewed.",
)
@CORRESPONDENCE_SOURCE
@AS_JSON
@referencing
def crosswalk_derive(
    file: Path, correspondence: Path, correspondence_source: str | None, references: References, as_json: bool
) -> None:
    """Derive a `RENAME` for each column that a column correspondence maps to a destination field, and add it to the
    crosswalk FILE.

    Use it for a new source, once you have proposed its column names from a correspondence by `correspondence propose`,
    and reviewed each mapping. The actions are added last, in the order of the source schema's columns, each with its
    mapping's reason, which references the correspondence.

    A mapping is left out, and reported, if you have not reviewed it, if its column or field has several mappings, if
    its field has categories, which `CATEGORISE` assigns, or if an action already reads its column or writes its field.
    """

    def call() -> DerivedActions:
        definition = CrosswalkDefinition(crosswalk=file, **references.every())
        held = CorrespondenceDefinition(source=correspondence)
        before = len(definition.get.actions or [])
        findings = definition.derive_actions(
            correspondence=held, source=correspondence_source or held.get.iri or str(correspondence)
        )
        definition.save(path=file)
        added = listed_actions(definition.get, only=definition.get.actions[before:])
        return DerivedActions(crosswalk=added.crosswalk, actions=added.actions, findings=findings)

    def render(made: DerivedActions) -> str:
        lines = terminal.findings(made.findings)
        return "\n".join([*lines, f"Added:\n{actions_text(made)}" if made.actions else "No actions derived."])

    terminal.run(call, as_json=as_json, render=render)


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
    """List the actions of the crosswalk FILE, in the order they are performed, each with its place, counted from 0."""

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
    """Remove an action from the crosswalk FILE. ACTION is its place, counted from 0, as `crosswalk show` lists it.

    Each action after it moves up one place.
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
    """Validate the crosswalk FILE: that every action is valid, and that every required field has an action.

    With `--data`, it also validates the rows its actions specify, and the source terms of any correspondence it
    references, so an error may list cells of the data. If the crosswalk is not valid, the command reports the first
    error, and how many there are. `crosswalk diagnose` reports them all.
    """

    def call() -> Valid:
        definition = CrosswalkDefinition(crosswalk=file, **references.every())
        definition.validate(data_source=data)
        return Valid(valid=definition.get.name, actions=len(definition.get.actions))

    terminal.run(call, as_json=as_json, render=lambda found: f"`{found.valid}` is valid: {found.actions} actions.")


@crosswalk.command("diagnose")
@click.argument("file", type=SAVED)
@DATA
@click.option("--propose", is_flag=True, help="Also propose corrections to an action. None is applied.")
@click.option(
    "--moving-to",
    type=SAVED,
    multiple=True,
    help=(
        "Another saved version of a term list that a field references. Reports the actions that use a term it changes."
    )
    + LIST_HELP,
)
@AS_JSON
@referencing
def crosswalk_diagnose(
    file: Path, data: Path | None, propose: bool, moving_to: tuple[Path, ...], references: References, as_json: bool
) -> None:
    """Report every error in the crosswalk FILE, each with its action, and change nothing.

    An error in a category lists the field's other categories, or the nearest of many. With `--data`, the report lists
    the source terms that a correspondence does not map, and those that the source schema does not list. Any of these may
    be cells of the data.

    Before a field references the next version of a term list, `--moving-to` validates each action against that version.
    A term it removes, or whose term label it changes, is an error. A term it retires is a warning.

    With a term correspondence by `--reference`, it reports each source field that no action reads and whose name is a
    term the correspondence maps, such as a column `SSB` for the term `SBR`, with the destination fields that can have
    it. You choose the field. With only one, `--propose` proposes the action that assigns the term, as the command to add
    it.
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
        # An action to leave out is proposed by its place alone, a term by the one to name in its action, and an action
        # to add by the command that adds it
        lines += [
            f"Proposed: whyqd crosswalk add {quoted(str(file))} {quoted(p.value)}"
            if p.setting == "action"
            else f"Proposed, action {p.value}: remove it."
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
    """List the actions available to a crosswalk, or describe the action NAME, with its script template and examples."""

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
        parts = [entry.name, f"  {entry.description}", "", "Script template:", *(f"  {t}" for t in entry.templates)]
        return "\n".join([*parts, "", "Examples:", *(f"  {e}" for e in entry.examples)])

    terminal.run(call, as_json=as_json, render=render)
