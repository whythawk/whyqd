# SPDX-License-Identifier: BSD-3-Clause
"""The command line: each command gives what the library gives, says why it fails, ends with the code it documents, and
prints no cell of the data unless its help says so."""

import json
import re
import shlex
from pathlib import Path

import click
import jsonschema
import polars as pl
import pytest
from click.testing import CliRunner

import whyqd as qd
from whyqd.cli import whyqd
from whyqd.cli.description import OUTPUTS
from whyqd.cli.options import kebab
from whyqd.cli.schemas import RULED
from whyqd.cli.sources import DIALECT
from whyqd.cli.terminal import NOTHING, summary
from whyqd.config.settings import settings
from whyqd.models import DialectModel, RulesModel
from tests.test_extensions import install

DATA = Path(__file__).resolve().parent / "data"
WORLD_BANK = DATA / "working_test_world_bank_data.xlsx"
BASILDON = DATA / "raw-e07000066-tutorial-4.xlsx"


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    """Each test runs where a person would, in a folder of its own."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


def run(*args: object, code: int = 0):
    result = CliRunner().invoke(whyqd, [str(a) for a in args])
    assert result.exit_code == code, result.output
    return result


def told(*args: object, code: int = 0):
    """What a command prints as JSON, which holds no more than `describe` says it does."""
    found = json.loads(run(*args, "--json", code=code).stdout)
    described = SCHEMAS["error"] if code else SCHEMAS["commands"][tuple(args[:2])]
    jsonschema.validate(found, {**described, "$defs": SCHEMAS["$defs"]})
    return found


def printed(described: dict, path: tuple[str, ...] = ()):
    """What each command under a description prints, by its path."""
    if "output" in described:
        yield path, described["output"]
    for name, sub in described.get("commands", {}).items():
        yield from printed(sub, (*path, name))


def described_commands() -> dict:
    found = json.loads(CliRunner().invoke(whyqd, ["describe", "--all"]).stdout)
    return {**found, "commands": dict(printed(found["command"]))}


SCHEMAS = described_commands()


def written(text: str, name: str = "source.csv") -> Path:
    path = Path(name)
    path.write_text(text, encoding="utf-8")
    return path


def commands(command: click.Command, path: tuple[str, ...] = ()):
    yield path, command
    for name, sub in getattr(command, "commands", {}).items():
        yield from commands(sub, (*path, name))


class TestHelp:
    @pytest.mark.parametrize(
        "path, command", list(commands(whyqd)), ids=lambda v: " ".join(v) if type(v) is tuple else ""
    )
    def test_every_command_and_option_says_what_it_does(self, path, command):
        assert command.help
        assert all(p.help for p in command.params if isinstance(p, click.Option))
        run(*path, "--help")

    def test_a_group_gives_each_commands_first_sentence_whole(self):
        for path, command in commands(whyqd):
            if hasattr(command, "commands"):
                printed_help = " ".join(run(*path, "--help").stdout.split())
                assert all(summary(sub) in printed_help for sub in command.commands.values())

    def test_every_setting_of_the_dialect_and_rule_has_an_option_or_another_way(self):
        assert set(DialectModel.model_fields) - set(DIALECT) == {"sheet", "encodingMethod"}
        assert set(RulesModel.model_fields) - set(RULED) == {"monthNames", "dayPeriods"}
        derive = {opt for p in whyqd.commands["source"].commands["derive"].params for opt in p.opts}
        assert {f"--{kebab(name)}" for name in DIALECT} | {"--sheet"} <= derive


class TestDescribe:
    def test_every_command_with_json_says_what_it_prints(self):
        printing = {p for p, c in commands(whyqd) if any("--json" in option.opts for option in c.params)}
        assert printing == set(OUTPUTS) == set(SCHEMAS["commands"])
        assert SCHEMAS["exit"] == {"done": 0, "failed": 1, "usage": 2, "missing": 3, "invalid": 4}

    def test_alone_it_lists_every_command_in_little(self):
        printed_list = run("describe").stdout
        found = json.loads(printed_list)
        assert {tuple(path.split()) for path in found["commands"]} == {
            *OUTPUTS,
            ("transform", "provenance"),
            ("describe",),
        }
        assert len(printed_list) < 10_000 < len(run("describe", "--all").stdout)

    def test_one_command_or_group(self):
        show = json.loads(run("describe", "source", "show").stdout)["command"]
        assert (show["name"], show["help"].splitlines()[1]) == ("show", "")
        assert {opt for p in show["params"] for opt in p["opts"]} == {"data", "--rows", "--index", "--columns"}
        assert "\b" not in run("describe", "crosswalk", "add").stdout
        assert set(json.loads(run("describe", "termlist").stdout)["command"]["commands"]) == {
            "derive",
            "show",
            "changes",
            "store",
        }
        run("describe", "nope", code=2)

    def test_a_definitions_json_schema(self):
        assert json.loads(run("describe", "--definition", "crosswalk").stdout)["$id"].endswith("/2.0/crosswalk.json")
        run("describe", "source", "--definition", "crosswalk", code=2)


class TestSourceDerive:
    def test_saves_what_the_library_derives(self):
        run("source", "derive", WORLD_BANK, "--sheet", "Data", "--skip-rows", 3, "--output", "urban.data")
        library = qd.DataSourceDefinition()
        library.derive_model(source=WORLD_BANK, mimetype="xlsx", dialect=[{"skipRows": 3}, {}, {}])
        library.save(directory="library")
        saved = [
            qd.DataSourceDefinition(source=path) for path in ("urban.data", next(Path("library").glob("*-Data.data")))
        ]
        assert len({definition.get_json(hide_uuid=True) for definition in saved}) == 1

    def test_says_what_can_be_addressed(self):
        shown = run("source", "derive", WORLD_BANK, "--sheet", "Data", "--skip-rows", 3).stdout
        assert shown.splitlines()[1].split() == ["Data", "row", "4", "5:268", "0:263", "A:BL", "(64)"]

    def test_several_sheets_are_listed_and_none_saved(self, folder):
        result = run("source", "derive", WORLD_BANK, code=1)
        assert "`Metadata - Countries`" in result.stderr and "[whyqd:sheet-several]" in result.stderr
        assert len(result.stdout.splitlines()) == 4
        assert not list(folder.iterdir())

    def test_a_setting_without_its_sheet_lists_the_sheets(self, folder):
        result = run("source", "derive", WORLD_BANK, "--skip-rows", 3, code=1)
        assert "`Metadata - Countries`" in result.stderr and "Specify one as `sheet`" in result.stderr
        assert not list(folder.iterdir())

    def test_every_sheet(self, folder):
        made = told("source", "derive", WORLD_BANK, "--all-sheets")
        assert sorted(made["written"]) == sorted(path.name for path in folder.iterdir())
        assert [layout["sheet"] for layout in made["structures"]] == [
            "Data",
            "Metadata - Countries",
            "Metadata - Indicators",
        ]
        run("source", "derive", WORLD_BANK, "--all-sheets", "--skip-rows", 3, code=2)

    def test_a_file_there_is_kept_unless_replaced(self):
        source = written("a,b\n1,2\n")
        run("source", "derive", source)
        before = Path("source.data").read_bytes()
        assert told("source", "derive", source, code=1)["error"]["code"] == "output-exists"
        assert Path("source.data").read_bytes() == before
        run("source", "derive", source, "--replace")

    def test_each_kind_of_setting(self):
        source = written(" x;y \n1;2\n;\n")
        given = ["--delimiter", ";", "--trim", "start", "--skip-blank-rows", "--header-row-count", 0]
        run("source", "derive", source, *given, "--name", "p", "--name", "q")
        saved = qd.DataSourceDefinition(source="source.data")
        assert [c.name for c in saved.get.columns] == ["p", "q"]
        assert saved.get_data().select("p", "q").rows() == [("x", "y "), ("1", "2")]
        written("a,b\nc\n1,2\n3\n", "records.csv")
        run("source", "derive", "records.csv", "--rows-per-record", "2,1")
        assert qd.DataSourceDefinition(source="records.data").get.index == 1
        run("source", "derive", "records.csv", "--rows-per-record", "two", code=2)

    def test_a_format_named_where_the_file_does_not_say(self):
        source = written("a,b\n1,2\n", "source.txt")
        assert told("source", "derive", source, code=1)["error"]["code"] == "format-unknown"
        assert told("source", "derive", source, "--format", "csv")["structures"][0]["columns"] == ["a", "b"]


class TestSourceShow:
    def test_the_same_rows_by_either_number(self):
        run("source", "derive", WORLD_BANK, "--sheet", "Data", "--skip-rows", 3, "--output", "urban.data")
        by_row = told("source", "show", "urban.data", "--rows", "5:6", "--columns", "A:B")
        assert by_row == told("source", "show", "urban.data", "--index", "0:1", "--columns", "A:B")
        assert [(r["rows"]["first"], r["index"], r["cells"]) for r in by_row["rows"]] == [
            (5, 0, ["Aruba", "ABW"]),
            (6, 1, ["Afghanistan", "AFG"]),
        ]
        shown = run("source", "show", "urban.data", "--rows", 5, "--columns", "A").stdout.splitlines()
        assert [line.split() for line in shown] == [["Row", "Index", "A", "Country", "Name"], ["5", "0", "Aruba"]]

    @pytest.mark.parametrize(
        "given, code",
        [((), "rows-numbering"), (("--rows", 4), "rows-absent"), (("--index", 0, "--columns", "ZZ"), "columns-absent")],
    )
    def test_refused(self, given, code):
        run("source", "derive", WORLD_BANK, "--sheet", "Data", "--skip-rows", 3, "--output", "urban.data")
        assert told("source", "show", "urban.data", *given, code=1)["error"]["code"] == code

    @pytest.mark.parametrize("file", [WORLD_BANK, DATA / "term-lists" / "source.csv"], ids=["a workbook", "text"])
    def test_a_file_that_is_no_definition(self, file):
        refused = told("source", "show", file, "--rows", 2, code=1)["error"]
        assert refused["code"] == "definition-not-json" and "Specify a saved definition" in refused["message"]

    def test_a_definition_of_another_kind(self, people):
        run("crosswalk", "add", people, "RENAME > 'name' < ['Name']")
        run("transform", "run", people, "source.data", "--output", "a.parquet")
        run("termlist", "derive", DATA / "term-lists" / "edam-1.25.owl", "--output", "edam.termlist")
        kinds = {
            "data source": ("source.data", ("schema", "derive", "--output", "b.schema")),
            "schema": ("source.schema", ("schema", "show")),
            "crosswalk": ("a.crosswalk", ("crosswalk", "show")),
            "transform": ("a.transform", ("transform", "validate")),
            "term list": ("edam.termlist", ("termlist", "show")),
        }
        for wanted, (_, command) in kinds.items():
            for found, (file, _) in kinds.items():
                if found != wanted:
                    refused = told(*command, file, code=1)["error"]
                    assert refused["message"] == f"`{file}` is a {found}, not a {wanted}. Specify a saved {wanted}."
                    assert refused["code"] == "definition-other-kind" and "`whyqd schema derive`" in refused["advice"]


class TestSourceValues:
    def test_the_commonest_first_up_to_the_limit(self):
        run("source", "derive", written("a\nx\ny\ny\nz\ny\nx\n"))
        found = told("source", "values", "source.data", "a", "--limit", 2)
        assert found == {
            "column": "a",
            "distinct": 3,
            "blank": 0,
            "values": [{"value": "y", "count": 3}, {"value": "x", "count": 2}],
        }
        assert "1 more not shown" in run("source", "values", "source.data", "a", "--limit", 2).stdout
        assert told("source", "values", "source.data", "b", code=1)["error"]["code"] == "columns-absent"


class TestSourceDiagnose:
    def test_the_preview_only_where_asked(self):
        source = written("a,b\nsecret,2\n")
        assert "secret" not in run("source", "diagnose", source).output
        assert "preview" not in told("source", "diagnose", source)[0]
        assert "secret" in run("source", "diagnose", source, "--preview").stdout

    def test_a_proposal_is_given_and_not_applied(self, folder):
        source = written("a;b\n1;2\n3;4\n")
        (report,) = told("source", "diagnose", source, "--propose")
        assert [(p["setting"], p["value"]) for p in report["proposals"]] == [("delimiter", ";")]
        assert [path.name for path in folder.iterdir()] == ["source.csv"]

    @pytest.mark.parametrize(
        "name, typed",
        [
            ("semicolon.csv", '--delimiter ";"'),
            ("tabs.csv", r'--delimiter "\t"'),
            ("stray-quote.csv", "--quote-char null"),
            ("backslash-escape.csv", "--no-double-quote"),
            ("two-line-records.csv", "--rows-per-record 5,1"),
        ],
    )
    def test_a_proposal_is_typed_as_it_is_printed(self, name, typed):
        source = DATA / "synthetic-layouts" / name
        if not source.exists():
            source = written("a\tb\n1,5\t2\n3,5\t4\n", name)
        assert f"Proposed: `{typed}`." in run("source", "diagnose", source, "--propose").stdout
        (report,) = told("source", "diagnose", source, "--propose", *shlex.split(typed))
        assert "proposals" not in report or not report["proposals"]
        assert not [f for f in report["findings"] if f["kind"] == "error"]

    def test_numbers_in_brackets_or_without(self):
        source = DATA / "synthetic-layouts" / "two-line-records.csv"
        plain, bracketed = (told("source", "diagnose", source, "--rows-per-record", n) for n in ("5,1", "[5, 1]"))
        assert plain == bracketed


class TestSourceValidate:
    def test_a_changed_file_is_unproved(self):
        source = written("a,b\n1,2\n")
        run("source", "derive", source)
        assert told("source", "validate", "source.data") == {"validated": "source.csv"}
        written("a,b\n1,3\n")
        assert told("source", "validate", "source.data", code=4)["error"]["code"] == "source-changed"

    def test_a_file_gone_is_refused(self):
        source = written("a,b\n1,2\n")
        run("source", "derive", source)
        source.unlink()
        assert told("source", "validate", "source.data", code=1)["error"]["code"] == "source-missing"


@pytest.fixture
def basildon(folder):
    run("source", "derive", BASILDON, "--output", "basildon.data")
    run("schema", "derive", "basildon.data")
    return Path("basildon.schema")


class TestSchema:
    def test_a_change_goes_to_another_file_and_leaves_the_first(self, basildon):
        before = basildon.read_bytes()
        run(
            "schema", "field", basildon, "LiabStart", "--type", "date", "--format", "yyyy-MM-dd", "--output", "b.schema"
        )
        run("schema", "set", "b.schema", "--missing-value", "N/A", "--output", "c.schema")
        assert basildon.read_bytes() == before
        assert qd.SchemaDefinition(source="c.schema").fields.get(name="LiabStart").dtype == "date"
        assert qd.SchemaDefinition(source="c.schema").get.missingValues == ["N/A"]
        again = told("schema", "set", "b.schema", "--title", "B", "--output", "c.schema", code=1)["error"]
        assert again["code"] == "output-exists"
        run("schema", "field", basildon, "LiabStart", "--output", "d.schema", code=2)

    def test_what_a_schema_cuts_is_counted_and_shown_whole_by_all(self, folder):
        long, terms = "Population below the poverty line, " * 2 + "2004", [f"term, {i}" for i in range(12)]
        fields = [
            {"name": long, "type": "string"},
            {"name": "kind", "type": "string", "constraints": {"enum": [{"name": term} for term in terms]}},
        ]
        written(json.dumps({"name": "d", "fields": fields}), "d.json")
        cut = run("schema", "show", "d.json", "--categories").stdout
        assert long not in cut and terms[-1] not in cut
        assert cut.endswith("Cut at 40 characters: 1 name and 1 list of categories. Add `--all` to show them whole.\n")
        whole = run("schema", "show", "d.json", "--categories", "--all").stdout
        assert whole.splitlines()[1].startswith(long) and "Cut at" not in whole
        assert whole.splitlines()[3:] == [f"    {term}" for term in terms]
        # Derived from a source, categories are its cells, so only `--categories` lists them
        assert "term" not in run("schema", "show", "d.json", "--all").stdout
        written(json.dumps({"name": "e", "fields": [{"name": "short", "type": "string"}]}), "e.json")
        assert "--all" not in run("schema", "show", "e.json", "--categories").stdout

    def test_missing_values_are_shown(self, basildon):
        assert "Missing values" not in run("schema", "show", basildon).stdout
        run("schema", "set", basildon, "--missing-value", "N/A", "--missing-value", "")
        assert run("schema", "show", basildon).stdout.endswith('\nMissing values: "N/A", ""\n')

    def test_a_lists_items_have_a_type(self, folder):
        written("Name,One,Two\na,1,2.5\nb,,3\n")
        fields = [{"name": "amounts", "type": "number"}]
        written(json.dumps({"name": "d", "fields": fields}), "d.json")
        run("source", "derive", "source.csv")
        run("schema", "derive", "source.data")
        for field in ("One", "Two"):
            run("schema", "field", "source.schema", field, "--type", "number")
        shown = run(
            "schema", "field", "d.json", "amounts", "--type", "list", "--item-type", "number", "--currency", "GBP"
        )
        assert "items: number" in shown.stdout
        run("crosswalk", "new", "--source", "source.schema", "--destination", "d.json", "--output", "a.crosswalk")
        run("crosswalk", "add", "a.crosswalk", "COLLATE > 'amounts' < ['One', 'Two']")
        run("transform", "run", "a.crosswalk", "source.data", "--output", "a.parquet")
        assert pl.read_parquet("a.parquet")["amounts"].to_list() == [[1.0, 2.5], [None, 3.0]]

    def test_declares_what_the_library_declares(self, basildon):
        run("schema", "field", basildon, "LiabStart", "--type", "date", "--format", "M/d/yy", "--year-start", 1950)
        run("schema", "field", basildon, "MandRlf", "--type", "number", "--group-char", ",", "--currency-mark", "£")
        run("schema", "field", basildon, "SBRFlag", "--categories-from", "basildon.data")
        library = qd.SchemaDefinition()
        library.set(schema={"name": "basildon"})
        source = qd.DataSourceDefinition(source="basildon.data")
        library.derive_model(data=source.get)
        for field in library.fields.get_all():
            if field.name == "LiabStart":
                field.dtype, field.policy = "date", {"format": "M/d/yy", "rules": {"yearStart": 1950}}
            if field.name == "MandRlf":
                field.dtype, field.policy = "number", {"format": {"groupChar": ","}, "rules": {"currency": ["£"]}}
        library.fields.set_categories(name="SBRFlag", terms=source.get_data())
        saved = qd.SchemaDefinition(source=basildon)
        made, expected = (s.exclude_uuid(model=s.get) for s in (saved, library))
        assert made["fields"] == expected["fields"]
        assert made["name"] == expected["name"]

    def test_only_what_is_given_changes_and_every_field_keeps_its_place(self, basildon):
        before = [f.name for f in qd.SchemaDefinition(source=basildon).fields.get_all()]
        run("schema", "field", basildon, "MandRlf", "--type", "number", "--group-char", ",", "--required")
        uuid = qd.SchemaDefinition(source=basildon).fields.get(name="MandRlf").uuid
        run("schema", "field", basildon, "MandRlf", "--decimal-char", ".", "--title", "Relief")
        after = qd.SchemaDefinition(source=basildon)
        field = after.fields.get(name="MandRlf")
        assert [f.name for f in after.fields.get_all()] == before
        assert (field.uuid, field.title, field.constraints.required) == (uuid, "Relief", True)
        assert (field.policy.format.groupChar, field.policy.format.decimalChar) == (",", ".")
        run("schema", "field", basildon, "MandRlf", "--clear-policy", "--type", "string")
        assert qd.SchemaDefinition(source=basildon).fields.get(name="MandRlf").policy is None

    def test_a_field_added_is_as_the_library_adds_it(self, basildon):
        before = basildon.read_bytes()
        options = ["--type", "number", "--group-char", ",", "--title", "Relief", "--currency", "GBP", "--required"]
        run("schema", "field", basildon, "relief", "--add", *options, "--output", "b.schema")
        run("schema", "field", "b.schema", "note", "--add")
        library = qd.SchemaDefinition(source=basildon)
        relief = {"name": "relief", "type": "number", "title": "Relief", "currency": "GBP"}
        relief |= {"policy": {"format": {"groupChar": ","}}, "constraints": {"required": True}}
        library.fields.add_multi(terms=[relief, {"name": "note", "type": "string"}])
        saved = qd.SchemaDefinition(source="b.schema")
        made, expected = (s.exclude_uuid(model=s.get) for s in (saved, library))
        assert made["fields"] == expected["fields"]
        assert basildon.read_bytes() == before

    def test_a_field_is_added_only_where_asked_and_only_once(self, basildon):
        before = basildon.read_bytes()
        assert told("schema", "field", basildon, "note", "--type", "date", code=1)["error"]["code"] == "term-missing"
        assert told("schema", "field", basildon, "MandRlf", "--add", code=1)["error"]["code"] == "term-repeated"
        refused = told("schema", "field", basildon, "note", "--add", "--type", "date", "--format", "qq", code=1)
        assert refused["error"]["code"] == "policy-pattern"
        assert basildon.read_bytes() == before

    def test_a_policy_from_a_file(self, basildon):
        policy = {"format": "d MMMM yyyy", "rules": {"cellFormats": {"d": "yyyy-dd-MM"}}}
        written(json.dumps(policy), "policy.json")
        run("schema", "field", basildon, "LiabStart", "--type", "date", "--policy", "policy.json", "--language", "en")
        shown = told("schema", "field", basildon, "LiabStart")["field"]["policy"]
        assert shown["format"] == policy["format"]
        assert (shown["rules"]["cellFormats"], shown["rules"]["language"]) == ({"d": "yyyy-dd-MM"}, "en")

    def test_a_refused_change_leaves_the_file(self, basildon):
        before = basildon.read_bytes()
        refused = told("schema", "field", basildon, "LiabStart", "--type", "date", "--format", "qq", code=1)
        assert refused["error"]["code"] == "policy-pattern"
        assert told("schema", "field", basildon, "Nope", code=1)["error"]["code"] == "term-missing"
        run("schema", "field", basildon, "LiabStart", "--format", "d/M/yyyy", "--group-char", ",", code=2)
        assert basildon.read_bytes() == before

    def test_categories_are_named_only_where_asked(self, basildon):
        written("a\nsecret\nsecret\nother\n")
        run("source", "derive", "source.csv")
        run("schema", "derive", "source.data")
        made = run("schema", "field", "source.schema", "a", "--categories-from", "source.data")
        quiet = [made, run("schema", "show", "source.schema"), run("schema", "show", "source.schema", "--json")]
        quiet += [run("schema", "field", "source.schema", "a"), run("schema", "field", "source.schema", "a", "--json")]
        assert not any("secret" in result.output for result in quiet)
        assert told("schema", "field", "source.schema", "a")["categories"] == 2
        for command in (("show", "source.schema"), ("field", "source.schema", "a")):
            assert "secret" in run("schema", *command, "--categories").stdout
            assert "secret" in run("schema", *command, "--categories", "--json").stdout

    def test_what_the_whole_table_declares(self, basildon):
        run("schema", "set", basildon, "--title", "Rates", "--missing-value", "..", "--missing-value", "<2")
        saved = qd.SchemaDefinition(source=basildon)
        assert (saved.get.title, saved.get.missingValues) == ("Rates", ["..", "<2"])
        assert len(saved.fields.get_all()) == 21
        run("schema", "set", basildon, code=2)


NAMES = ["Name", "John's", "Costs $1", "Code `x`", 'Size 12" [a] < b::c > d, e']
DESTINATION = {
    "name": "people",
    "fields": [
        {"name": "name", "type": "string", "constraints": {"required": True}},
        {"name": "amount", "type": "number"},
        {"name": "kind", "type": "string"},
    ],
}


@pytest.fixture
def people(folder):
    """A crosswalk with no actions, and the data source it runs on: six rows, its header on line 3."""
    frame = pl.DataFrame(
        {"Name": list("abcdef"), "Amount": ["1", "2", "x secret", "4", "5", "6"], "Odd, name": ["k"] * 6}
    )
    written("title\n\n" + frame.write_csv())
    written(json.dumps(DESTINATION), "people.json")
    run("source", "derive", "source.csv", "--skip-rows", 2)
    run("schema", "derive", "source.data")
    run("crosswalk", "new", "--source", "source.schema", "--destination", "people.json", "--output", "a.crosswalk")
    return Path("a.crosswalk")


def scripts(path: Path) -> list[str]:
    return [action["script"] for action in told("crosswalk", "show", path)["actions"]]


class TestCrosswalkDerive:
    @pytest.fixture
    def columns(self, people):
        """A column correspondence derived from another crosswalk of the same schemas, which renames `Name`."""
        new = ["--source", "source.schema", "--destination", "people.json", "--output", "b.crosswalk"]
        run("crosswalk", "new", *new)
        run("crosswalk", "add", "b.crosswalk", "RENAME > 'name' < ['Name']")
        run("correspondence", "derive", "b.crosswalk", "--release", "1", "--output", "columns.correspondence")
        return Path("columns.correspondence")

    def test_its_renames_are_added_to_another_crosswalk(self, people, columns):
        made = told("crosswalk", "derive", people, "--correspondence", columns)
        assert [action["script"] for action in made["actions"]] == ["RENAME > 'name' < ['Name']"]
        assert made["findings"] == [] and scripts(people) == ["RENAME > 'name' < ['Name']"]
        saved = json.loads(people.read_text("utf-8"))["actions"][0]["reason"]["reference"]
        assert saved["source"] == str(columns)

    def test_a_proposal_for_a_new_source_is_reviewed_then_derived(self, people, columns):
        propose = ["--schema", "source.schema", "--release", "1", "--output", "proposed.correspondence"]
        run("correspondence", "propose", columns, *propose)
        printed = run("crosswalk", "derive", people, "--correspondence", "proposed.correspondence").stdout
        assert "[whyqd:mapping-unreviewed]" in printed and scripts(people) == []
        review = ["correspondence", "review", "proposed.correspondence"]
        assert told(*review, "--source-term", "Amount", "--release", "2", code=1)["error"]["code"] == (
            "mapping-not-proposed"
        )
        run(*review, "--source-term", "Name", "--release", "2")
        run("crosswalk", "derive", people, "--correspondence", "proposed.correspondence")
        assert scripts(people) == ["RENAME > 'name' < ['Name']"]
        run(*review, "--release", "3", code=2)

    def test_a_column_already_read_is_reported_and_left(self, people, columns):
        run("crosswalk", "add", people, "RENAME > 'kind' < ['Name']")
        printed = run("crosswalk", "derive", people, "--correspondence", columns).stdout
        assert "Fact: Action 0 already reads `Name`, so no action is derived for it. [whyqd:mapping-in-use]" in printed
        assert "No actions derived." in printed and scripts(people) == ["RENAME > 'kind' < ['Name']"]


class TestTermColumns:
    def test_a_column_named_for_a_term_is_proposed_as_the_command_that_adds_it(self, folder, monkeypatch):
        monkeypatch.setattr(settings, "WHYQD_STORE", "")
        terms = [{"code": "EPR", "label": "Empty property"}, {"code": "SBR", "label": "Small business"}]
        written(json.dumps({"name": "reliefs", "release": "1", "terms": terms}), "reliefs.termlist")
        new = ["--term-list", "reliefs.termlist", "--release", "1", "--output", "r.correspondence"]
        run("correspondence", "new", *new)
        run("correspondence", "add", "r.correspondence", "--source-term", "SSB", "--to", "SBR", "--release", "1")
        written("Ref,SSB\n1,0\n2,120\n")
        written(json.dumps({"name": "d", "fields": [{"name": "relief", "type": "string"}]}), "d.json")
        cited = ["--reference", "reliefs.termlist"]
        run("schema", "field", "d.json", "relief", "--term-list", "reliefs.termlist", "--term-value", "code")
        run("source", "derive", "source.csv")
        run("schema", "derive", "source.data")
        run("schema", "field", "source.schema", "SSB", "--type", "number", "--categories-as-boolean")
        new = ["--source", "source.schema", "--destination", "d.json", "--output", "a.crosswalk"]
        run("crosswalk", "new", *new, *cited)
        found = run("crosswalk", "diagnose", "a.crosswalk", "--propose", "--reference", "r.correspondence", *cited)
        assert (
            "Fact: Source field `SSB` is named for `SBR`, a term of destination field `relief`, in correspondence "
            "`r` (1). No action reads it. [whyqd:column-term]"
        ) in found.stdout
        (proposed,) = [line for line in found.stdout.splitlines() if line.startswith("Proposed: ")]
        typed = shlex.split(proposed.removeprefix("Proposed: "))
        assert typed[:3] == ["whyqd", "crosswalk", "add"]
        run(*typed[1:], *cited)
        assert scripts(Path("a.crosswalk")) == ["CATEGORISE > 'relief'::'SBR' < 'SSB'::[True]"]


class TestExtensions:
    def test_one_specified_once_from_its_package_and_then_used(self, people, folder, monkeypatch):
        entry_points = {
            "whyqd.actions": {"EXT_NORMALISE_ADDRESS": "Action"},
            "whyqd.types": {"ext_postcode": "Extension"},
        }
        install(folder, "whyqd-postal", "1.4.0", entry_points)
        monkeypatch.syspath_prepend(str(folder))
        for _ in range(2):
            run("crosswalk", "set", people, "--extension", "EXT_NORMALISE_ADDRESS")
        saved = json.loads(people.read_text("utf-8"))["extensions"]
        assert saved == [
            {"name": "EXT_NORMALISE_ADDRESS", "kind": "action", "distribution": "whyqd-postal", "version": ">=1.4.0,<2"}
        ]
        run("crosswalk", "add", people, "EXT_NORMALISE_ADDRESS > 'kind' < ['Name']")
        run("schema", "set", "people.json", "--extension", "ext_postcode")
        assert [e["name"] for e in json.loads(Path("people.json").read_text("utf-8"))["extensions"]] == ["ext_postcode"]

    def test_an_extension_that_is_not_installed_is_refused_as_missing(self, people):
        refused = told("crosswalk", "set", people, "--extension", "EXT_NOT_INSTALLED", code=3)["error"]
        assert refused["code"] == "extension-not-provided"
        refused = told("schema", "set", "people.json", "--extension", "ext_not_installed", code=3)["error"]
        assert refused["code"] == "extension-not-provided"

    def test_a_name_without_the_prefix_is_refused(self, people):
        assert told("crosswalk", "set", people, "--extension", "NOT_PREFIXED", code=1)["error"]["code"] == (
            "extension-prefix"
        )

    def test_set_with_nothing_to_change_is_a_usage_error(self, people):
        run("crosswalk", "set", people, code=2)


class TestCrosswalkActions:
    def test_a_field_without_categories_says_which_commands_give_it_them(self, people):
        refused = told("crosswalk", "add", people, "CATEGORISE > 'name'::'a' < 'Name'::['b']", code=1)["error"]
        assert refused["code"] == "field-no-categories"
        for command in ("whyqd schema field", "--categories-from", "whyqd crosswalk set"):
            assert command in refused["advice"]

    def test_one_at_a_time_in_order_or_before_another(self, people):
        run("crosswalk", "add", people, "RENAME > 'name' < ['Name']", "--reason", "The same")
        run("crosswalk", "add", people, "DEBLANK", "--before", 0)
        assert told("crosswalk", "show", people) == {
            "crosswalk": "a",
            "actions": [
                {"action": 0, "script": "DEBLANK"},
                {"action": 1, "script": "RENAME > 'name' < ['Name']", "reason": "The same"},
            ],
        }
        assert told("crosswalk", "add", people, "DEDUPE", "--before", 2, code=1)["error"]["code"] == "action-absent"
        run("crosswalk", "remove", people, 0)
        assert scripts(people) == ["RENAME > 'name' < ['Name']"]
        assert told("crosswalk", "remove", people, 1, code=1)["error"]["code"] == "action-absent"

    def test_rows_as_the_file_numbers_them_or_as_whyqd_does(self, people):
        run("crosswalk", "add", people, "DELETE_ROWS", "--rows", "4:5,9", "--data", "source.data")
        run("crosswalk", "add", people, "DELETE_ROWS", "--index", "0:1,5")
        assert scripts(people) == ["DELETE_ROWS < [0, 1, 5]"] * 2
        for given in (("--rows", 4), ("--rows", 4, "--index", 0)):
            assert told("crosswalk", "add", people, "DELETE_ROWS", *given, code=1)["error"]["code"] == "action-reads"
        header = told("crosswalk", "add", people, "DELETE_ROWS", "--rows", 3, "--data", "source.data", code=1)
        assert header["error"]["code"] == "rows-absent"

    def test_what_an_action_reads_is_named_once(self, people):
        for action, given in (
            ("PIVOT_LONGER > ['kind', 'amount'] < ['Amount', 'Odd, name']", ("--columns", "B:C")),
            ("DELETE_ROWS < [0]", ("--rows", 4)),
        ):
            refused = told("crosswalk", "add", people, action, *given, "--data", "source.data", code=1)["error"]
            assert refused["code"] == "action-reads" and "once" in refused["message"]

    def test_columns_by_their_letters(self, people):
        run("crosswalk", "add", people, "UNITE > 'kind' < ', '", "--columns", "A,C", "--data", "source.data")
        run(
            "crosswalk", "add", people, "PIVOT_LONGER > ['kind', 'amount']", "--columns", "B:C", "--data", "source.data"
        )
        assert scripts(people) == [
            "UNITE > 'kind' < ', '::['Name', 'Odd, name']",
            "PIVOT_LONGER > ['kind', 'amount'] < ['Amount', 'Odd, name']",
        ]

    def test_a_file_of_actions_is_added_whole_or_not_at_all(self, people):
        written("# a note\n\nDELETE_ROWS --rows 4:5\n  RENAME > 'kind' < ['Nope']\n", "actions.txt")
        refused = told("crosswalk", "add", people, "--file", "actions.txt", "--data", "source.data", code=1)["error"]
        assert refused["code"] == "field-unknown" and refused["message"].startswith("Line 4: ")
        assert scripts(people) == []
        written("﻿DELETE_ROWS --rows 4:5\nUNITE > 'kind' < ', ' --columns A:B\nDEDUPE\n", "actions.txt")
        run("crosswalk", "add", people, "--file", "actions.txt", "--data", "source.data")
        written("DEBLANK\nDEDUPE\n", "more.txt")
        run("crosswalk", "add", people, "--file", "more.txt", "--before", 0)
        assert scripts(people) == [
            "DEBLANK",
            "DEDUPE",
            "DELETE_ROWS < [0, 1]",
            "UNITE > 'kind' < ', '::['Name', 'Amount']",
            "DEDUPE",
        ]

    def test_one_source_of_actions(self, people):
        written("DEBLANK\n", "actions.txt")
        run("crosswalk", "add", people, code=2)
        run("crosswalk", "add", people, "DEBLANK", "--file", "actions.txt", code=2)
        run("crosswalk", "add", people, "--file", "actions.txt", "--index", 0, code=2)

    def test_a_name_a_shell_may_have_changed(self, people):
        typed = told("crosswalk", "add", people, "RENAME > 'kind' < ['Costs ']", code=1)["error"]
        assert "a shell may have changed it" in typed["message"]

    @pytest.mark.parametrize("name", NAMES)
    def test_any_name_is_read_from_a_file_and_by_its_letter(self, folder, name):
        written(pl.DataFrame({name: ["1"], "Other": ["2"]}).write_csv())
        written(json.dumps({"name": "d", "fields": [{"name": "kind", "type": "string"}]}), "d.json")
        run("source", "derive", "source.csv")
        run("schema", "derive", "source.data")
        run("crosswalk", "new", "--source", "source.schema", "--destination", "d.json", "--output", "a.crosswalk")
        written(f"RENAME > 'kind' < ['{name}']\n", "actions.txt")
        run("crosswalk", "add", "a.crosswalk", "--file", "actions.txt")
        run("crosswalk", "add", "a.crosswalk", "RENAME > 'kind'", "--columns", "A", "--data", "source.data")
        assert scripts("a.crosswalk") == [f"RENAME > 'kind' < ['{name}']"] * 2
        run("transform", "run", "a.crosswalk", "source.data", "--output", "a.parquet")
        assert pl.read_parquet("a.parquet")["kind"].to_list() == ["1"]


class TestCrosswalkChecks:
    def test_a_fault_is_refused_and_each_reported(self, people):
        run("crosswalk", "add", people, "DELETE_ROWS", "--index", "90")
        assert told("crosswalk", "validate", people, code=1)["error"]["code"] == "crosswalk-required"
        found = told("crosswalk", "diagnose", people, "--data", "source.data")["findings"]
        assert [(f["code"], f.get("action")) for f in found] == [("row-past-end", 0), ("crosswalk-required", None)]
        run("crosswalk", "remove", people, 0)
        run("crosswalk", "add", people, "RENAME > 'name' < ['Name']")
        assert told("crosswalk", "validate", people, "--data", "source.data") == {"valid": "a", "actions": 1}

    def test_an_action_whyqd_refuses_can_be_listed_and_removed(self, people):
        run("crosswalk", "add", people, "RENAME > 'name' < ['Name']")
        saved = json.loads(people.read_text())
        saved["actions"].append(
            {**saved["actions"][0], "uuid": "01a273e5-8f00-75e9-b8fb-42ccfae2d279", "script": "NOPE"}
        )
        people.write_text(json.dumps(saved))
        assert told("crosswalk", "validate", people, code=1)["error"]["code"] == "action-unknown"
        assert told("crosswalk", "diagnose", people, "--propose")["proposals"][0]["value"] == 1
        assert scripts(people) == ["RENAME > 'name' < ['Name']", "NOPE"]
        run("crosswalk", "remove", people, 1)
        run("crosswalk", "validate", people)

    def test_a_schema_changed_is_given_again_and_its_actions_kept(self, people):
        run("crosswalk", "add", people, "RENAME > 'amount' < ['Amount']")
        run("schema", "field", "source.schema", "Amount", "--type", "number", "--currency-mark", "£")
        run("crosswalk", "set", people, "--source", "source.schema")
        assert scripts(people) == ["RENAME > 'amount' < ['Amount']"]
        held = qd.CrosswalkDefinition(crosswalk=people)
        assert held.schema_source.fields.get(name="Amount").policy.rules.currency == ["£"]
        run("schema", "field", "source.schema", "Amount", "--clear-policy", "--type", "string")
        run("crosswalk", "set", people, "--source", "source.schema")
        assert qd.CrosswalkDefinition(crosswalk=people).schema_source.fields.get(name="Amount").policy is None
        before = people.read_bytes()
        written(json.dumps({"name": "other", "fields": [{"name": "else", "type": "string"}]}), "other.json")
        assert (
            told("crosswalk", "set", people, "--destination", "other.json", code=1)["error"]["code"] == "field-unknown"
        )
        assert people.read_bytes() == before
        run("crosswalk", "set", people, code=2)

    def test_the_actions(self):
        every = told("crosswalk", "actions")
        assert [entry["name"] for entry in every] == [a.name for a in qd.CrosswalkDefinition.catalogue().actions]
        assert "SEPARATE > [" in run("crosswalk", "actions", "separate").stdout
        assert told("crosswalk", "actions", "nope", code=1)["error"]["code"] == "action-unknown"


class TestTransform:
    @pytest.fixture
    def ready(self, people):
        run("crosswalk", "add", people, "RENAME > 'name' < ['Name']")
        run("crosswalk", "add", people, "RENAME > 'amount' < ['Amount']")
        return people

    def test_a_run_says_how_much_of_each_field_it_filled_and_not_with_what(self, folder):
        written("Name,Code,Other\na,x,\nb secret,y,y\nc,,\n")
        fields = [
            {"name": "name", "type": "string"},
            {"name": "empty", "type": "boolean"},
            {"name": "kinds", "type": "list", "constraints": {"enum": [{"name": "one"}, {"name": "two"}]}},
        ]
        written(json.dumps({"name": "d", "fields": fields}), "d.json")
        run("source", "derive", "source.csv")
        run("schema", "derive", "source.data")
        for field in ("Code", "Other"):
            run("schema", "field", "source.schema", field, "--categories-from", "source.data")
        run("crosswalk", "new", "--source", "source.schema", "--destination", "d.json", "--output", "a.crosswalk")
        actions = [
            "RENAME > 'name' < ['Name']",
            "CATEGORISE > 'empty'::False < 'Code'::['x']",
            # Each fills the list's next place
            "CATEGORISE > 'kinds'::'one' < 'Code'::['x']",
            "CATEGORISE > 'kinds'::'two' < 'Other'::['y']",
        ]
        run("crosswalk", "add", "a.crosswalk", "--file", written("\n".join(actions), "actions.txt"))
        ran = told("transform", "run", "a.crosswalk", "source.data", "--output", "a.parquet")
        assert [(f["field"], f["type"], f["filled"]) for f in ran["fields"]] == [
            ("name", "string", 3),
            ("empty", "boolean", 1),
            ("kinds", "list", 2),
        ]
        assert pl.read_parquet("a.parquet")["kinds"].to_list() == [["one", None], [None, "two"], [None, None]]
        plain = run("transform", "run", "a.crosswalk", "source.data", "--output", "a.parquet", "--replace").stdout
        assert "Rows filled" in plain and "secret" not in plain

    @pytest.mark.parametrize(
        "dtype, cells, options",
        [
            ("date", ["31.12.2024", "04.01.1997"], "--type date --format dd.MM.yyyy"),
            (
                "number",
                ["€1.234,50", "€1.234.567,5"],
                '--type number --decimal-char , --group-char . --currency-mark "€"',
            ),
            ("number", ["1e3", "5%"], "--type number --percent % --exponent --decimal-char ."),
        ],
        ids=["date", "marks", "rules"],
    )
    def test_a_proposed_policy_is_typed_as_it_is_printed(self, folder, dtype, cells, options):
        name = 'The "$US" price'
        rows = "\n".join([name.replace('"', '""').join('""'), *(f'"{cell}"' for cell in cells)])
        written(rows + "\n")
        written(json.dumps({"name": "d", "fields": [{"name": "a", "type": dtype}]}), "d.json")
        run("source", "derive", "source.csv")
        run("schema", "derive", "source.data")
        run("crosswalk", "new", "--source", "source.schema", "--destination", "d.json", "--output", "a.crosswalk")
        run("crosswalk", "add", "a.crosswalk", f"RENAME > 'a' < ['{name}']")
        ask = ["transform", "diagnose", "a.crosswalk", "source.data", "--propose"]
        (typed,) = re.findall(r"Proposed: `whyqd (.*?)`\. ", run(*ask).stdout)
        assert set(shlex.split(options)) == set(shlex.split(typed)[4:])
        run(*shlex.split(typed.replace("SCHEMA", "source.schema")))
        run("crosswalk", "set", "a.crosswalk", "--source", "source.schema")
        assert run(*ask).stdout.strip() == NOTHING

    def test_blank_text_fills_no_row(self, folder):
        written("Code,Space\na, \nb,x\n")
        fields = [{"name": name, "type": "string"} for name in ("code", "space", "note")]
        written(json.dumps({"name": "d", "fields": fields}), "d.json")
        run("source", "derive", "source.csv")
        run("schema", "derive", "source.data")
        run("crosswalk", "new", "--source", "source.schema", "--destination", "d.json", "--output", "a.crosswalk")
        run("crosswalk", "add", "a.crosswalk", "RENAME > 'code' < ['Code']")
        run("crosswalk", "add", "a.crosswalk", "RENAME > 'space' < ['Space']")
        run("crosswalk", "add", "a.crosswalk", "NEW > 'note' < ['']")
        ran = told("transform", "run", "a.crosswalk", "source.data", "--output", "a.parquet")
        assert pl.read_parquet("a.parquet").select("space", "note").rows() == [(" ", ""), ("x", "")]
        assert [(f["field"], f["filled"]) for f in ran["fields"]] == [("code", 2), ("space", 1), ("note", 0)]

    def test_findings_alike_in_many_fields_are_told_once(self):
        run("source", "derive", WORLD_BANK, "--sheet", "Data", "--skip-rows", 3, "--output", "urban.data")
        run("schema", "derive", "urban.data")
        pivot = ("PIVOT_LONGER > ['year', 'values']", "--columns", "E:BL", "--data", "urban.data")
        for name, dtype in (("a", "string"), ("b", "number")):
            fields = [{"name": "year", "type": "year"}, {"name": "values", "type": dtype}]
            written(json.dumps({"name": name, "fields": fields}), f"{name}.json")
            files = ("--destination", f"{name}.json", "--output", f"{name}.crosswalk")
            run("crosswalk", "new", "--source", "urban.schema", *files)
            run("crosswalk", "add", f"{name}.crosswalk", *pivot)
        # A workbook's numbers kept as text may have lost something, and as numbers have not
        assert told("transform", "run", "b.crosswalk", "urban.data", "--output", "b.parquet")["warnings"] == []
        ran = run("transform", "run", "a.crosswalk", "urban.data", "--output", "a.parquet").stdout
        assert "Warning: `stored-as-other-type` in 59 fields, " in ran and "`1962`, and 56 more." in ran
        found = run("transform", "diagnose", "a.crosswalk", "urban.data").stdout
        assert len(found.splitlines()) == 2 and "The same in 58 other fields" in found and "`2018`" in found
        assert len(told("transform", "diagnose", "a.crosswalk", "urban.data")["findings"]) == 59

    def test_a_halt_says_where_and_not_what(self, ready, folder):
        before = sorted(folder.iterdir())
        refused = run("transform", "run", ready, "source.data", "--output", "a.csv", "--json", code=1)
        assert json.loads(refused.stdout)["error"]["fields"] == [
            {"field": "amount", "codes": ["undeclared-character"], "cells": 1, "first": 6}
        ]
        told_text = run("transform", "run", ready, "source.data", "--output", "a.csv", code=1)
        assert "first at line 6" in told_text.stderr
        assert not any("secret" in result.output for result in (refused, told_text))
        assert sorted(folder.iterdir()) == before
        (error,) = [f for f in told("transform", "diagnose", ready, "source.data")["findings"] if f["kind"] == "error"]
        assert (error["rows"], error["fileRows"]) == ([2], [6])
        assert "at line 6" in error["message"] and "x secret" in error["message"]

    def test_a_halt_names_a_mark_and_never_text(self, folder):
        written('Amount\n"1,234"\n5 secret\n<2\n')
        written(json.dumps({"name": "d", "fields": [{"name": "amount", "type": "number"}]}), "d.json")
        run("source", "derive", "source.csv")
        run("schema", "derive", "source.data")
        run("crosswalk", "new", "--source", "source.schema", "--destination", "d.json", "--output", "a.crosswalk")
        run("crosswalk", "add", "a.crosswalk", "RENAME > 'amount' < ['Amount']")
        refused = run("transform", "run", "a.crosswalk", "source.data", "--output", "a.csv", code=1)
        assert "(undeclared-character: `,` and `<`)" in refused.stderr and "secret" not in refused.output
        as_json = run("transform", "run", "a.crosswalk", "source.data", "--output", "a.csv", "--json", code=1)
        assert json.loads(as_json.stdout)["error"]["fields"][0]["marks"] == [",", "<"]

    @pytest.mark.parametrize("ending", ["parquet", "feather", "csv", "xlsx"])
    def test_an_output_is_written_as_named_and_proved(self, ready, ending):
        run("crosswalk", "add", ready, "DELETE_ROWS", "--rows", 6, "--data", "source.data", "--before", 0)
        output = f"out.v2.{ending}"
        ran = told("transform", "run", ready, "source.data", "--output", output, "--provenance")
        beside = [f"{output}-metadata.json"] if ending == "csv" else []
        assert ran["written"] == [output, "out.v2.transform", *beside, "out.v2.transform.prov.jsonld"]
        assert all(Path(path).is_file() for path in ran["written"])
        assert (ran["rows"], ran["columns"]) == (5, 2)
        assert told("transform", "validate", "out.v2.transform")["output"] == output
        assert json.loads(run("transform", "provenance", "out.v2.transform").stdout)["@graph"]
        again = told("transform", "run", ready, "source.data", "--output", output, code=1)
        assert again["error"]["code"] == "output-exists"
        Path(output).rename(f"moved.{ending}")
        assert told("transform", "validate", "out.v2.transform", code=1)["error"]["code"] == "source-missing"
        other = told("transform", "validate", "out.v2.transform", "--output", "people.json", code=4)
        assert other["error"]["code"] == "output-changed"
        run("transform", "validate", "out.v2.transform", "--output", f"moved.{ending}")
        written("title\n\nName,Amount\na,1\n")
        changed = told("transform", "validate", "out.v2.transform", "--output", f"moved.{ending}", code=4)
        assert changed["error"]["code"] == "source-changed"

    def test_an_ending_that_is_not_its_formats(self, ready):
        run("crosswalk", "add", ready, "DELETE_ROWS", "--index", 2, "--before", 0)
        for output, code in (("a.prq", "output-ending"), ("a.pdf", "format-unwritable"), ("a.doc", "format-unknown")):
            assert told("transform", "run", ready, "source.data", "--output", output, code=1)["error"]["code"] == code

    def test_strict_halts_on_what_a_run_would_say_to_check(self, folder):
        written("a\n£5\n")
        written(json.dumps({"name": "d", "fields": [{"name": "n", "type": "number"}]}), "d.json")
        run("source", "derive", "source.csv")
        run("schema", "derive", "source.data")
        run("crosswalk", "new", "--source", "source.schema", "--destination", "d.json", "--output", "a.crosswalk")
        run("crosswalk", "add", "a.crosswalk", "RENAME > 'n' < ['a']")
        refused = told("transform", "run", "a.crosswalk", "source.data", "--output", "a.csv", "--strict", code=1)
        assert refused["error"]["fields"][0]["codes"] == ["currency-read"]
        plain = run("transform", "run", "a.crosswalk", "source.data", "--output", "a.csv")
        assert "Warning: `currency-read` in 1 field, 1 cell: `n`." in plain.stdout and not plain.stderr
        assert "£5" not in plain.stdout

    def test_a_preview_of_each_action(self, ready):
        found = told("transform", "preview", ready, "source.data", "--rows", 1)
        assert [(s["action"], s["height"], s["rows"]) for s in found["actions"]] == [
            (0, 6, [{"__row__": 0, "Name": "a", "name": "a"}]),
            (1, 6, [{"__row__": 0, "Amount": "1", "amount": "1"}]),
        ]
        assert "conformed" not in found and found["failed"][0]["field"] == "amount"

    def test_a_tutorial_gives_the_output_python_gives(self, folder):
        """World Bank urban population, wide to long, as `test_tutorial_2.py` builds it."""
        kinds = {"indicator_code": "string", "country_name": "string", "country_code": "string"}
        kinds |= {"indicator_name": "string", "year": "year", "values": "number"}
        written(
            json.dumps({"name": "urban", "fields": [{"name": n, "type": t} for n, t in kinds.items()]}), "urban.json"
        )
        actions = ["DEBLANK", "DEDUPE", "PIVOT_LONGER > ['year', 'values'] --columns E:BL"]
        actions += [f"RENAME > '{n.lower().replace(' ', '_')}' < ['{n}']" for n in ("Indicator Code", "Indicator Name")]
        actions += [f"RENAME > '{n.lower().replace(' ', '_')}' < ['{n}']" for n in ("Country Code", "Country Name")]
        written("\n".join(actions), "actions.txt")
        run("source", "derive", WORLD_BANK, "--sheet", "Data", "--skip-rows", 3, "--output", "urban.data")
        run("schema", "derive", "urban.data")
        run(
            "crosswalk", "new", "--source", "urban.schema", "--destination", "urban.json", "--output", "urban.crosswalk"
        )
        run("crosswalk", "add", "urban.crosswalk", "--file", "actions.txt", "--data", "urban.data")
        run("transform", "run", "urban.crosswalk", "urban.data", "--output", "urban.parquet")
        run("transform", "validate", "urban.transform")

        source = qd.DataSourceDefinition()
        source.derive_model(source=WORLD_BANK, mimetype="xlsx", dialect={"skipRows": 3}, sheet="Data")
        origin, destination = qd.SchemaDefinition(), qd.SchemaDefinition(source="urban.json")
        origin.derive_model(data=source.get)
        crosswalk = qd.CrosswalkDefinition(schema_source=origin, schema_destination=destination)
        years = [c.name for c in source.get.columns][4:]
        crosswalk.actions.add_multi(terms=[*actions[:2], f"PIVOT_LONGER > ['year', 'values'] < {years}", *actions[3:]])
        transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=source.get)
        transform.process()
        transform.save(path="python.parquet")
        assert pl.read_parquet("urban.parquet").equals(pl.read_parquet("python.parquet"))


FORMATS = [f"http://edamontology.org/format_{n}" for n in (2305, 2330, 2333)]


def formats(version: str) -> str:
    path = f"formats-{version}.termlist"
    roots = [arg for root in FORMATS for arg in ("--root", root)]
    run("termlist", "derive", DATA / "term-lists" / f"edam-{version}.owl", *roots, "--output", path)
    return path


class TestMatching:
    def test_a_long_list_is_narrowed(self):
        written("a\n" + "\n".join(f"Relief {n}" for n in range(300)) + "\nrelief 12 (old)\n")
        run("source", "derive", "source.csv")
        found = told("source", "values", "source.data", "a", "--matching", "RELIEF 12", "--limit", 3)
        assert (found["distinct"], found["matching"], len(found["values"])) == (301, 12, 3)
        assert (
            "9 more not shown"
            in run("source", "values", "source.data", "a", "--matching", "relief 12", "--limit", 3).stdout
        )
        run("schema", "derive", "source.data")
        run("schema", "field", "source.schema", "a", "--categories-from", "source.data")
        field = told("schema", "field", "source.schema", "a", "--matching", "old")
        assert field["categories"] == 301
        assert [c["name"] for c in field["field"]["constraints"]["enum"]] == ["relief 12 (old)"]
        assert "none matching" in run("schema", "field", "source.schema", "a", "--matching", "nope").stdout
        assert len(qd.SchemaDefinition(source="source.schema").fields.get(name="a").constraints.category) == 301


@pytest.fixture
def tracks(folder, monkeypatch):
    """A crosswalk categorising a source's file formats by EDAM 1.25's, and the options giving that list."""
    monkeypatch.setattr(settings, "WHYQD_STORE", "")
    run("source", "derive", DATA / "term-lists" / "source.csv", "--output", "tracks.data")
    run("schema", "derive", "tracks.data")
    run("schema", "field", "tracks.schema", "format", "--categories-from", "tracks.data")
    written(json.dumps({"name": "fair", "fields": [{"name": "kind", "type": "string"}]}), "fair.json")
    run("schema", "field", "fair.json", "kind", "--term-list", formats("1.25"))
    cited = ["--reference", "formats-1.25.termlist"]
    new = ["--source", "tracks.schema", "--destination", "fair.json", "--output", "tracks.crosswalk"]
    run("crosswalk", "new", *new, *cited)
    pairs = {"GFF3": "GFF3", "GTF": "GTF", "BED": "BED", "Tabix index file format": "tabix index"}
    actions = [f"CATEGORISE > 'kind'::'{term}' < 'format'::['{label}']" for term, label in pairs.items()]
    written("\n".join(actions), "actions.txt")
    run("crosswalk", "add", "tracks.crosswalk", "--file", "actions.txt", *cited)
    return cited


class TestTermLists:
    def test_a_list_is_made_as_the_library_makes_it(self):
        path = formats("1.25")
        library = qd.TermListDefinition()
        library.derive_model(source=DATA / "term-lists" / "edam-1.25.owl", roots=FORMATS)
        assert qd.TermListDefinition(source=path).checksum == library.checksum
        shown = told("termlist", "show", path, "--matching", "TABIX", "--limit", 1)
        assert (shown["count"], shown["matching"], len(shown["terms"])) == (5, 2, 1)
        refused = told("termlist", "derive", BASILDON, code=1)["error"]
        assert refused["code"] == "term-list-format" and "media type" in refused["message"]

    def test_every_term_is_shown_whole_by_all(self, folder):
        labels = [f"Relief {n}, for properties whose owners ask for it" for n in range(settings.REPORT_PLACES + 5)]
        terms = [{"code": f"R{n}", "label": label} for n, label in enumerate(labels)]
        written(json.dumps({"formatVersion": "2.0", "name": "reliefs", "release": "1", "terms": terms}), "r.termlist")
        part = run("termlist", "show", "r.termlist").stdout
        assert labels[0] not in part and "5 more not shown: raise `--limit`, add `--all`, or narrow" in part
        assert part.endswith("Cut at 40 characters: 100 labels. Add `--all` to show them whole.\n")
        whole = run("termlist", "show", "r.termlist", "--all").stdout
        assert all(label in whole for label in labels) and "not shown" not in whole and "Cut at" not in whole
        assert len(told("termlist", "show", "r.termlist", "--all")["terms"]) == len(labels)
        assert len(told("termlist", "show", "r.termlist", "--all", "--matching", "Relief 1")["terms"]) == 16
        for limit in (3, settings.REPORT_PLACES):
            assert "--all" in run("termlist", "show", "r.termlist", "--all", "--limit", limit, code=2).stderr

    def test_a_cited_list_is_given_or_held(self, tracks, monkeypatch):
        field = qd.SchemaDefinition(
            source="fair.json", term_lists=[qd.TermListDefinition(source="formats-1.25.termlist")]
        ).fields.get(name="kind")
        assert field.termList.source == "http://edamontology.org"
        for command in (("schema", "show", "fair.json"), ("crosswalk", "validate", "tracks.crosswalk")):
            refused = told(*command, code=1)["error"]
            assert refused["code"] == "reference-missing"
            for way in ("--reference", "whyqd termlist store", "WHYQD_STORE"):
                assert way in refused["advice"]
            assert refused["advice"] in run(*command, code=1).stderr
            told(*command, *tracks)
        assert (
            told("schema", "show", "fair.json", "--reference", "fair.json", code=1)["error"]["code"] == "reference-kind"
        )
        hold = ["termlist", "store", "formats-1.25.termlist"]
        assert told(*hold, code=1)["error"]["code"] == "reference-folder"
        elsewhere = run(*hold, "--directory", "held")
        assert Path(elsewhere.stdout.removeprefix("Stored as ").strip().removesuffix(".")).is_file()
        assert "WHYQD_STORE" in elsewhere.stderr
        monkeypatch.setattr(settings, "WHYQD_STORE", "held")
        assert not run(*hold).stderr
        told("crosswalk", "validate", "tracks.crosswalk")

    def test_citing_a_list_says_what_the_next_command_needs(self, tracks, monkeypatch):
        cite = ["schema", "field", "fair.json", "kind", "--term-list", "formats-1.25.termlist"]
        for asked in ([], ["--json"]):
            assert "`--reference formats-1.25.termlist`" in run(*cite, *asked).stderr
        assert not run("schema", "field", "fair.json", "kind", *tracks).stderr
        monkeypatch.setattr(settings, "WHYQD_STORE", "held")
        run("termlist", "store", "formats-1.25.termlist")
        assert not run(*cite).stderr

    def test_a_transform_on_a_cited_list_is_run_and_proved(self, tracks):
        run("transform", "run", "tracks.crosswalk", "tracks.data", "--output", "tracks.parquet", *tracks)
        assert pl.read_parquet("tracks.parquet")["kind"][0] == "http://edamontology.org/format_1975"
        told("transform", "validate", "tracks.transform", *tracks)
        told("transform", "diagnose", "tracks.crosswalk", "tracks.data", *tracks)
        told("transform", "preview", "tracks.crosswalk", "tracks.data", *tracks)
        assert "@graph" in run("transform", "provenance", "tracks.transform", *tracks).stdout

    def test_moving_to_the_next_version(self, tracks):
        now = formats("live")
        (change,) = told("termlist", "changes", "formats-1.25.termlist", now)
        assert change["code"] == "term-deprecated"
        ask = ["crosswalk", "diagnose", "tracks.crosswalk", "--moving-to", now, "--propose", *tracks]
        report = told(*ask)
        assert [(f["code"], f["action"]) for f in report["findings"]] == [("term-deprecated", 3)]
        instead = report["proposals"][0]["value"]
        assert f"Proposed, action 3: name `{instead}`." in run(*ask).stdout
        run("crosswalk", "remove", "tracks.crosswalk", 3, *tracks)
        run(
            "crosswalk",
            "add",
            "tracks.crosswalk",
            f"CATEGORISE > 'kind'::'{instead}' < 'format'::['tabix index']",
            *tracks,
        )
        run("schema", "field", "fair.json", "kind", "--term-list", now, *tracks)
        run("crosswalk", "set", "tracks.crosswalk", "--destination", "fair.json", "--reference", now)
        assert told("crosswalk", "diagnose", "tracks.crosswalk", "--reference", now)["findings"] == []
        run(
            "transform",
            "run",
            "tracks.crosswalk",
            "tracks.data",
            "--output",
            "tracks.csv",
            "--strict",
            "--reference",
            now,
        )

    def test_a_private_list_is_cited_by_its_file(self, folder):
        terms = [{"code": "EPR", "label": "Empty property"}, {"code": "SBR", "label": "Small business"}]
        written(json.dumps({"name": "reliefs", "release": "1", "terms": terms}), "reliefs.termlist")
        written(json.dumps({"name": "d", "fields": [{"name": "kind", "type": "string"}]}), "d.json")
        made = told("schema", "field", "d.json", "kind", "--term-list", "reliefs.termlist", "--term-value", "code")
        assert (made["field"]["termList"]["source"], made["field"]["termValue"]) == ("reliefs.termlist", "code")
        run("schema", "field", "d.json", "kind", "--term-list", "reliefs.termlist", "--categories-as-boolean", code=2)


class TestCorrespondences:
    @pytest.fixture
    def mapped(self, tracks):
        made = ["--field", "kind", "--release", "1", "--output", "kinds.correspondence"]
        assert told("correspondence", "derive", "tracks.crosswalk", *made, *tracks)["count"] == 4
        run("source", "derive", DATA / "correspondences" / "source-b.csv", "--output", "b.data")
        return tracks

    def test_one_started_from_its_term_list_and_used(self, folder, monkeypatch):
        (folder / "store").mkdir()
        monkeypatch.setattr("whyqd.parsers.reference.settings.WHYQD_STORE", "store")
        terms = [{"code": "EPR", "label": "Empty property"}, {"code": "SBR", "label": "Small business"}]
        written(json.dumps({"name": "reliefs", "release": "1", "terms": terms}), "reliefs.termlist")
        run("termlist", "store", "reliefs.termlist")
        new = [
            "correspondence",
            "new",
            "--term-list",
            "reliefs.termlist",
            "--release",
            "1",
            "--output",
            "r.correspondence",
        ]
        assert told(*new)["count"] == 0
        assert told(*new, code=1)["error"]["code"] == "output-exists"
        made = json.loads(Path("r.correspondence").read_text("utf-8"))
        assert (made["name"], made["object"]["source"], made["object"]["version"]) == ("r", "reliefs.termlist", "1")
        for source, code in (("empty", "EPR"), ("small", "SBR")):
            run("correspondence", "add", "r.correspondence", "--source-term", source, "--to", code, "--release", "1")
        run("correspondence", "store", "r.correspondence")
        written("Kind\nempty\nsmall\n")
        written(json.dumps({"name": "d", "fields": [{"name": "kind", "type": "string"}]}), "d.json")
        run("schema", "field", "d.json", "kind", "--term-list", "reliefs.termlist", "--term-value", "code")
        run("source", "derive", "source.csv")
        run("schema", "derive", "source.data")
        run("schema", "field", "source.schema", "Kind", "--categories-from", "source.data")
        run("crosswalk", "new", "--source", "source.schema", "--destination", "d.json", "--output", "a.crosswalk")
        run("crosswalk", "add", "a.crosswalk", "CATEGORISE > 'kind' < 'Kind'", "--correspondence", "r.correspondence")
        run("transform", "run", "a.crosswalk", "source.data", "--output", "a.parquet")
        assert pl.read_parquet("a.parquet")["kind"].to_list() == ["EPR", "SBR"]

    def test_a_new_sources_labels_are_checked_proposed_and_added(self, mapped):
        (gap,) = told("correspondence", "diagnose", "kinds.correspondence", "b.data", "File format")
        assert (gap["code"], gap["count"]) == ("term-unmapped", 2) and "`gff3`" in gap["message"]
        labels = ["--data", "b.data", "--column", "File format", "--release", "2"]
        exact = told("correspondence", "propose", "kinds.correspondence", *labels, "--output", "exact.correspondence")
        assert [f["code"] for f in exact["findings"]] == ["term-unmatched"]
        run(
            "correspondence",
            "propose",
            "kinds.correspondence",
            *labels,
            "--match",
            "case",
            "--output",
            "b.correspondence",
        )
        shown = told("correspondence", "show", "b.correspondence", "--matching", "gff")
        assert {m["objectId"] for m in shown["mappings"]} == {"http://edamontology.org/format_1975"}
        term = ["--to", "http://edamontology.org/format_1975", "--reason", "Lower case"]
        added = told("correspondence", "add", "kinds.correspondence", "--source-term", "gff3", *term, "--release", "2")
        assert (added["release"], added["count"]) == ("2", 5)
        assert told("correspondence", "diagnose", "kinds.correspondence", "b.data", "File format") == []

    def test_mappings_from_a_file_or_to_nothing_on_purpose(self, mapped):
        written(json.dumps([{"subjectLabel": "odd", "objectId": "sssom:NoTermFound"}]), "more.json")
        run("correspondence", "add", "kinds.correspondence", "--mappings", "more.json", "--release", "2")
        run("correspondence", "add", "kinds.correspondence", "--source-term", "none", "--no-term", "--release", "3")
        shown = told("correspondence", "show", "kinds.correspondence", "--matching", "NoTermFound")
        assert [m["subjectLabel"] for m in shown["mappings"]] == ["odd", "none"]
        for wrong in ([], ["--source-term", "a"], ["--source-term", "a", "--to", "b", "--no-term"]):
            run("correspondence", "add", "kinds.correspondence", *wrong, "--release", "4", code=2)

    def test_an_action_cites_one(self, mapped):
        new = ["--source", "tracks.schema", "--destination", "fair.json", "--output", "cited.crosswalk"]
        run("crosswalk", "new", *new, *mapped)
        action = "CATEGORISE > 'kind' < 'format'"
        added = run("crosswalk", "add", "cited.crosswalk", action, "--correspondence", "kinds.correspondence", *mapped)
        assert "`whyqd correspondence store kinds.correspondence`" in added.stderr
        both = [*mapped, "--reference", "kinds.correspondence"]
        for name in ("cited", "tracks"):
            run("transform", "run", f"{name}.crosswalk", "tracks.data", "--output", f"{name}.parquet", *both)
        assert pl.read_parquet("cited.parquet").equals(pl.read_parquet("tracks.parquet"))
        told("transform", "validate", "cited.transform", *both)
        assert told("crosswalk", "validate", "cited.crosswalk", *mapped, code=1)["error"]["code"] == "reference-missing"

    def test_column_names(self, people):
        run("crosswalk", "add", people, "RENAME > 'name' < ['Name']")
        run("correspondence", "derive", people, "--release", "1", "--output", "columns.correspondence")
        written("NAME,Other\na,b\n", "next.csv")
        run("source", "derive", "next.csv")
        run("schema", "derive", "next.data")
        given = ["--schema", "next.schema", "--match", "case", "--release", "2", "--output", "next.correspondence"]
        assert told("correspondence", "propose", "columns.correspondence", *given)["count"] == 1
        run("correspondence", "propose", "columns.correspondence", *given, "--data", "next.data", code=2)


class TestCite:
    NAMED = ["--author", "A. N. Author", "--title", "People", "--year", "2026"]

    def cited(self, *args: object) -> dict:
        return json.loads(run("cite", *args, "--json").stdout)

    def test_every_kind_of_definition(self, folder, people):
        run("crosswalk", "add", people, "RENAME > 'name' < ['Name']")
        run("transform", "run", people, "source.data", "--output", "a.parquet")
        terms = [{"code": "a", "label": "A"}]
        written(json.dumps({"name": "letters", "release": "1", "terms": terms}), "letters.termlist")
        new = ["--term-list", "letters.termlist", "--release", "1", "--output", "letters.correspondence"]
        run("correspondence", "new", *new)
        kinds = {
            "source.data": "data source",
            "source.schema": "schema",
            people: "crosswalk",
            "a.transform": "transform",
            "letters.termlist": "term list",
            "letters.correspondence": "correspondence",
        }
        for file, kind in kinds.items():
            assert self.cited(file, *self.NAMED)["kind"] == kind
            assert self.cited(file)["citation"] == {"author": "A. N. Author", "title": "People", "year": 2026}
        told("transform", "validate", "a.transform")

    def test_an_update_changes_only_what_it_specifies(self, people):
        run("cite", "source.data", *self.NAMED)
        changed = self.cited("source.data", "--title", "Persons", "--url", "https://example.org/people")["citation"]
        assert (changed["author"], changed["title"], changed["year"]) == ("A. N. Author", "Persons", 2026)
        assert "url: https://example.org/people" in run("cite", "source.data").stdout

    def test_errors_change_nothing(self, people):
        before = Path("source.data").read_text("utf-8")
        assert "[whyqd:citation-none]" in run("cite", "source.data", code=1).stderr
        assert "`title`" in run("cite", "source.data", "--author", "A", code=1).stderr
        assert "[whyqd:citation-month]" in run("cite", "source.data", *self.NAMED, "--month", "June", code=1).stderr
        assert Path("source.data").read_text("utf-8") == before
        other = written('{"a": 1}', "other.json")
        assert "[whyqd:definition-source]" in run("cite", other, *self.NAMED, code=1).stderr


class TestWarnings:
    def test_only_whyqds_own_reach_the_person(self, people):
        run("crosswalk", "add", people, "RENAME > 'name' < ['Name']")
        assert run("transform", "run", people, "source.data", "--output", "a.csv").stderr == ""
        written('title\n\nName,Amount,"Odd, name"\na,1,k\n')
        assert "[whyqd:" in run("source", "validate", "source.data", code=4).stderr
