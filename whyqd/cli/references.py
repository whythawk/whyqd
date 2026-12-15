# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd termlist` and `whyqd correspondence` commands."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import click
from pydantic import BaseModel, Field

from whyqd.cli.options import (
    AS_JSON,
    LIMIT,
    LIST_HELP,
    MATCHING,
    OUTPUT,
    REPLACE,
    REQUIRED_OUTPUT,
    SAVED,
    References,
    referencing,
    holds,
)
from whyqd.cli.sources import column_terms
from whyqd.cli.terminal import NOTHING, Group, terminal
from whyqd.config.patterns import PythonPatterns
from whyqd.config.settings import settings
from whyqd.core import SchemaDefinition
from whyqd.core.correspondence import CorrespondenceDefinition
from whyqd.core.crosswalk import CrosswalkDefinition
from whyqd.core.termlist import TermListDefinition
from whyqd.dtypes import TermMatch
from whyqd.models import FindingModel, MappingModel, TermModel
from whyqd.sources.ontology import OntologyParser


class ShownList(BaseModel):
    """A term list: which version of what it is, and its terms."""

    name: str = Field(..., description="The list's name.")
    iri: str | None = Field(None, description="Its IRI, where it is published.")
    release: str = Field(..., description="Its version.")
    count: int = Field(..., description="How many terms it has.")
    matching: int | None = Field(None, description="How many hold the text asked for, where one was.")
    terms: list[TermModel] = Field(..., description="The terms shown, up to the limit asked for.")


class ShownCorrespondence(BaseModel):
    """A correspondence: which version of what it is, and its mappings."""

    name: str = Field(..., description="The correspondence's name.")
    iri: str | None = Field(None, description="Its IRI, where it is published.")
    release: str = Field(..., description="Its version.")
    onto: str = Field(..., description="The list or the schema it maps onto, by where it is.")
    count: int = Field(..., description="How many mappings it has.")
    matching: int | None = Field(None, description="How many hold the text asked for, where one was.")
    mappings: list[MappingModel] = Field(..., description="The mappings shown, up to the limit asked for.")


class Made(BaseModel):
    """A term list or a correspondence a command wrote."""

    written: str = Field(..., description="The file written.")
    release: str = Field(..., description="Its version.")
    count: int = Field(..., description="How many terms or mappings it has.")
    findings: list[FindingModel] = Field([], description="What was left out of it, and why.")


class Stored(BaseModel):
    """A copy kept for definitions that reference it."""

    stored: str = Field(..., description="The copy's file, named by its checksum.")


DIRECTORY = click.option(
    "--directory",
    type=click.Path(file_okay=False, path_type=Path),
    help="The folder to keep it in; the one `WHYQD_STORE` names if not given, where every command looks for it.",
)
RELEASE = click.option("--release", required=True, help="Its version, which a reference names, such as `2026-12`.")


def made_text(made: Made) -> str:
    """What was written, after what was left out."""
    return "\n".join(
        [*(f"{f.kind.capitalize()}: {f}" for f in made.findings), f"Wrote {made.written}, {made.count} in all."]
    )


def stored_text(stored: Stored) -> str:
    """Where a copy was kept."""
    return f"Stored as {stored.stored}."


def findings_text(findings: list[FindingModel]) -> str:
    """Each finding on a line."""
    return "\n".join(terminal.findings(findings)) or NOTHING


def kept(definition: TermListDefinition | CorrespondenceDefinition, *, directory: Path | None) -> Stored:
    """Hold a copy, saying on standard error where a command would not look for it."""
    path = definition.store(directory=directory)
    if not settings.WHYQD_STORE or path.parent.resolve() != Path(settings.WHYQD_STORE).resolve():
        click.echo(
            f"Note: commands look only in the folder the environment variable `WHYQD_STORE` names. Set it to "
            f"`{path.parent.resolve()}` before the next.",
            err=True,
        )
    return Stored(stored=str(path))


@click.group(cls=Group)
def termlist() -> None:
    """Keep the versioned lists of terms that fields take their categories from.

    A schema references a list by its version and does not hold it, so every command that reads the schema, or a crosswalk
    made with it, needs the list too. `store` keeps a copy once, where every command looks; `--reference` gives it to one.
    """


