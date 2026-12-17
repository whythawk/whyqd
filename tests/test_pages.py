# SPDX-License-Identifier: BSD-3-Clause
"""Every page named in `PAGES` is run as it is printed: each tab's code blocks in order, in a folder of their own, and
each `text` block after one compared with what it printed. A line of `...` in a `text` block stands for any lines. A
`json` block with a title is the file of that name, which a reader writes."""

import contextlib
import io
import json
import re
from pathlib import Path
from typing import NamedTuple

import polars as pl
import pytest
from polars.testing import assert_frame_equal

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tests" / "data"
WORLD_BANK = DATA / "working_test_world_bank_data.xlsx"
PAGES = {
    "tutorials/tutorial2.md": {"world_bank.xlsx": WORLD_BANK},
    "workflow/import.md": {
        "world_bank.xlsx": WORLD_BANK,
        "reliefs.csv": DATA / "synthetic-layouts" / "two-line-records.csv",
    },
}
PYTHON, COMMANDS = "Python", "Command line"
TAB = re.compile(r'^=== "(?P<name>[^"]+)"$')
FENCE = re.compile(r'^ {4}```(?P<language>\w+)(?: title="(?P<title>[^"]+)")?$')
ELLIPSIS = "..."
# What differs between two definitions that say the same: who made them and when, the checksums that cover both, and the
# context whyqd adds on saving, which a schema written by hand does without
IDENTITY = {"uuid", "version", "started", "ended", "checksums", "references", "@context"}
# The keys only a definition has, not a field or a column: its name is generated unless specified, so is left out too
DEFINITION = {"fields", "actions", "crosswalk"}


class Block(NamedTuple):
    language: str
    title: str | None
    text: str


def blocks(page: str) -> dict[str, list[Block]]:
    """Each tab's code blocks, in the order of the page."""
    found, tab, fence, lines = {}, None, None, []
    for line in (ROOT / "docs" / page).read_text(encoding="utf-8").splitlines():
        if fence is not None:
            if line == "    ```":
                found.setdefault(tab, []).append(Block(fence["language"], fence["title"], "\n".join(lines)))
                fence, lines = None, []
            else:
                lines.append(line.removeprefix("    "))
        elif match := TAB.match(line):
            tab = match["name"]
        elif match := FENCE.match(line):
            fence = match
        elif line and not line.startswith("    "):
            tab = None
    return found


def printed(text: str) -> list[str]:
    return [line.rstrip() for line in text.strip("\n").splitlines()]


def same(shown: str, actual: str) -> bool:
    """Whether what ran printed what the page shows."""
    pattern = "\n".join(r"[\s\S]*?" if line == ELLIPSIS else re.escape(line) for line in printed(shown))
    return re.fullmatch(pattern, "\n".join(printed(actual))) is not None


def following(parts: list[Block]):
    """Each block but the outputs, with the output shown after it, or `None`."""
    for i, block in enumerate(parts):
        if block.language != "text":
            after = parts[i + 1] if i + 1 < len(parts) else None
            yield block, after.text if after and after.language == "text" else None


def meaning(value):
    """A saved definition without what identifies it."""
    if isinstance(value, dict):
        left_out = IDENTITY | {"name"} if DEFINITION & value.keys() else IDENTITY
        return {k: meaning(v) for k, v in value.items() if k not in left_out}
    return [meaning(v) for v in value] if isinstance(value, list) else value


def equal(one: Path, other: Path) -> None:
    """Two outputs value for value, or two definitions by what they say."""
    if one.suffix == ".parquet":
        assert_frame_equal(pl.read_parquet(one), pl.read_parquet(other))
    else:
        assert meaning(json.loads(one.read_text("utf-8"))) == meaning(json.loads(other.read_text("utf-8"))), one.name


@pytest.mark.parametrize("page", PAGES)
def test_the_tabs_run_and_agree(page, tmp_path, monkeypatch, shell):
    def folder(name: str) -> Path:
        path = tmp_path / name
        path.mkdir()
        for file, source in PAGES[page].items():
            (path / file).write_bytes(source.read_bytes())
        monkeypatch.chdir(path)
        return path

    parts = blocks(page)
    python, names = folder("python"), {}
    for block, shown in following(parts[PYTHON]):
        assert block.language == "python", block.text
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            exec(compile(block.text, page, "exec"), names)
        assert shown is None or same(shown, output.getvalue()), f"{block.text}\nprinted:\n{output.getvalue()}"
    commands = folder("commands")
    for block, shown in following(parts[COMMANDS]):
        if block.language == "json":
            Path(block.title).write_text(block.text, encoding="utf-8")
            continue
        assert block.language == "bash", block.text
        output = shell(block.text, code=1 if (shown or "").startswith("Error:") else 0)
        assert shown is None or same(shown, output), f"{block.text}\nprinted:\n{output}"
    saved = {p.name for p in python.iterdir()}
    assert saved == {p.name for p in commands.iterdir()}
    for name in saved - set(PAGES[page]):
        equal(python / name, commands / name)
