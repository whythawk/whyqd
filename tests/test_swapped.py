# SPDX-License-Identifier: BSD-3-Clause
"""A column whose stored dates Excel swapped is warned of, and the policy that corrects it proposed, never applied."""

import re
import shlex
from datetime import datetime, time
from pathlib import Path

import openpyxl
import polars as pl
import pytest
from click.testing import CliRunner

import whyqd as qd
from whyqd.cli import whyqd
from whyqd.models import PolicyModel

DATA = Path(__file__).resolve().parent / "data"
STOCKPORT = DATA / "sample" / "stockport" / "2026-09-04-stockport-original.XLSX"
BASILDON = DATA / "raw-e07000066-tutorial-4.xlsx"
CODE = "dates-swapped"
CORRECTED = {"format": "dd/MM/yyyy", "rules": {"cellFormats": {"d": "yyyy-dd-MM"}}}
# Opened month first, so 1 April is stored as 4 January, and 13 April is left as text
SWAPPED = [datetime(2024, 1, 4), "13/04/2024", datetime(2024, 2, 5), "31/05/2024"]
PUBLISHED = ["2024-04-01", "2024-04-13", "2024-05-02", "2024-05-31"]
COLUMNS = {
    "start": SWAPPED,
    # A stored day above 12 shows that these were read as they were written
    "sound": [datetime(2024, 4, 1), "13/04/2024", datetime(2024, 5, 20), "31/05/2024"],
    # Excel would have stored this text's date, so it did not convert the column
    "typed": [datetime(2024, 4, 1), "02/04/2024", datetime(2024, 5, 2), "31/05/2024"],
    "stored": [datetime(2024, 4, 1), datetime(2024, 5, 2), datetime(2024, 5, 3), None],
    "text": ["13/04/2024", "14/04/2024", "15/04/2024", "31/05/2024"],
    # House numbers, one of which Excel took for a date, and none of the rest a date, having no month
    "address": [datetime(2003, 1, 2), "14/15/16", "44/53/55", "Flat 2"],
}


@pytest.fixture
def workbook(tmp_path):
    book = openpyxl.Workbook()
    book.active.append(["Dates of a list"])
    book.active.append(list(COLUMNS))
    for row in zip(*COLUMNS.values(), strict=True):
        book.active.append(row)
    book.save(tmp_path / "dates.xlsx")
    return tmp_path / "dates.xlsx"


def diagnose(source: Path, dialect: dict | None = None, **given) -> qd.models.ReportModel:
    return qd.DataSourceDefinition().diagnose(source=source, mimetype="XLSX", dialect=dialect, **given)[0]


def transform(
    source: Path, script: str, *, declared: dict | None = None, dtype: str = "date"
) -> qd.TransformDefinition:
    """A transform of one column, its source field declared as given."""
    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source=source, mimetype="XLSX", dialect={"skipRows": 1})
    origin = qd.SchemaDefinition()
    origin.derive_model(data=datasource.get)
    if declared:
        origin.fields.update(term={"name": "start", "type": "date", "policy": declared})
    destination = qd.SchemaDefinition(source={"name": "d", "fields": [{"name": "when", "type": dtype}]})
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(schema_source=origin, schema_destination=destination)
    crosswalk.actions.add(term=script)
    return qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)


def swapped(report) -> list:
    return [found for found in report.findings if found.code == CODE]