@termlist.command("derive")
@click.argument("file", type=SAVED)
@click.option("--root", "roots", multiple=True, metavar="IRI", help="Keep only this term's branch." + LIST_HELP)
@click.option("--iri", help="The ontology or concept scheme to read, where FILE holds several.")
@click.option("--release", help="The list's version, where FILE does not state one.")
@click.option("--name", help="The list's name; its title if not given.")
@click.option("--language", default=OntologyParser.LANGUAGE, show_default=True, help="The language of its labels.")
@click.option("--media-type", help="FILE's media type, such as `text/turtle`, where its ending does not say it.")
@OUTPUT
@REPLACE
@AS_JSON
def termlist_derive(
    file: Path,
    roots: tuple[str, ...],
    iri: str | None,
    release: str | None,
    name: str | None,
    language: str,
    media_type: str | None,
    output: Path | None,
    replace: bool,
    as_json: bool,
) -> None:
    """Make a term list from FILE, an ontology in OWL or a concept scheme in SKOS, as its publisher wrote it.

    It needs the `rdf` extra. It is written as FILE's name ending in `.termlist`, unless `--output` names it.
    """

    def call() -> Made:
        path = terminal.output(output or Path(f"{file.stem}.termlist"), replace=replace)
        definition = TermListDefinition()
        definition.derive_model(
            source=file,
            mimetype=media_type,
            release=release,
            roots=list(roots) or None,
            iri=iri,
            name=name,
            language=language,
        )
        definition.save(path=path)
        return Made(written=str(path), release=definition.get.release, count=len(definition.get.terms))

    terminal.run(call, as_json=as_json, render=made_text)


@termlist.command("show")
@click.argument("file", type=SAVED)
@MATCHING
@LIMIT
@AS_JSON
def termlist_show(file: Path, matching: str | None, limit: int, as_json: bool) -> None:
    """Show the terms of FILE, a saved term list: each one's code or IRI, its label, and whether it is retired."""

    def call() -> ShownList:
        model = TermListDefinition(source=file).get
        kept = [t for t in model.terms if holds(matching, t.label, t.code, t.iri)]
        return ShownList(
            name=model.name,
            iri=model.iri,
            release=model.release,
            count=len(model.terms),
            matching=None if matching is None else len(kept),
            terms=kept[:limit],
        )

    def render(shown: ShownList) -> str:
        rows = [[t.identifier, t.label, "retired" if t.deprecated else ""] for t in shown.terms]
        asked = shown.count if shown.matching is None else shown.matching
        head = f"{shown.name} {shown.release}: {shown.count} terms" + (
            "" if shown.matching is None else f", {asked} matching"
        )
        return f"{head}.\n{terminal.table(['Term', 'Label', ''], rows)}{terminal.left(asked, len(rows))}"

    terminal.run(call, as_json=as_json, render=render)


@termlist.command("changes")
@click.argument("was", type=SAVED)
@click.argument("now", type=SAVED)
@AS_JSON
def termlist_changes(was: Path, now: Path, as_json: bool) -> None:
    """List each term that differs between two versions of a list: from WAS, the one referenced, to NOW.

    A term is retired, removed, relabelled, or added. `crosswalk diagnose --moving-to` says which actions that touches.
    """
    terminal.run(
        lambda: TermListDefinition(source=was).changes(to=TermListDefinition(source=now)),
        as_json=as_json,
        render=findings_text,
    )


@termlist.command("store")
@click.argument("file", type=SAVED)
@DIRECTORY
@AS_JSON
def termlist_store(file: Path, directory: Path | None, as_json: bool) -> None:
    """Keep a copy of FILE, a saved term list, under its checksum, so a definition referencing it finds it."""
    terminal.run(
        lambda: kept(TermListDefinition(source=file), directory=directory), as_json=as_json, render=stored_text
    )


@click.group(cls=Group)
def correspondence() -> None:
    """Keep the versioned mappings of a source's terms, or of column names, onto a list's terms or a schema's fields.

    A crosswalk action references one as a schema references a term list, so it too is stored by `store`, or given by `--reference`.
    """


NAME_OUTPUT = click.option("--name", help="Its name; its file's if not given.")


