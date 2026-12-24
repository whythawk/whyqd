# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd termlist` and `whyqd correspondence` commands."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import click
from click.core import ParameterSource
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
    matching: int | None = Field(None, description="How many contain the text requested, if any.")
    terms: list[TermModel] = Field(..., description="The terms shown, up to the limit.")


class ShownCorrespondence(BaseModel):
    """A correspondence: which version of what it is, and its mappings."""

    name: str = Field(..., description="The correspondence's name.")
    iri: str | None = Field(None, description="Its IRI, where it is published.")
    release: str = Field(..., description="Its version.")
    onto: str = Field(..., description="The term list or schema it maps to, by its location.")
    count: int = Field(..., description="How many mappings it has.")
    matching: int | None = Field(None, description="How many contain the text requested, if any.")
    mappings: list[MappingModel] = Field(..., description="The mappings shown, up to the limit.")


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
    help="The folder to store it in. By default, the one `WHYQD_STORE` specifies, where every command looks for it.",
)
RELEASE = click.option(
    "--release", required=True, help=("Its version, which a reference specifies, such as `2026-12`.")
)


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
    """Save versioned lists of terms, from which fields derive their categories.

    A schema references a term list by its version, and does not contain it. Every command that imports the schema, or a
    crosswalk created with it, therefore needs the term list too. Store a copy once by `store`, and every command finds
    it, or specify it for one command by `--reference`.
    """


@termlist.command("derive")
@click.argument("file", type=SAVED)
@click.option(
    "--root", "roots", multiple=True, metavar="IRI", help="Include only this term and those below it." + LIST_HELP
)
@click.option("--iri", help="The ontology or concept scheme to derive from, if FILE contains several.")
@click.option("--release", help="The term list's version, if FILE does not state one.")
@click.option("--name", help="The term list's name. Its title by default.")
@click.option("--language", default=OntologyParser.LANGUAGE, show_default=True, help="The language of its labels.")
@click.option(
    "--notation",
    help="The system of its codes, if each term has a code in several, such as `ISO_3166_1_ALPHA_3`.",
)
@click.option("--media-type", help="FILE's media type, such as `text/turtle`, if its name does not indicate it.")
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
    notation: str | None,
    media_type: str | None,
    output: Path | None,
    replace: bool,
    as_json: bool,
) -> None:
    """Derive a term list from FILE, an ontology in OWL or a concept scheme in SKOS, as its publisher wrote it.

    It needs the `rdf` extra. The term list is saved as FILE's name ending in `.termlist`, unless `--output` specifies
    another.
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
            notation=notation,
        )
        definition.save(path=path)
        return Made(written=str(path), release=definition.get.release, count=len(definition.get.terms))

    terminal.run(call, as_json=as_json, render=made_text)


@termlist.command("show")
@click.argument("file", type=SAVED)
@MATCHING
@LIMIT
@click.option("--all", "every", is_flag=True, help="Show every term, and each label whole.")
@AS_JSON
@click.pass_context
def termlist_show(
    context: click.Context, file: Path, matching: str | None, limit: int, every: bool, as_json: bool
) -> None:
    """Show the terms of FILE, a saved term list: the code or IRI of each, its label, and whether it is retired."""
    if every and context.get_parameter_source("limit") is not ParameterSource.DEFAULT:
        raise click.UsageError("Specify `--limit` or `--all`, not both.")

    def call() -> ShownList:
        model = TermListDefinition(source=file).get
        kept = [t for t in model.terms if holds(matching, t.label, t.code, t.iri)]
        return ShownList(
            name=model.name,
            iri=model.iri,
            release=model.release,
            count=len(model.terms),
            matching=None if matching is None else len(kept),
            terms=kept if every else kept[:limit],
        )

    def render(shown: ShownList) -> str:
        rows = [[t.identifier, t.label, "retired" if t.deprecated else ""] for t in shown.terms]
        asked = shown.count if shown.matching is None else shown.matching
        head = f"{shown.name} {shown.release}: {shown.count} terms" + (
            "" if shown.matching is None else f", {asked} matching"
        )
        text = f"{head}.\n{terminal.table(['Term', 'Label', ''], rows, whole=every)}"
        if every:
            return text
        named = {0: ("term", "terms"), 1: ("label", "labels")}
        return text + terminal.left(asked, len(rows), whole=True) + terminal.cut(rows, named=named)

    terminal.run(call, as_json=as_json, render=render)


@termlist.command("changes")
@click.argument("was", type=SAVED)
@click.argument("now", type=SAVED)
@AS_JSON
def termlist_changes(was: Path, now: Path, as_json: bool) -> None:
    """List each term that differs between two versions of a term list: WAS, the one referenced, and NOW.

    A term is retired, removed, relabelled, or added. `crosswalk diagnose --moving-to` reports the actions affected.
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
    """Store a copy of FILE, a saved term list, by its checksum, so that a definition referencing it finds it."""
    terminal.run(
        lambda: kept(TermListDefinition(source=file), directory=directory), as_json=as_json, render=stored_text
    )


@click.group(cls=Group)
def correspondence() -> None:
    """Save versioned mappings of source terms to a term list, or of columns to a schema.

    A crosswalk action references a correspondence as a schema references a term list. Store a copy once by `store`, or
    specify it for one command by `--reference`.
    """


NAME_OUTPUT = click.option("--name", help="Its name. Its file's name by default.")


def save_correspondence(
    definition: CorrespondenceDefinition, *, path: Path, name: str | None, findings: list[FindingModel]
) -> Made:
    """Write a correspondence a command made, named, and say what it holds."""
    definition.get.name = name or path.stem
    definition.save(path=path)
    return Made(
        written=str(path), release=definition.get.release, count=len(definition.get.mappings), findings=findings
    )


