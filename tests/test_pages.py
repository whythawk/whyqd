# SPDX-License-Identifier: BSD-3-Clause
"""Every page named in `PAGES` is run as it is printed: each tab's code blocks in order, in a folder of their own, and
each `text` block after one compared with what it printed. A line of `...` in a `text` block stands for any lines. A
block with a title is the file of that name, which a reader writes. A page that continues from others is run
after them, in the same folder, with the files they saved."""

import contextlib
import io
import json
import re
import tomllib
from pathlib import Path
from typing import NamedTuple

import polars as pl
import pytest
from polars.testing import assert_frame_equal

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tests" / "data"
WORLD_BANK = DATA / "working_test_world_bank_data.xlsx"
PAGES = {
    "quickstart.md": {},
    "tutorials/tutorial1.md": {"rates.xlsx": DATA / "raw_multi_E06000044_014.xlsx"},
    "tutorials/tutorial2.md": {"world_bank.xlsx": WORLD_BANK},
    "tutorials/tutorial3.md": {"hdr.xlsx": DATA / "HDR-2007-2008-Table-03.xlsx"},
    "tutorials/tutorial4.md": {"basildon.xlsx": DATA / "raw-e07000066-tutorial-4.xlsx"},
    "tutorials/tutorial5.md": {
        "diatoms.xlsx": DATA / "tutorial-5-metadata-49-diatom-protein-coding-gene-annotations.xlsx",
        "fairtracks.json": DATA / "tutorial-5-fairtracks-convenience-schema.SCHEMA",
    },
    "tutorials/tutorial6.md": {"reliefs.csv": DATA / "synthetic-layouts" / "two-line-records.csv"},
    "tutorials/tutorial7.md": {
        "tracks.csv": DATA / "term-lists" / "source.csv",
        "edam-1.24.owl": DATA / "term-lists" / "edam-1.24.owl",
        "edam-1.25.owl": DATA / "term-lists" / "edam-1.25.owl",
    },
    "tutorials/tutorial8.md": {
        "countries.rdf": DATA / "term-lists" / "countries-20261209.rdf",
        "world_bank.json": DATA / "term-lists" / "world-bank-countries.json",
    },
    "case-studies/stockport.md": {
        "stockport.xlsx": DATA / "sample" / "stockport" / "2026-09-04-stockport-original.XLSX",
    },
    "case-studies/amber-valley.md": {
        "may.csv": DATA / "sample" / "amber-valley-reliefs" / "2026-05-17-amber-valley-reliefs.csv",
        "september.xlsx": DATA / "sample" / "amber-valley-reliefs" / "2026-09-07-amber-valley-reliefs.xlsx",
    },
    "case-studies/thurrock.md": {
        "autumn_2024.xlsx": DATA / "sample" / "thurrock" / "business-rates-20241021-reliefs.xlsx",
        "autumn_2025.xlsx": DATA / "sample" / "thurrock" / "business-rates-20251123-reliefs.xlsx",
    },
    "case-studies/maldon.md": {
        "maldon.pdf": DATA / "sample" / "pdf" / "NDR_Empty_Property_List___March_2026.pdf",
    },
    "case-studies/dry-tortugas.md": {"survey.csv": DATA / "sample" / "cremp" / "dry-tortugas-1999.csv"},
    "workflow/import.md": {
        "world_bank.xlsx": WORLD_BANK,
        "reliefs.csv": DATA / "synthetic-layouts" / "two-line-records.csv",
    },
    "workflow/source-schema.md": {"portsmouth.xlsx": DATA / "raw_E06000044_014_0.XLSX"},
    "workflow/destination-schema.md": {},
    "workflow/correspondence.md": {},
    "workflow/crosswalk.md": {},
    "workflow/transform.md": {},
    "workflow/share.md": {},
    "strategies/reading.md": {
        "stockport.xlsx": DATA / "sample" / "stockport" / "2026-09-04-stockport-original.XLSX",
    },
    "strategies/gaps.md": {},
    "strategies/files.md": {
        "stockport.xlsx": DATA / "sample" / "stockport" / "2026-09-04-stockport-original.XLSX",
        "accents.csv": DATA / "synthetic-excel" / "fixture-excel-mac.csv",
        "maldon.pdf": DATA / "sample" / "pdf" / "NDR_Empty_Property_List___March_2026.pdf",
    },
    "strategies/extend.md": {},
    "strategies/reuse.md": {
        "thurrock_january.xlsx": DATA / "sample" / "thurrock" / "business-rates-20240112-reliefs.xlsx",
        "thurrock_may.xlsx": DATA / "sample" / "thurrock" / "business-rates-20240523-reliefs.xlsx",
        "south_hams.xlsx": DATA / "sample" / "south-hams" / "south-hams-source.XLSX",
    },
}
# Pages run in order, in one folder, as each continues from those before it: the workflow and the strategy that follows
# it, and the tutorial that joins two others' outputs
CHAINS = [
    [*(page for page in PAGES if page.startswith("workflow/")), "strategies/reuse.md"],
    ["tutorials/tutorial2.md", "tutorials/tutorial3.md", "tutorials/tutorial8.md"],
]
CHAINED = {page for chain in CHAINS for page in chain}
PYTHON, COMMANDS = "Python", "Command line"
TAB = re.compile(r'^=== "(?P<name>[^"]+)"$')
FENCE = re.compile(r'^ {4}```(?P<language>\w+)(?: title="(?P<title>[^"]+)")?$')
ELLIPSIS = "..."
# What differs between two definitions that say the same: who made them and when, the checksums that cover both, a
# reference's among them, the transform a CSV's metadata name, and the context whyqd adds on saving, which a schema
# written by hand does without
IDENTITY = {
    "uuid",
    "version",
    "started",
    "ended",
    "checksum",
    "checksums",
    "references",
    "prov:wasGeneratedBy",
    "@context",
}
# The keys only a definition has, not a field or a column: its name is generated unless specified, so is left out too
DEFINITION = {"fields", "actions", "crosswalk", "mappings"}


