# SPDX-License-Identifier: BSD-3-Clause
"""The command line's sources and schemas: each command gives what the library gives, says why it refuses, ends with the
code it documents, and prints no cell of the data unless its help says so."""

import json
from pathlib import Path

import click
import pytest
from click.testing import CliRunner

import whyqd as qd
from whyqd.cli import DIALECT, RULED, kebab, whyqd
from whyqd.models import DialectModel, RulesModel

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
    return json.loads(run(*args, "--json", code=code).stdout)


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

    def test_every_setting_of_the_dialect_and_rule_has_an_option_or_another_way(self):
        assert set(DialectModel.model_fields) - set(DIALECT) == {"sheet", "encodingStep"}
        assert set(RulesModel.model_fields) - set(RULED) == {"monthNames", "dayPeriods", "cellFormats"}
        derive = {opt for p in whyqd.commands["source"].commands["derive"].params for opt in p.opts}
        assert {f"--{kebab(name)}" for name in DIALECT} | {"--sheet"} <= derive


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

    def test_every_sheet(self, folder):
        made = told("source", "derive", WORLD_BANK, "--all-sheets")
        assert sorted(made["written"]) == sorted(path.name for path in folder.iterdir())
        assert [layout["sheet"] for layout in made["layouts"]] == [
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
        assert told("source", "derive", source, "--format", "csv")["layouts"][0]["columns"] == ["a", "b"]


class TestSourceShow:
    def test_the_same_rows_by_either_number(self):
        run("source", "derive", WORLD_BANK, "--sheet", "Data", "--skip-rows", 3, "--output", "urban.data")
        by_row = told("source", "show", "urban.data", "--rows", "5:6", "--columns", "A:B")
        assert by_row == told("source", "show", "urban.data", "--keys", "0:1", "--columns", "A:B")
        assert [(r["rows"]["first"], r["key"], r["cells"]) for r in by_row["rows"]] == [
            (5, 0, ["Aruba", "ABW"]),
            (6, 1, ["Afghanistan", "AFG"]),
        ]
        shown = run("source", "show", "urban.data", "--rows", 5, "--columns", "A").stdout.splitlines()
        assert [line.split() for line in shown] == [["Row", "Key", "A", "Country", "Name"], ["5", "0", "Aruba"]]

    @pytest.mark.parametrize(
        "given, code",
        [((), "rows-numbering"), (("--rows", 4), "rows-absent"), (("--keys", 0, "--columns", "ZZ"), "columns-absent")],
    )
    def test_refused(self, given, code):
        run("source", "derive", WORLD_BANK, "--sheet", "Data", "--skip-rows", 3, "--output", "urban.data")
        assert told("source", "show", "urban.data", *given, code=1)["error"]["code"] == code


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


class TestSourceValidate:
    def test_a_changed_file_is_unproved(self):
        source = written("a,b\n1,2\n")
        run("source", "derive", source)
        assert told("source", "validate", "source.data") == {"proved": "source.csv"}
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
