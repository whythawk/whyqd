# SPDX-License-Identifier: BSD-3-Clause
"""The guide: printed whole and by topic, in the format it is written in, and every command it gives run as it stands."""

import json
import re
from pathlib import Path
from textwrap import dedent

import openpyxl
import polars as pl
import pytest
from click.testing import CliRunner

from whyqd.cli import whyqd
from whyqd.cli.guidance import GUIDE, MAIN, REFERENCES, TOPICS
from whyqd.core.crosswalk import CrosswalkDefinition

SURVEY = [
    ["Street tree survey"],
    [],
    ["Tree No", "Common name", "Planted", "Girth", "Condition", "Street", "Ward"]
    + ["Pruned", "Pruning cost", "Staked", "Staking cost"],
    ["T-0001", "Silver birch", "14.03.1998", "1.204,5", "G", "Mill Lane", "North", "Y", "120,00", None, None],
    ["T-0002", "Field maple", "02.11.2007", "845", "F", "Mill Lane", "North", None, None, "Y", "35,50"],
    ["T-0003", "Common lime", "unknown", "2.310", "P", "High Street", "East", "Y", "80,00", "Y", "35,50"],
    ["T-0004", "Silver birch", "21.01.2015", "unknown", "D", "High Street", "East", None, None, None, "0"],
]
# The next survey, whose last condition is a new term
NEXT = [
    *SURVEY[:3],
    ["T-0001", "Silver birch", "14.03.1998", "1.231", "G", "Mill Lane", "North"] + [None] * 4,
    ["T-0005", "Rowan tree", "02.12.2026", "94,5", "New", "Mill Lane", "North"] + [None] * 4,
]
GIRTHS = [
    ["Tree No", "2021", "2022", "2023"],
    ["T-0001", "1190", "1198", "1204.5"],
    ["T-0002", "820", "831", "845"],
    ["Measured at 1.5 m", None, None, None],
]
WARDS = [["Ward", "Young oaks", "Old oaks", "Elms"], ["North", "3", "2", None], ["East", "0", "7", "5"]]
SCHEMAS = {
    "kinds": {"ward": "string", "kind": ["oak", "elm"], "trees": "integer"},
    "inventory": {"city": "string", "tree_id": "string", "species": "string", "planted": "date", "girth": "number"}
    | {"health": ["good", "poor"], "standing": "boolean", "location": "string"},
    "works": {"tree_id": "string", "works": ["pruned", "staked"], "works_cost": "number", "species": "string"},
    "girths": {"tree_id": "string", "measured": "string", "girth": "number"},
}
SPECIES = """@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix t: <https://example.org/trees/> .
<https://example.org/trees> a skos:ConceptScheme ; skos:prefLabel "Species"@en ; owl:versionInfo "{release}" .
t:t1 a skos:Concept ; skos:inScheme <https://example.org/trees> ; skos:prefLabel "Silver birch"@en .
t:t2 a skos:Concept ; skos:inScheme <https://example.org/trees> ; skos:prefLabel "Field maple"@en {retired}.
t:t9 a skos:Concept ; skos:inScheme <https://example.org/trees> ; skos:prefLabel "Hedge maple"@en .
"""
RETIRED = "; owl:deprecated true ; dct:isReplacedBy t:t9 "
# A block of the guide: the file the text before it names, if any, and what the block holds
BLOCK = re.compile(r"(?:This is `([\w.-]+)`[^\n]*:\n\n)?^ *```\n(.*?)^ *```$", re.MULTILINE | re.DOTALL)


def run(*args: str, code: int = 0) -> str:
    result = CliRunner().invoke(whyqd, args)
    assert result.exit_code == code, result.output
    return result.output


def field(name: str, kind: str | list[str]) -> dict:
    if isinstance(kind, list):
        return {"name": name, "type": "string", "constraints": {"category": [{"name": term} for term in kind]}}
    return {"name": name, "type": kind}


@pytest.fixture
def trees(shell):
    """The files the guide's examples are written for."""
    book = openpyxl.Workbook()
    book.active.title = "Survey"
    girths, wards = book.create_sheet("Girths"), book.create_sheet("Wards")
    for sheet, rows in ((book.active, SURVEY), (girths, GIRTHS), (wards, WARDS)):
        for row in rows:
            sheet.append(row)
    book.save("trees.xlsx")
    later = openpyxl.Workbook()
    later.active.title = "Survey"
    for row in NEXT:
        later.active.append(row)
    later.save("trees-2027.xlsx")
    for name, fields in SCHEMAS.items():
        shell.write(f"{name}.json", [json.dumps({"name": name, "fields": [field(*f) for f in fields.items()]})])
    for release, retired in (("2025", ""), ("2026", RETIRED)):
        shell.write(f"species-{release}.ttl", [SPECIES.format(release=release, retired=retired)])
    return shell