class TestFile:
    def test_a_swapped_column_is_warned_of_and_no_other(self, workbook):
        (found,) = swapped(diagnose(workbook, {"skipRows": 1}))
        assert (found.kind, found.field, found.columns, found.rows, found.count) == ("warning", "start", [0], [3], 2)
        assert "Column A" in found.message and "2 stored dates" in found.message and "2 text dates" in found.message
        assert "2024" not in found.message

    def test_a_column_is_found_before_the_header_is(self, workbook):
        assert [found.columns for found in swapped(diagnose(workbook))] == [[0]]

    def test_a_real_file(self):
        (found,) = swapped(diagnose(STOCKPORT))
        assert (found.field, found.count) == ("LiabStart", 4232) and "2382 text dates" in found.message

    def test_a_real_file_of_month_first_dates(self):
        """Its years have two digits, so it is warned of, and no policy is proposed."""
        report = diagnose(BASILDON, propose=True)
        (found,) = swapped(report)
        assert (found.field, found.count) == ("LiabStart", 3690) and "1893 text dates" in found.message
        assert report.proposals == []

    def test_the_policy_is_proposed_on_request(self, workbook):
        assert diagnose(workbook, {"skipRows": 1}).proposals == []
        (proposal,) = diagnose(workbook, {"skipRows": 1}, propose=True).proposals
        assert (proposal.setting, proposal.field) == ("policy", "start")
        assert proposal.model_dump(mode="json")["value"] == CORRECTED

    def test_a_proposal_is_typed_as_it_is_printed(self, workbook, monkeypatch):
        """The command proposed for a file, before it has a schema, corrects the dates of its transform."""
        monkeypatch.chdir(workbook.parent)

        def run(line: str) -> str:
            result = CliRunner().invoke(whyqd, shlex.split(line))
            assert result.exit_code == 0, result.output
            return result.stdout

        told = run("source diagnose dates.xlsx --skip-rows 1 --propose")
        (typed,) = re.findall(r"Proposed: `whyqd (schema field SCHEMA .*?)`\. ", told)
        assert typed == 'schema field SCHEMA start --type date --format "dd/MM/yyyy" --cell-format yyyy-dd-MM'
        run("source derive dates.xlsx --skip-rows 1")
        run("schema derive dates.data")
        run(typed.replace("SCHEMA", "dates.schema"))
        Path("d.json").write_text('{"name": "d", "fields": [{"name": "when", "type": "date"}]}', encoding="utf-8")
        run("crosswalk new --source dates.schema --destination d.json --output d.crosswalk")
        run("""crosswalk add d.crosswalk "RENAME > 'when' < ['start']" """)
        assert CODE not in run("transform run d.crosswalk dates.data --output d.parquet")
        assert [str(value)[:10] for value in pl.read_parquet("d.parquet")["when"]] == PUBLISHED

    def test_a_schema_declaring_the_policy_settles_it(self, workbook):
        fields = [{"name": name, "type": "string"} for name in COLUMNS]
        schema = qd.SchemaDefinition(source={"name": "s", "fields": fields})
        assert len(swapped(diagnose(workbook, {"skipRows": 1}, schema=schema))) == 1
        schema.fields.update(term={"name": "start", "type": "date", "policy": CORRECTED})
        assert swapped(diagnose(workbook, {"skipRows": 1}, schema=schema)) == []