class Block(NamedTuple):
    language: str
    title: str | None
    text: str


def blocks(page: str) -> dict[str, list[Block]]:
    """Each tab's code blocks, in the order of the page, and those outside any tab under `None`."""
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
    elif one.suffix == ".csv":
        assert one.read_text("utf-8") == other.read_text("utf-8"), one.name
    else:
        assert meaning(json.loads(one.read_text("utf-8"))) == meaning(json.loads(other.read_text("utf-8"))), one.name


def install(files: dict[str, bytes], path: Path) -> None:
    """The package that a page's `pyproject.toml` describes, in `path` as Python finds one installed."""
    project = tomllib.loads(files["pyproject.toml"].decode())["project"]
    info = path / f"{project['name'].replace('-', '_')}-{project['version']}.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {project['name']}\nVersion: {project['version']}\n")
    groups = [
        f"[{group}]\n" + "".join(f"{name} = {target}\n" for name, target in points.items())
        for group, points in project["entry-points"].items()
    ]
    (info / "entry_points.txt").write_text("\n".join(groups))
    for name, content in files.items():
        if name.endswith(".py"):
            (path / name).write_bytes(content)


def run_python(page: str) -> None:
    names = {}
    for block, shown in following(blocks(page)[PYTHON]):
        assert block.language == "python", block.text
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            exec(compile(block.text, page, "exec"), names)
        assert shown is None or same(shown, output.getvalue()), f"{block.text}\nprinted:\n{output.getvalue()}"


def run_commands(page: str, shell) -> None:
    for block, shown in following(blocks(page)[COMMANDS]):
        if block.title:
            Path(block.title).write_text(block.text, encoding="utf-8")
            continue
        assert block.language == "bash", block.text
        # `diagnose` reports an error, and does not fail with one
        fails = (shown or "").startswith("Error:") and " diagnose " not in block.text
        output = shell(block.text, code=1 if fails else 0)
        assert shown is None or same(shown, output), f"{block.text}\nprinted:\n{output}"


@pytest.mark.parametrize("pages", [[page] for page in PAGES if page not in CHAINED] + CHAINS, ids=lambda p: p[-1])
def test_the_tabs_run_and_agree(pages, tmp_path, monkeypatch, shell):
    files = {file: source.read_bytes() for page in pages for file, source in PAGES[page].items()}
    files |= {b.title: b.text.encode() for page in pages for b in blocks(page).get(None, []) if b.title}
    if "pyproject.toml" in files:
        install(files, tmp_path / "installed")
        monkeypatch.syspath_prepend(str(tmp_path / "installed"))

    def folder(name: str) -> Path:
        path, store = tmp_path / name, tmp_path / f"{name}-store"
        path.mkdir()
        store.mkdir()
        for file, content in files.items():
            (path / file).write_bytes(content)
        monkeypatch.chdir(path)
        monkeypatch.setattr("whyqd.parsers.reference.settings.WHYQD_STORE", str(store))
        return path

    python = folder("python")
    for page in pages:
        run_python(page)
    commands = folder("commands")
    for page in pages:
        run_commands(page, shell)
    saved = {p.name for p in python.iterdir()}
    written = {block.title for page in pages for block in blocks(page)[COMMANDS] if block.title}
    assert saved <= {p.name for p in commands.iterdir()} <= saved | written
    for name in saved - set(files):
        equal(python / name, commands / name)