def save_correspondence(
    definition: CorrespondenceDefinition, *, path: Path, name: str | None, findings: list[FindingModel]
) -> Made:
    """Write a correspondence a command made, named, and say what it holds."""
    definition.get.name = name or path.stem
    definition.save(path=path)
    return Made(
        written=str(path), release=definition.get.release, count=len(definition.get.mappings), findings=findings
    )


@correspondence.command("derive")
@click.argument("crosswalk_file", type=SAVED, metavar="CROSSWALK")
@click.option(
    "--field", help="A destination field referencing a term list, for its source terms; its columns if not given."
)
@RELEASE
@NAME_OUTPUT
@REQUIRED_OUTPUT
@REPLACE
@AS_JSON
@referencing
def correspondence_derive(
    crosswalk_file: Path,
    field: str | None,
    release: str,
    name: str | None,
    output: Path,
    replace: bool,
    references: References,
    as_json: bool,
) -> None:
    """Make a correspondence from what the actions of CROSSWALK already say, so the next source can use it.

    With `--field`, each source term its `CATEGORISE` actions assign to a term; without it, each source column an action takes
    to a destination field. An action reading several columns together is left out, and said to be.
    """

    def call() -> Made:
        path = terminal.output(output, replace=replace)
        definition = CorrespondenceDefinition()
        source = CrosswalkDefinition(crosswalk=crosswalk_file, **references.every())
        left = definition.derive_model(crosswalk=source, release=release, field=field)
        return save_correspondence(definition, path=path, name=name, findings=left)

    terminal.run(call, as_json=as_json, render=made_text)


@correspondence.command("propose")
@click.argument("file", type=SAVED)
@click.option("--data", type=SAVED, help="A saved data source, whose column's terms to map; with `--column`.")
@click.option("--column", help="The column whose source terms to map.")
@click.option("--schema", "schema_file", type=SAVED, help="A saved schema, whose column names to map, in their place.")
@click.option(
    "--match",
    type=click.Choice([match.value for match in TermMatch]),
    default=TermMatch.EXACT.value,
    show_default=True,
    help="How far a source term may differ: not at all, in case, or in case and punctuation.",
)
@click.option("--source", "kept", metavar="PATH", help="Where FILE is kept, for its reference; its path if not given.")
@RELEASE
@NAME_OUTPUT
@REQUIRED_OUTPUT
@REPLACE
@AS_JSON
@referencing
def correspondence_propose(
    file: Path,
    data: Path | None,
    column: str | None,
    schema_file: Path | None,
    match: str,
    kept: str | None,
    release: str,
    name: str | None,
    output: Path,
    replace: bool,
    references: References,
    as_json: bool,
) -> None:
    """Propose mappings for a new source's terms from FILE, a correspondence made for another, and write them.

    A proposal is for you to review, and changes no crosswalk. A source term it gives no mapping is listed, so with `--data`
    it prints cells of the data.
    """
    if bool(data and column) == bool(schema_file) or bool(data) != bool(column):
        raise click.UsageError("Give `--data` and `--column`, or `--schema`.")

    def call() -> Made:
        path = terminal.output(output, replace=replace)
        given = CorrespondenceDefinition(source=file)
        if schema_file:
            source_terms: Any = [
                f.name for f in SchemaDefinition(source=schema_file, **references.lists()).fields.get_all()
            ]
        else:
            source_terms, _ = column_terms(data, column)
        definition = CorrespondenceDefinition()
        left = definition.propose_model(
            correspondence=given,
            source_terms=source_terms,
            release=release,
            match=match,
            source=kept or given.get.iri or str(file),
        )
        return save_correspondence(definition, path=path, name=name, findings=left)

    terminal.run(call, as_json=as_json, render=made_text)