def follow(shell, text: str) -> str:
    """Do what a page of the guide says, in order, and return all its commands printed."""
    told = []
    for name, block in BLOCK.findall(text):
        lines = dedent(block).splitlines()
        if name:
            shell.write(name, lines)
        else:
            told += [shell(line) for line in lines]
    assert told
    return "\n".join(told)


class TestExamples:
    def test_the_guide_builds_what_its_request_asks_for(self, trees):
        told = follow(trees, MAIN.read_text(encoding="utf-8"))
        df = pl.read_parquet("inventory.parquet")
        assert df["girth"].to_list() == [1204.5, 845, 2310, None]
        assert df["planted"].dt.year().to_list() == [1998, 2007, None, 2015]
        assert df["health"].to_list() == ["good", "good", "poor", None]
        assert df["standing"].to_list() == [None, None, None, False]
        assert set(df["location"]) == {"Mill Lane, North", "High Street, East"} and set(df["city"]) == {"Leeds"}
        # The next survey, by the same crosswalk, which does not know its new condition
        later = pl.read_parquet("inventory-2027.parquet")
        assert later["girth"].to_list() == [1231, 94.5] and later["health"].to_list() == ["good", None]
        assert "`term-unlisted` in 1 field, 1 cell: `Condition`" in told
        # Following the guide shows nothing of the data
        cells = [cell for row in SURVEY[3:] + NEXT[3:] for cell in row]
        assert not [cell for cell in cells if cell and len(cell) > 3 and cell in told]

    def test_a_field_or_a_reason_is_added_as_it_says(self, trees):
        text = MAIN.read_text(encoding="utf-8")
        follow(trees, text)
        trees(re.search(r"`(whyqd schema field \S+ notes --add [^`]*)`", text)[1])
        assert "notes" in trees("whyqd schema show inventory-notes.json --all")
        action = "\"CATEGORISE > 'standing'::True < 'Condition'::['P']\""
        trees(f'whyqd crosswalk add trees.crosswalk {action} --reason "Poor trees still stand"')
        assert "# Poor trees still stand" in trees("whyqd crosswalk show trees.crosswalk")

    def test_a_renamed_column_is_corrected_in_the_order_it_says(self, trees):
        follow(trees, MAIN.read_text(encoding="utf-8"))
        book = openpyxl.load_workbook("trees-2027.xlsx")
        book["Survey"]["D3"] = "Girth (mm)"
        book.save("renamed.xlsx")
        trees("whyqd source derive renamed.xlsx --sheet Survey --skip-rows 2")
        run_it = "whyqd transform run trees.crosswalk renamed.data --output renamed.parquet"
        assert "[whyqd:column-missing]" in trees(run_it, code=1)
        trees("whyqd schema derive renamed.data")
        trees("whyqd schema set renamed.schema --missing-value unknown")
        trees("whyqd schema field renamed.schema Planted --type date --format dd.MM.yyyy")
        trees('whyqd schema field renamed.schema "Girth (mm)" --type number --decimal-char , --group-char .')
        trees("whyqd schema field renamed.schema Condition --categories-from trees.data")
        trees("whyqd crosswalk set trees.crosswalk --source renamed.schema", code=1)
        trees("whyqd crosswalk remove trees.crosswalk 4")
        trees("whyqd crosswalk set trees.crosswalk --source renamed.schema")
        trees("whyqd crosswalk add trees.crosswalk \"RENAME > 'girth' < ['Girth (mm)']\" --before 4")
        trees(run_it)
        assert pl.read_parquet("renamed.parquet")["girth"].to_list() == [1231, 94.5]

    @pytest.mark.parametrize("topic", ["actions", "types", "termlists", "errors"])
    def test_a_topic_goes_on_from_it(self, trees, topic):
        follow(trees, MAIN.read_text(encoding="utf-8"))
        follow(trees, (REFERENCES / f"{topic}.md").read_text(encoding="utf-8"))
        if topic == "actions":
            assert pl.read_parquet("girths.parquet")["girth"].to_list() == [1190, 1198, 1204.5, 820, 831, 845]
            # The names of columns, mapped by a second crosswalk; a blank cell stays empty, and a zero stays zero
            kinds = pl.read_parquet("kinds.parquet").select("ward", "kind", "trees").rows()
            north = [("North", "oak", 3), ("North", "oak", 2), ("North", "elm", None)]
            assert len(kinds) == 6 and set(kinds) == {
                *north,
                ("East", "oak", 0),
                ("East", "oak", 7),
                ("East", "elm", 5),
            }
            works = pl.read_parquet("works.parquet")
            # The last tree's staking cost is zero, so it was not staked
            assert works["works"].to_list() == [["pruned", None], [None, "staked"], ["pruned", "staked"], [None, None]]
            assert works["works_cost"].to_list() == [[120, None], [None, 35.5], [80, 35.5], [None, 0]]
        if topic == "termlists":
            for release, term in (("2025", "t2"), ("2026", "t9")):
                named = pl.read_parquet(f"species-{release}.parquet")["species"].to_list()
                assert named[:2] == ["https://example.org/trees/t1", f"https://example.org/trees/{term}"]
            # The same terms by a correspondence, which maps the third to none
            birch, maple = "https://example.org/trees/t1", "https://example.org/trees/t9"
            assert pl.read_parquet("mapped.parquet")["species"].to_list() == [birch, maple, None, birch]
            # The next source's columns, renamed by the two mappings the wrangler accepted
            derived = [action["script"] for action in json.loads(Path("next.crosswalk").read_text("utf-8"))["actions"]]
            assert derived == ["RENAME > 'tree_id' < ['Tree No']", "RENAME > 'species' < ['Common name']"]

    def test_every_action_has_its_use(self):
        table = (REFERENCES / "actions.md").read_text(encoding="utf-8").partition("## A file of actions")[0]
        assert all(f"`{action.name}" in table for action in CrosswalkDefinition.catalogue().actions)

    def test_every_code_is_one_whyqd_gives(self):
        listed = re.findall(r"^\| (`.*?`)(?:,? and others)? \|", (REFERENCES / "errors.md").read_text("utf-8"), re.M)
        code = "\n".join(path.read_text(encoding="utf-8") for path in GUIDE.parents[1].rglob("*.py"))
        assert len(listed) > 10
        assert not [name for names in listed for name in re.findall(r"`([a-z-]+)`", names) if name not in code]