def test_the_readme_runs_and_links_to_pages_that_exist(tmp_path, monkeypatch):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    found = dict(re.findall(r"^```(\w+)\n(.*?)^```$", readme, re.MULTILINE | re.DOTALL))
    (tmp_path / "council.csv").write_text(found["csv"], encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(compile(found["python"], "README.md", "exec"), {})
    assert same(found["text"], output.getvalue()), output.getvalue()
    assert (tmp_path / "council.transform").exists()
    linked = re.findall(r"\(https://whyqd\.readthedocs\.io/en/latest/([^)]*)\)", readme)
    assert linked and not [page for page in linked if not (ROOT / "docs" / f"{page.strip('/') or 'index'}.md").exists()]
    # PyPI shows the README, and opens no relative address
    assert not re.findall(r"\]\((?!https://)[^)]*\)", readme)


def test_an_agent_is_told_what_the_agents_page_shows(shell):
    """The page continues from the quick start's council: its crosswalk with a reason, the same one with a term assigned
    wrongly, which is valid, and the error where no policy says how its dates and numbers are written."""
    for block in blocks("quickstart.md")[None]:
        if block.title:
            Path(block.title).write_text(block.text, encoding="utf-8")
    run_commands("quickstart.md", shell)
    page = (ROOT / "docs" / "agents" / "index.md").read_text(encoding="utf-8")
    actions, error = re.findall(r"^```text\n(.*?)^```$", page, re.MULTILINE | re.DOTALL)
    scripts = [line.split("  ", 1)[1].partition("  # ") for line in actions.splitlines()]

    def crosswalk(name: str, schema: str, assigned: str = "retail") -> None:
        shell(f"whyqd crosswalk new --source {schema} --destination reliefs.json --output {name}")
        for script, _, reason in scripts:
            script = script.replace("'relief'::'retail'", f"'relief'::'{assigned}'")
            shell(f'whyqd crosswalk add {name} "{script}"' + (f' --reason "{reason}"' if reason else ""))

    crosswalk("read.crosswalk", "council.schema")
    assert same(actions, shell("whyqd crosswalk show read.crosswalk"))

    crosswalk("wrong.crosswalk", "council.schema", assigned="small_business")
    right = shell("whyqd transform run read.crosswalk council.data --output read.parquet")
    wrong = shell("whyqd transform run wrong.crosswalk council.data --output wrong.parquet")
    assert wrong.replace("wrong.", "read.") == right
    shell("whyqd transform validate wrong.transform")
    assert not pl.read_parquet("wrong.parquet").equals(pl.read_parquet("read.parquet"))

    shell("whyqd schema derive council.data --output untold.schema")
    shell('whyqd schema field untold.schema "Relief Type" --categories-from council.data')
    crosswalk("untold.crosswalk", "untold.schema")
    told = shell("whyqd transform run untold.crosswalk council.data --output untold.parquet", code=1)
    assert same(f"{error}...", told)
    assert not Path("untold.parquet").exists()


def test_the_migration_guide_runs_on_a_transform_1x_saved(tmp_path, monkeypatch, shell):
    """The page saves the crosswalk out of the transform first, in Python alone, and then its tabs run."""
    page, sample = "migration.md", DATA / "sample" / "amber-valley"
    text = (ROOT / "docs" / page).read_text(encoding="utf-8")
    extract, _ = re.findall(r"^```python\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)
    assert "formatVersion" not in json.loads((sample / "amber-valley.TRANSFORM").read_text(encoding="utf-8"))
    for tab in ("python", "commands"):
        folder = tmp_path / tab
        folder.mkdir()
        monkeypatch.chdir(folder)
        (folder / "stored.transform").write_bytes((sample / "amber-valley.TRANSFORM").read_bytes())
        (folder / "amber_valley.xlsx").write_bytes((sample / "amber-valley-extract.xlsx").read_bytes())
        exec(compile(extract, page, "exec"), {})
        if tab == "python":
            run_python(page)
        else:
            run_commands(page, shell)
    outputs = [tmp_path / tab / "amber.parquet" for tab in ("python", "commands")]
    equal(*outputs)
    source = pl.read_excel(sample / "amber-valley-extract.xlsx", engine="calamine")
    unlisted = source["Relief type"].is_in(["Pub & Live Music Venues Relief", "Supporting Small Businesses 26"])
    reliefs = pl.read_parquet(outputs[0]).filter(unlisted)["occupierReliefType"]
    assert (reliefs.len(), (reliefs.list.drop_nulls().list.len() == 0).sum()) == (577, 554)
