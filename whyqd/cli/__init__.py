# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd` command line: each command calls the library on definitions kept in files, and nothing else is kept
between commands.

A command prints what it did as text for a person or, with `--json`, as JSON for a program. Cells of the data are printed
only by a command that says so in its help.
"""

import click

from whyqd.cli.citations import cite
from whyqd.cli.references import correspondence, termlist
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
    """Transform tabular data from a source schema to a destination schema, deterministically and verifiably.

    Start with `whyqd guide`. It describes a complete transform, and lists the commands that print cells of the data.

    To transform source data:

    \b
    1. `source derive` derives a data source from a file, and reports its
       structure.
    2. `schema derive` derives the source schema from the data source, and
       `schema field` defines its fields.
    3. `crosswalk new` creates a crosswalk from the source schema to a destination
       schema, and `crosswalk add` adds its actions.
    4. `transform run` performs the crosswalk and saves the destination data, and
       `transform validate` validates it.

    Every definition is saved as a file, so the same commands produce the same output. Source data are never changed.
    Keep the source open in another application as you work: `source derive` reports row numbers and column letters as a
    spreadsheet shows them, so that you can compare the two.

    A schema or crosswalk that references a term list or correspondence needs it every time it is imported. `whyqd
    termlist --help` describes how to store a copy.
    """


for command in (guide, source, schema, crosswalk, transform, termlist, correspondence, cite, describe):
    whyqd.add_command(command)
del command
