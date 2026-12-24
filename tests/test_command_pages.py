# SPDX-License-Identifier: BSD-3-Clause
"""The documentation's pages of commands are each command's own help."""

import pytest

from tools.command_pages import DIRECTORY, pages
from whyqd.cli.terminal import Exit

PAGES = pages()


@pytest.mark.parametrize("file", PAGES)
def test_each_page_is_the_help_rendered(file):
    assert (DIRECTORY / file).read_text(encoding="utf-8") == PAGES[file], (
        f"`{file}` differs from the commands' help. Write the pages again: `python -m tools.command_pages`."
    )


def test_no_page_is_left_of_a_group_removed():
    assert {path.name for path in DIRECTORY.glob("*.md")} == set(PAGES)


def test_every_exit_code_is_described():
    for code in Exit:
        assert f"| {code.value} | " in PAGES["index.md"]