class TestCommand:
    def test_help_sends_every_caller_to_it(self):
        assert "Start with `whyqd guide`" in " ".join(run("--help").split())

    def test_it_is_printed_whole_and_by_topic(self):
        assert run("guide").rstrip() == MAIN.read_text(encoding="utf-8").rstrip()
        for topic in TOPICS:
            text = (REFERENCES / f"{topic}.md").read_text(encoding="utf-8")
            assert run("guide", topic).rstrip() == text.rstrip()
            assert json.loads(run("guide", topic, "--json"))["text"] == text
            assert f"references/{topic}.md" in MAIN.read_text(encoding="utf-8")
        assert "termlists" in run("guide", "nope", code=2)

    def test_its_name_and_purpose_meet_the_format_it_is_written_in(self):
        """A name of lowercase words joined by hyphens, its folder's own, and a description of at most 1,024 characters
        without markup: https://agentskills.io/specification."""
        index = json.loads(run("guide", "--json"))
        assert index["name"] == GUIDE.name and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", index["name"])
        assert 0 < len(index["description"]) <= 1024 and not set("<>") & set(index["description"])
        assert [topic["name"] for topic in index["topics"]] == TOPICS and all(t["title"] for t in index["topics"])

    def test_its_folder_is_where_it_says(self):
        assert (Path(run("guide", "--path").strip()) / "SKILL.md").is_file()


def test_the_documentation_includes_the_guide_and_each_topic():
    docs = Path(__file__).resolve().parent.parent / "docs" / "agents"
    include = (docs / "guide.md").read_text(encoding="utf-8").rstrip().splitlines()[-1]
    first = int(re.fullmatch(r'--8<-- "whyqd/guide/wrangling-data/SKILL\.md:(\d+):"', include)[1])
    before = MAIN.read_text(encoding="utf-8").splitlines()[: first - 1]
    assert [line for line in before if line.startswith("#")] == ["# Wrangling data with whyqd"] == before[-2:-1]
    topics = {path.name for path in REFERENCES.glob("*.md")}
    assert {path.name for path in (docs / "references").glob("*.md")} == topics
