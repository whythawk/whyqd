# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd cite` command."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import click
from pydantic import BaseModel, Field

from whyqd.cli.options import AS_JSON, SAVED
from whyqd.cli.terminal import terminal
from whyqd.models import CitationModel, VersionModel
from whyqd.parsers.definition import DefinitionParser


class Cited(BaseModel):
    """A definition's citation."""

    file: str = Field(..., description="The definition's file.")
    kind: str = Field(..., description="Which kind of definition it is, such as `transform`.")
    citation: CitationModel = Field(..., description="Its citation.")


def cited_text(cited: Cited) -> str:
    """The citation, a line for each field that has a value."""
    fields = cited.citation.model_dump(mode="json", exclude_none=True)
    return "\n".join([f"`{cited.file}`, a {cited.kind}", *(f"  {name}: {value}" for name, value in fields.items())])


def citing(command: Callable) -> Callable:
    """Give a command an option for each field of a citation, described as the model describes it."""
    for name, field in reversed(CitationModel.model_fields.items()):
        command = click.option(f"--{name}", type=int if name == "year" else str, help=field.description)(command)
    return command


@click.command()
@click.argument("file", type=SAVED)
@citing
@AS_JSON
def cite(file: Path, as_json: bool, **fields: Any) -> None:
    """Show the citation of FILE, any saved definition, or change it by the options specified.

    Only what you specify is changed. A citation must have an author and a title.

    Cite a term list or a correspondence before you store it, or reference it. Its citation is part of its content, so
    changing it changes the checksum by which other definitions find it.
    """

    def call() -> Cited:
        definitions = DefinitionParser()
        marked = definitions.formats.marked(source=definitions.load(source=file))
        if not marked:
            raise ValueError(
                f"`{file}` is not a definition of any kind whyqd knows. Specify a saved definition. "
                "[whyqd:definition-source]"
            )
        model = definitions.build(kind=definitions.formats.KINDS[marked[0]], source=file)
        kind = definitions.formats.NAMES[marked[0]]
        specified = {name: value for name, value in fields.items() if value is not None}
        if specified:
            existing = model.citation.model_dump(exclude_none=True) if model.citation else {}
            model.citation = CitationModel(**(existing | specified))
            if "version" in type(model).model_fields:
                model.version.append(VersionModel(description="Update citation."))
            text = definitions.formats.dumps(definitions.formats.write(model=model))
            definitions.save(text=text, path=file)
        if model.citation is None:
            raise ValueError(f"`{file}` has no citation yet. Set it first. [whyqd:citation-none]")
        return Cited(file=str(file), kind=kind, citation=model.citation)

    terminal.run(call, as_json=as_json, render=cited_text)
