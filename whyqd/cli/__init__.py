# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd` command line: each command calls the library on definitions kept in files, and nothing else is kept
between commands.

A command prints what it did as text for a person or, with `--json`, as JSON for a program. Cells of the data are printed
only by a command that says so in its help.
"""

import click

from whyqd.cli.citations import correspondence, termlist
from whyqd.cli.crosswalks import crosswalk
from whyqd.cli.description import describe
from whyqd.cli.guidance import guide
from whyqd.cli.schemas import schema
from whyqd.cli.sources import source
from whyqd.cli.terminal import Group
from whyqd.cli.transforms import transform

__all__ = ["whyqd"]


@click.group(cls=Group)
@click.version_option(package_name="whyqd")
def whyqd() -> None:
    """Move tabular data into a schema, deterministically and verifiably.

    Read `whyqd guide` first: it walks through a whole task, and says which commands print cells of the data.

    The steps, in order: `source derive` reads a file and says what can be addressed in it; `schema derive` makes the
    schema of what it holds, whose fields `schema field` declares; `crosswalk new` joins it to a destination schema,
    and `crosswalk add` writes the steps between them; `transform run` builds the output, and `transform validate`
    proves it.

    Every definition is a file a command names, so the same commands give the same result. Keep the data open in another
    application as you work: `source derive` gives each sheet's rows and columns as that application numbers them, for
    comparing the two.

    A schema or a crosswalk that cites a term list or a correspondence needs it each time it is read: `whyqd termlist
    --help` says how to keep a copy.
    """


for command in (guide, source, schema, crosswalk, transform, termlist, correspondence, describe):
    whyqd.add_command(command)
del command
