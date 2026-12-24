# SPDX-License-Identifier: BSD-3-Clause
"""The options several commands share, and the term lists and correspondences a command is given."""

from __future__ import annotations

import functools
import shlex
from collections.abc import Callable
from pathlib import Path
from typing import Any, ClassVar

import click

from whyqd.config.patterns import PythonPatterns
from whyqd.config.settings import settings
from whyqd.core.correspondence import CorrespondenceDefinition
from whyqd.core.termlist import TermListDefinition
from whyqd.dtypes import ExtensionKind
from whyqd.models import ExtensionModel, ReferenceModel
from whyqd.parsers.reference import ReferenceParser
from whyqd.parsers.correspondence import CorrespondenceParser
from whyqd.parsers.extension import ExtensionParser
from whyqd.parsers.termlist import TermListParser

AS_JSON = click.option("--json", "as_json", is_flag=True, help="Print the result as JSON.")
REPLACE = click.option("--replace", is_flag=True, help="Overwrite an existing file.")
OUTPUT = click.option(
    "--output", type=click.Path(dir_okay=False, path_type=Path), help="The file to save, exactly as named."
)
SAVED = click.Path(exists=True, dir_okay=False, path_type=Path)
LIST_HELP = " Repeat the option for each."
LIMIT = click.option(
    "--limit",
    type=click.IntRange(min=1),
    default=settings.REPORT_PLACES,
    show_default=True,
    help=("The maximum number to show."),
)
MATCHING = click.option(
    "--matching", metavar="TEXT", help=("Show only those containing this text, in upper or lower case.")
)


def holds(text: str | None, *within: Any) -> bool:
    """Whether any of `within` holds `text`, in any case; every one does where no text is asked for."""
    return text is None or any(text.casefold() in str(value).casefold() for value in within if value is not None)


class References:
    """The term lists and correspondences a command is given, for the definitions it loads that reference them.

    Parameters:
      paths: Each one's saved file, its kind told by its name's ending.
      fetch: Whether to fetch one neither given nor stored.
    """

    KINDS: ClassVar[dict[str, tuple[str, type]]] = {
        f".{TermListParser.SUFFIX}": ("term_lists", TermListDefinition),
        f".{CorrespondenceParser.SUFFIX}": ("correspondences", CorrespondenceDefinition),
    }

    def __init__(self, *, paths: tuple[Path, ...], fetch: bool) -> None:
        self.paths, self.fetch = paths, fetch

    def every(self) -> dict[str, Any]:
        """Each kind given, as a crosswalk's or a transform's definition takes them.

        Raises:
          ValueError: For a file that is neither, by its ending.
        """
        given: dict[str, Any] = {"term_lists": [], "correspondences": [], "fetch": self.fetch}
        for path in self.paths:
            if path.suffix not in self.KINDS:
                raise ValueError(
                    (
                        f"`{path.name}` is neither a term list nor a correspondence, whose files end "
                        f"{' and '.join((f'`{ending}`' for ending in self.KINDS))}. Specify one of these. "
                        "[whyqd:reference-kind]"
                    )
                )
            slot, kind = self.KINDS[path.suffix]
            given[slot].append(kind(source=path))
        return given

    def lists(self, *also: TermListDefinition) -> dict[str, Any]:
        """The term lists given, with any in `also`, as a schema's definition takes them."""
        given = self.every()
        return {"term_lists": [*given["term_lists"], *also], "fetch": self.fetch}

    @classmethod
    def owed(cls, *, by: Path, copy: Path, parser: ReferenceParser, reference: ReferenceModel) -> None:
        """Say, on standard error, what the next command needs of a definition that has just referenced another, where
        no copy is held for it to find.

        Parameters:
          by: The file of the definition that references.
          copy: The file of the one referenced.
          parser: The referenced one's parser.
          reference: The reference.
        """
        folder = parser.folder()
        if folder is None or not parser.path(folder=folder, checksum=reference.checksum).exists():
            click.echo(
                f"Note: `{by}` references `{copy}` and does not contain it, so every command that imports `{by}`, or a "
                f"definition created with it, needs it: add `--reference {copy}`, or run `whyqd {parser.SUFFIX} store {copy}` "
                "once, with the environment variable `WHYQD_STORE` naming the folder to keep it in.",
                err=True,
            )


def referencing(command: Callable) -> Callable:
    """Give a command, as `references`, the term lists and correspondences its definitions may reference."""

    @functools.wraps(command)
    def called(*args: Any, referenced: tuple[Path, ...], fetch: bool, **given: Any) -> Any:
        return command(*args, references=References(paths=referenced, fetch=fetch), **given)

    called = click.option(
        "--fetch",
        is_flag=True,
        help="Fetch a referenced term list or correspondence that is neither specified nor stored.",
    )(called)
    return click.option(
        "--reference",
        "referenced",
        type=SAVED,
        multiple=True,
        help=(
            "A saved term list or correspondence that a definition references, if it is not in the folder "
            "`WHYQD_STORE` specifies."
        )
        + LIST_HELP,
    )(called)


def extending(kind: ExtensionKind) -> Callable:
    """The option that specifies the extensions of `kind` a definition uses, as `extensions`."""
    what, name = {
        ExtensionKind.ACTION: ("action a script names", "EXT_PAD_REFERENCE"),
        ExtensionKind.TYPE: ("type a field names", "ext_postcode"),
    }[kind]
    return click.option(
        "--extension",
        "extensions",
        multiple=True,
        metavar="NAME",
        help=(
            f"An extension {what}, such as `{name}`, to specify from the installed package that provides it, accepting "
            "its installed version up to the next major one. Specify it before you use it."
        )
        + LIST_HELP,
    )


def specified(names: tuple[str, ...], *, kind: ExtensionKind, held: list[ExtensionModel]) -> list[ExtensionModel]:
    """A definition's extensions, with each of `names` it does not specify yet specified from its installed package.

    Raises:
      ValueError: If a name lacks the `ext_` prefix, or no installed package provides it.
    """
    have = {(e.kind, e.name.lower()) for e in held}
    adding = [name for name in dict.fromkeys(names) if (kind.value, name.lower()) not in have]
    return [*held, *(ExtensionParser().declare(name=name, kind=kind) for name in adding)]


def kebab(name: str) -> str:
    """A setting's name as an option writes it: `skipRows` is `skip-rows`."""
    return PythonPatterns.CAMEL_BREAK.sub("-", name).lower()


def quoted(text: str) -> str:
    """Text as a person types it at a shell: plain where it can be, else in double quotes, which every shell accepts, or
    in single ones where it contains something a shell would replace inside double ones."""
    if PythonPatterns.PLAIN_WORD.fullmatch(text):
        return text
    return shlex.quote(text) if PythonPatterns.SHELL_REPLACED.search(text) else f'"{text}"'


DATA = click.option(
    "--data",
    type=SAVED,
    help=("The saved data source the crosswalk transforms, by which its rows and columns are found and validated."),
)
REQUIRED_OUTPUT = click.option(
    "--output",
    type=click.Path(dir_okay=False, path_type=Path),
    required=True,
    help="The file to save, exactly as named.",
)