class TestTransform:
    @pytest.mark.parametrize("declared", [None, {"format": "dd/MM/yyyy"}], ids=["undeclared", "a format declared"])
    def test_a_run_warns_and_changes_nothing(self, workbook, declared):
        run = transform(workbook, "RENAME > 'when' < ['start']", declared=declared)
        run.process()
        (found,) = swapped(run.report)
        assert (found.kind, found.field, found.rows, found.fileRows, found.count) == ("warning", "start", [0], [3], 2)
        assert str(run.data["when"][0]).startswith("2024-01-04")

    def test_the_proposal_corrects_the_dates_once_declared(self, workbook):
        for declared in (None, {"format": "dd/MM/yyyy"}):
            report = transform(workbook, "RENAME > 'when' < ['start']", declared=declared).diagnose(propose=True)
            (proposal,) = report.proposals
            assert proposal.model_dump(mode="json")["value"] == CORRECTED
        run = transform(workbook, "RENAME > 'when' < ['start']", declared=proposal.model_dump(mode="json")["value"])
        run.process()
        assert swapped(run.report) == []
        assert [str(value)[:10] for value in run.data["when"]] == PUBLISHED

    @pytest.mark.parametrize(
        "script, dtype, proposed",
        [
            ("RENAME > 'when' < ['start']", "date", "date"),
            ("RENAME > 'when' < ['start']", "datetime", "datetime"),
            ("COLLATE > 'when' < ['start']", "list", "date"),
        ],
        ids=lambda v: v if " " not in v else "",
    )
    def test_the_proposal_names_the_type_it_is_for(self, workbook, script, dtype, proposed):
        (proposal,) = transform(workbook, script, dtype=dtype).diagnose(propose=True).proposals
        assert proposal.type == proposed and f"As type `{proposed}`" in proposal.evidence

    def test_a_column_used_as_text_is_warned_of(self, workbook):
        run = transform(workbook, "COLLATE > 'when' < ['start']", dtype="list")
        run.process()
        assert len(swapped(run.report)) == 1

    def test_a_column_no_action_reads_is_not(self, workbook):
        run = transform(workbook, "RENAME > 'when' < ['sound']")
        run.process()
        assert swapped(run.report) == []

    def test_a_year_of_two_digits_is_warned_of_and_not_proposed(self, tmp_path):
        """No cell says which century a short year is in, so no whole policy can be proposed."""
        book = openpyxl.Workbook()
        for value in ("start", datetime(2024, 1, 4), "13/04/24"):
            book.active.append([value])
        book.save(tmp_path / "short.xlsx")
        report = diagnose(tmp_path / "short.xlsx", propose=True)
        assert len(swapped(report)) == 1 and report.proposals == []

    @pytest.mark.parametrize("text", [["04/13/2024", "05/31/2024"], ["4/13/2024", "5/31/2024"]], ids=["padded", "not"])
    def test_month_first_text_opened_day_first(self, tmp_path, text):
        """The same division of the column, the text's second number being the day."""
        book = openpyxl.Workbook()
        for value in ("start", datetime(2024, 1, 4), text[0], datetime(2024, 2, 5), text[1]):
            book.active.append([value])
        book.save(tmp_path / "american.xlsx")
        report = diagnose(tmp_path / "american.xlsx", propose=True)
        assert swapped(report)[0].count == 2
        assert report.proposals[0].model_dump(mode="json")["value"] == CORRECTED | {"format": "MM/dd/yyyy"}

    def test_text_dates_in_both_orders_are_not_found(self, tmp_path):
        book = openpyxl.Workbook()
        for value in ("start", datetime(2024, 1, 4), "04/13/2024", "13/04/2024"):
            book.active.append([value])
        book.save(tmp_path / "both.xlsx")
        assert swapped(diagnose(tmp_path / "both.xlsx")) == []

    def test_a_short_year_is_proposed_once_its_format_is_specified(self, tmp_path):
        """The specified format gives the century, so only the stored dates' rule is added."""
        book = openpyxl.Workbook()
        for value in ("start", datetime(2015, 1, 4), "1/14/15"):
            book.active.append([value])
        book.save(tmp_path / "short.xlsx")
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=tmp_path / "short.xlsx", mimetype="XLSX")
        origin = qd.SchemaDefinition()
        origin.derive_model(data=datasource.get)
        declared = {"format": "M/d/yy", "rules": {"yearStart": 1950}}
        origin.fields.update(term={"name": "start", "type": "date", "policy": declared})
        crosswalk = qd.CrosswalkDefinition()
        destination = qd.SchemaDefinition(source={"name": "d", "fields": [{"name": "when", "type": "date"}]})
        crosswalk.set(schema_source=origin, schema_destination=destination)
        crosswalk.actions.add(term="RENAME > 'when' < ['start']")
        run = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
        (proposal,) = run.diagnose(propose=True).proposals
        assert proposal.value == PolicyModel(
            format="M/d/yy", rules={"yearStart": 1950, "cellFormats": {"d": "yyyy-dd-MM"}}
        )

    def test_an_empty_time_is_no_date(self, tmp_path):
        """Excel shows a zero under a date's format as midnight, and stores it as a time alone."""
        book = openpyxl.Workbook()
        for value in ("start", datetime(2024, 1, 4), "13/04/2024", time(0, 0)):
            book.active.append([value])
        book.save(tmp_path / "zero.xlsx")
        report = diagnose(tmp_path / "zero.xlsx", propose=True)
        assert swapped(report)[0].count == 1 and report.proposals[0].model_dump(mode="json")["value"] == CORRECTED

    def test_a_declared_policy_keeps_its_other_parts(self, workbook):
        declared = {"format": "dd/MM/yyyy", "rules": {"alternateFormats": ["dd-MM-yyyy"]}}
        (proposal,) = (
            transform(workbook, "RENAME > 'when' < ['start']", declared=declared).diagnose(propose=True).proposals
        )
        assert proposal.value == PolicyModel(
            format="dd/MM/yyyy", rules={"alternateFormats": ["dd-MM-yyyy"], "cellFormats": {"d": "yyyy-dd-MM"}}
        )
