# SPDX-License-Identifier: BSD-3-Clause
"""Writes the documentation's pages of commands from each command's own help, so that neither drifts from the other.

    python -m tools.command_pages

Run it from the repository's root after a command's help changes. `tests/test_command_pages.py` fails until you do.
"""

import inspect
from collections.abc import Iterator
from pathlib import Path

import click

from whyqd.cli import whyqd
from whyqd.cli.terminal import summary

DIRECTORY = Path(__file__).resolve().parent.parent / "docs" / "commands"
NAME = "whyqd"
INDEX = "index.md"
NOTE = "<!-- Written by `python -m tools.command_pages` from each command's help: change the help, then run it again. -->\n"
# Options that every command has, described once
SHARED = {"--help", "--json"}
OPENING = """# Commands

`whyqd` does at the command line what the library does in Python. Every definition is a file, and nothing else is saved
between one command and the next, so the same commands always produce the same output.

[Installation](../installation.md#the-command-line) describes how to install it. The [workflow](../workflow/import.md)
shows the commands in use, in its **Command line** tabs.

## Every command
"""
SHARES = """## What the commands share

- `--help` describes the command, and every option it has.
- `--json` prints the result as JSON, for a program to read. `whyqd describe` describes what each command prints.
- **An existing file is not overwritten** unless you add `--replace`.
- **Source data are never changed.**

A schema or a crosswalk that references a term list, or a correspondence, needs it every time. Store a copy in the folder
that `WHYQD_STORE` specifies, as [Installation](../installation.md#settings) describes, or specify it for one command
with `--reference`.

## How a command ends

| Exit code | Means |
|---|---|
| 0 | It succeeded, though it may have printed warnings |
| 1 | The data, a definition, or an action has an error. Nothing was saved |
| 2 | The command is not written correctly |
| 3 | An extra, or an extension, is not installed. The error says which |
| 4 | A file is not the one recorded, as it has changed since |

An error describes what to do, and ends with a code, such as `[whyqd:category-unknown]`.
"""


def leaves(command: click.Command, path: tuple[str, ...]) -> Iterator[tuple[tuple[str, ...], click.Command]]:
    """Each command that does something, with its path."""
    if not isinstance(command, click.Group):
        yield path, command
        return
    for name in command.commands:
        yield from leaves(command.commands[name], (*path, name))


def text(command: click.Command) -> str:
    """A command's help as Markdown, without Click's mark for lines it is not to wrap."""
    return inspect.cleandoc(command.help or "").replace("\b\n", "").strip()


def section(path: tuple[str, ...], command: click.Command) -> str:
    """One command: how it is written, its help, and its options."""
    context = click.Context(command, info_name=" ".join((NAME, *path)))
    usage = " ".join([context.info_name, *command.collect_usage_pieces(context)])
    parts = [f"## `{' '.join(path)}`", text(command), f"```text\n{usage}\n```"]
    records = [
        record
        for param in command.get_params(context)
        if isinstance(param, click.Option) and not SHARED & set(param.opts)
        if (record := param.get_help_record(context))
    ]
    if records:
        rows = "\n".join(f"| `{option}` | {' '.join(described.split())} |" for option, described in records)
        parts.append(f"| Option | |\n|---|---|\n{rows}")
    return "\n\n".join(parts) + "\n"


def pages() -> dict[str, str]:
    """Every page, by its file's name: one for each group of commands, and one that lists them all."""
    groups = {name: command for name, command in whyqd.commands.items() if isinstance(command, click.Group)}
    alone = {name: command for name, command in whyqd.commands.items() if name not in groups}
    listed = []
    for path, command in leaves(whyqd, ()):
        page = f"{path[0]}.md" if path[0] in groups else ""
        listed.append(f"| [`{' '.join(path)}`]({page}#{'-'.join(path)}) | {summary(command)} |")
    table = "| Command | Does |\n|---|---|\n" + "\n".join(listed) + "\n"
    found = {
        INDEX: "\n".join([NOTE + OPENING, table, SHARES, *[section((name,), c) for name, c in alone.items()]]),
    }
    for name, group in groups.items():
        sections = [section(path, command) for path, command in leaves(group, (name,))]
        found[f"{name}.md"] = NOTE + f"# `{NAME} {name}`\n\n{text(group)}\n\n" + "\n".join(sections)
    return found


if __name__ == "__main__":
    DIRECTORY.mkdir(exist_ok=True)
    for file, page in pages().items():
        (DIRECTORY / file).write_text(page, encoding="utf-8")
