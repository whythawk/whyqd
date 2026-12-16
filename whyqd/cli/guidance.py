# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd guide` command."""

from __future__ import annotations

from pathlib import Path

import click
from pydantic import BaseModel, Field

from whyqd.cli.options import AS_JSON
from whyqd.cli.terminal import terminal
from whyqd.config.settings import settings


class Topic(BaseModel):
    """One topic of the guide, as `guide TOPIC` prints it."""

    name: str = Field(..., description="Its name, as `guide TOPIC` accepts it.")
    title: str = Field(..., description="Its heading.")
    text: str | None = Field(None, description="Its text, where this topic alone was asked for.")


class Guide(BaseModel):
    """The guide to the command line, and the topics it goes on to."""

    name: str = Field(..., description="The guide's name.")
    description: str = Field(..., description="What the guide is for, and when to read it.")
    topics: list[Topic] = Field(..., description="Each topic, read when it is needed.")


GUIDE = Path(__file__).resolve().parents[1] / "guide" / "wrangling-data"
MAIN = GUIDE / "SKILL.md"
REFERENCES = GUIDE / "references"
TOPICS = sorted(path.stem for path in REFERENCES.glob("*.md"))


def topic(name: str) -> Topic:
    """A topic by its file's name, titled by the heading it opens with."""
    text = (REFERENCES / f"{name}.md").read_text(encoding=settings.FILE_ENCODING)
    return Topic(name=name, title=text.partition("\n")[0].removeprefix("# "), text=text)


def index() -> Guide:
    """The guide's name and purpose, from the `key: value` lines that head it, and its topics without their text."""
    text = MAIN.read_text(encoding=settings.FILE_ENCODING)
    head = dict(line.split(": ", 1) for line in text.split("---")[1].strip().splitlines())
    return Guide(**head, topics=[topic(name).model_copy(update={"text": None}) for name in TOPICS])


@click.command()
@click.argument("name", metavar="[TOPIC]", required=False, type=click.Choice(TOPICS))
@click.option(
    "--path", "where", is_flag=True, help=("Print the folder containing the guide's files, from which to install them.")
)
@AS_JSON
def guide(name: str | None, where: bool, as_json: bool) -> None:
    """Print the guide to these commands, or one TOPIC of it, such as `guide actions`.

    It describes what to ask the person whose data it is, which command performs each part of a transform, how to
    validate the output, and which commands print cells of the data. With `--json`, it prints the guide's name,
    description, and topics, or the TOPIC and its text.
    """
    if where:
        click.echo(GUIDE)
        return
    terminal.run(
        lambda: topic(name) if name else index(),
        as_json=as_json,
        render=lambda found: found.text if name else MAIN.read_text(encoding=settings.FILE_ENCODING),
    )