@correspondence.command("add")
@click.argument("file", type=SAVED)
@click.option("--source-term", help="A source's term to map.")
@click.option("--to", "target", metavar="TERM", help="The term it maps to, by its IRI, or its code in a private list.")
@click.option(
    "--no-term", is_flag=True, help="Specify instead that it has no term in the list, so its rows take the default."
)
@click.option(
    "--predicate", default=MappingModel.EXACT, show_default=True, help="How the two relate, such as `skos:broadMatch`."
)
@click.option("--reason", help="Why the mapping holds, kept with it.")
@click.option(
    "--mappings",
    type=click.File("r", encoding=settings.FILE_ENCODING),
    help="A JSON file listing mappings to add, each as `describe --definition correspondence` describes one.",
)
@RELEASE
@AS_JSON
def correspondence_add(
    file: Path,
    source_term: str | None,
    target: str | None,
    no_term: bool,
    predicate: str,
    reason: str | None,
    mappings: Any,
    release: str,
    as_json: bool,
) -> None:
    """Add a mapping to FILE, a saved correspondence, or several by `--mappings`, as its next release.

    A source term a run fails on is mapped to a term, or said to have none. An action referencing FILE is given again, as it references
    the release before.
    """
    if bool(mappings) == bool(source_term) or (source_term and bool(target) == no_term):
        raise click.UsageError("Give `--source-term` with `--to` or `--no-term`, or a file of `--mappings`.")

    def call() -> Made:
        definition = CorrespondenceDefinition(source=file)
        added = json.load(mappings) if mappings else []
        if source_term:
            named = MappingModel.NO_TERM if no_term else target
            published = no_term or PythonPatterns.ABSOLUTE_IRI.fullmatch(named)
            added = [
                {
                    "subjectLabel": source_term,
                    "predicate": predicate,
                    "objectId" if published else "objectCode": named,
                    "reason": {"comment": reason} if reason else {},
                }
            ]
        definition.add(mappings=added, release=release)
        definition.save(path=file)
        return Made(written=str(file), release=release, count=len(definition.get.mappings))

    terminal.run(call, as_json=as_json, render=made_text)


@correspondence.command("show")
@click.argument("file", type=SAVED)
@MATCHING
@LIMIT
@AS_JSON
def correspondence_show(file: Path, matching: str | None, limit: int, as_json: bool) -> None:
    """Show the mappings of FILE, a saved correspondence: what each takes, how the two relate, and to what.

    A source's terms are cells of its data.
    """

    def call() -> ShownCorrespondence:
        model = CorrespondenceDefinition(source=file).get
        kept = [m for m in model.mappings if holds(matching, m.subject, m.target)]
        return ShownCorrespondence(
            name=model.name,
            iri=model.iri,
            release=model.release,
            onto=f"{model.object.source} {model.object.version or ''}".strip(),
            count=len(model.mappings),
            matching=None if matching is None else len(kept),
            mappings=kept[:limit],
        )

    def render(shown: ShownCorrespondence) -> str:
        rows = [[m.subject, m.predicate, m.target, m.reason.comment] for m in shown.mappings]
        asked = shown.count if shown.matching is None else shown.matching
        head = f"{shown.name} {shown.release}, onto {shown.onto}: {shown.count} mappings"
        head += "" if shown.matching is None else f", {asked} matching"
        table = terminal.table(["From", "Relation", "To", "Reason"], rows)
        return f"{head}.\n{table}{terminal.left(asked, len(rows))}"

    terminal.run(call, as_json=as_json, render=render)


@correspondence.command("diagnose")
@click.argument("file", type=SAVED)
@click.argument("data", type=SAVED)
@click.argument("column")
@AS_JSON
def correspondence_diagnose(file: Path, data: Path, column: str, as_json: bool) -> None:
    """Say where the source terms of COLUMN, in the saved data source DATA, fall short of FILE, a saved correspondence.

    A source term it does not map fails a run; one it maps to nothing on purpose does not. Prints cells of the data.
    """

    def call() -> list[FindingModel]:
        source_terms, _ = column_terms(data, column)
        return CorrespondenceDefinition(source=file).diagnose(source_terms=source_terms)

    terminal.run(call, as_json=as_json, render=findings_text)


@correspondence.command("store")
@click.argument("file", type=SAVED)
@DIRECTORY
@AS_JSON
def correspondence_store(file: Path, directory: Path | None, as_json: bool) -> None:
    """Keep a copy of FILE, a saved correspondence, under its checksum, so an action referencing it finds it."""
    terminal.run(
        lambda: kept(CorrespondenceDefinition(source=file), directory=directory), as_json=as_json, render=stored_text
    )