@correspondence.command("new")
@click.option(
    "--term-list", "listed", type=SAVED, required=True, help="The term list to map source terms to, a saved file."
)
@RELEASE
@NAME_OUTPUT
@REQUIRED_OUTPUT
@REPLACE
@AS_JSON
def correspondence_new(
    listed: Path, release: str, name: str | None, output: Path, replace: bool, as_json: bool
) -> None:
    """Create a correspondence, with no mappings, from source terms to a term list.

    Add each mapping by `correspondence add`. To create one from a crosswalk that already assigns the terms, use
    `correspondence derive`.
    """

    def call() -> Made:
        path = terminal.output(output, replace=replace)
        term_list = TermListDefinition(source=listed)
        onto = term_list.reference(source=term_list.get.iri or str(listed))
        definition = CorrespondenceDefinition(
            source={"name": name or path.stem, "release": release, "object": onto, "mappings": []}
        )
        return save_correspondence(definition, path=path, name=name, findings=[])

    terminal.run(call, as_json=as_json, render=lambda made: f"Wrote {made.written}, with no mappings.")


@correspondence.command("derive")
@click.argument("crosswalk_file", type=SAVED, metavar="CROSSWALK")
@click.option(
    "--field",
    help=("A destination field that references a term list, to map its source terms. By default, columns are mapped."),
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
    """Derive a correspondence from the actions of CROSSWALK, for use with the next source.

    With `--field`, it maps each source term that a `CATEGORISE` action assigns to a destination term. Without it, it
    maps each source column that an action assigns to a destination field. An action that reads several columns together
    is left out, and reported.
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
@click.option("--data", type=SAVED, help="A saved data source, for the terms of one column. Needs `--column`.")
@click.option("--column", help="The column whose source terms to map.")
@click.option("--schema", "schema_file", type=SAVED, help="A saved schema, to map its column names instead.")
@click.option(
    "--match",
    type=click.Choice([match.value for match in TermMatch]),
    default=TermMatch.EXACT.value,
    show_default=True,
    help="How a source term may differ from a mapped one: not at all, in case, or in case and punctuation.",
)
@click.option("--source", "kept", metavar="PATH", help="FILE's location, for its reference. Its path by default.")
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
    """Propose mappings for the terms of a new source from FILE, a correspondence created for another, and save them.

    Review the proposal before you use it. It changes no crosswalk. Source terms with no mapping are listed, so `--data`
    prints cells of the data.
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
@click.option("--source-term", help="The source term to map.")
@click.option(
    "--to", "target", metavar="TERM", help=("The destination term, by its IRI, or by its code in a private list.")
)
@click.option(
    "--no-term",
    is_flag=True,
    help=("Specify instead that it has no destination term, so its rows have the field's default."),
)
@click.option(
    "--predicate", default=MappingModel.EXACT, show_default=True, help="How the two relate, such as `skos:broadMatch`."
)
@click.option("--reason", help="The reason for the mapping, saved with it.")
@click.option(
    "--mappings",
    type=click.File("r", encoding=settings.FILE_ENCODING),
    help="A JSON file of mappings to add, in the form `describe --definition correspondence` describes.",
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
    """Add a mapping to FILE, a saved correspondence, or several by `--mappings`, and save it as its next version.

    If a transform fails on an unmapped term, map it to a destination term, or specify that it has none. An action that
    references FILE still references the version before, so replace it.

    A mapping you add replaces one that `correspondence propose` proposed for the same source term, if you have not
    reviewed it.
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


@correspondence.command("review")
@click.argument("file", type=SAVED)
@click.option(
    "--source-term",
    "source_terms",
    multiple=True,
    help="A source term, or column name, whose proposed mapping you accept." + LIST_HELP,
)
@click.option("--all", "every", is_flag=True, help="Accept every proposed mapping.")
@RELEASE
@AS_JSON
def correspondence_review(file: Path, source_terms: tuple[str, ...], every: bool, release: str, as_json: bool) -> None:
    """Accept proposed mappings in FILE, a saved correspondence that `correspondence propose` created, once you have reviewed
    them, and save it as its next version.

    No action is derived from a proposed mapping until it is accepted. Correct a wrong one first, by `correspondence add`,
    and accept only those the wrangler has confirmed.
    """
    if bool(source_terms) == every:
        raise click.UsageError("Specify each `--source-term` to accept, or `--all`.")

    def call() -> Made:
        definition = CorrespondenceDefinition(source=file)
        definition.review(release=release, source_terms=None if every else source_terms)
        definition.save(path=file)
        return Made(written=str(file), release=release, count=len(definition.get.mappings))

    terminal.run(call, as_json=as_json, render=made_text)


@correspondence.command("show")
@click.argument("file", type=SAVED)
@MATCHING
@LIMIT
@AS_JSON
def correspondence_show(file: Path, matching: str | None, limit: int, as_json: bool) -> None:
    """Show the mappings of FILE, a saved correspondence: each source term or column, what it maps to, and how the two
    relate.

    Source terms are cells of the data.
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
    """Report the terms of COLUMN, in the saved data source DATA, that FILE, a saved correspondence, does not map to one
    destination term.

    An unmapped term makes a transform fail. One that the correspondence specifies as having no term does not. Prints
    cells of the data.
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
    """Store a copy of FILE, a saved correspondence, by its checksum, so that an action referencing it finds it."""
    terminal.run(
        lambda: kept(CorrespondenceDefinition(source=file), directory=directory), as_json=as_json, render=stored_text
    )
