# SPDX-License-Identifier: BSD-3-Clause
"""Each cell reads by what its field declares, and a whole conversion ends on the true values.

`synthetic-typing/typing-key.json` states what each cell must read as under a policy. `synthetic-locales/answer-key.json`
states, for one table written as each locale's publisher would, what each round of declarations must do: a cold
transform halts and reports, and the last round holds the true values. Both are written apart from whyqd, by the builders
in `tests/data/builders/`. A reading does not depend on the machine's locale, so each conversion runs under several.

The tests of the reader and of the conversion fail until those are built, each pinned as a strict expected failure.
"""

import itertools
import json
import math
from decimal import Decimal
from pathlib import Path

import pandas as pd
import polars as pl
import pytest

import whyqd as qd
from tests.test_locale import machine_locale  # noqa: F401
from whyqd.dtypes import CellType, MimeType, InvalidReason
from whyqd.config.names import NameTables
from whyqd.models import FieldModel, PolicyModel, RulesModel
from whyqd.reading.reading import ReadingParser
from whyqd.sources.datasource import DataSourceParser

DATA = Path(__file__).resolve().parent / "data"
TYPING = json.loads((DATA / "synthetic-typing" / "typing-key.json").read_text(encoding="utf-8"))
LOCALES = json.loads((DATA / "synthetic-locales" / "answer-key.json").read_text(encoding="utf-8"))
SOURCES = DATA / "synthetic-locales"
TYPES = ("number", "integer", "boolean", "date", "month", "quarter", "year", "time", "datetime", "duration", "string")
READ = TYPES
GROUPS = [(dtype, name) for dtype in TYPES for name in TYPING[dtype]]
CASES = [(dtype, name, index) for dtype, name in GROUPS for index in range(len(TYPING[dtype][name]["cases"]))]
DESTINATION = {f["name"]: f["type"] for f in LOCALES["destination"]["fields"]}


def case_id(value) -> str:
    return str(value)


class TestKeys:
    """Whatever the keys declare is a declaration whyqd accepts, so the reader's tests can only fail on reading."""

    @pytest.mark.parametrize("dtype, name", GROUPS, ids=case_id)
    def test_a_groups_policy_is_declarable(self, dtype, name):
        group = TYPING[dtype][name]
        FieldModel(name="field", type=group["type"], policy=group["policy"])

    @pytest.mark.parametrize("dtype, name", GROUPS, ids=case_id)
    def test_a_refusal_has_a_known_reason(self, dtype, name):
        for case in TYPING[dtype][name]["cases"]:
            if case["outcome"] == "refuse":
                InvalidReason(case["reason"])

    @pytest.mark.parametrize("name", list(LOCALES["files"]))
    def test_a_files_declarations_are_declarable(self, name):
        for round_ in LOCALES["files"][name]["rounds"]:
            for field, policy in round_["declare"].get("fields", {}).items():
                FieldModel(name=field, type=DESTINATION[field], policy=policy)


def readings(
    *, cells: list[str | None], dtype: str, policy: PolicyModel | None = None, cell_types: list[str] | None = None
) -> list[dict]:
    """Each cell's reading as a row of `ReadingParser.column`'s."""
    types = None if cell_types is None else pl.Series("cell", cell_types, dtype=pl.String)
    read = ReadingParser().column(
        cells=pl.Series("cell", cells, dtype=pl.String), dtype=dtype, policy=policy, types=types
    )
    return list(read.iter_rows(named=True))


def check_reading(dtype: str, name: str, index: int) -> None:
    group = TYPING[dtype][name]
    case = group["cases"][index]
    policy = PolicyModel(**group["policy"]) if group["policy"] else None
    reading = readings(
        cells=[case["text"]], cell_types=[case.get("cell_type", "s")], dtype=group["type"], policy=policy
    )[0]
    assert reading["kind"] == {"refuse": "invalid"}.get(case["outcome"], case["outcome"]), (case, reading)
    if case["outcome"] == "refuse":
        assert reading["reason"] == case["reason"], (case, reading)
    if case["outcome"] == "value":
        assert same(group["type"], reading["value"], case["value"]), (case, reading)
    assert sorted(reading["warnings"]) == sorted(case.get("warnings", [])), (case, reading)


class TestReader:
    @pytest.mark.parametrize("dtype, name, index", [c for c in CASES if c[0] in READ], ids=case_id)
    def test_a_cell_reads_as_the_key_says(self, dtype, name, index):
        check_reading(dtype, name, index)

    def test_a_column_reads_each_cell_by_the_one_declaration(self):
        policy = PolicyModel(format={"decimalChar": ",", "groupChar": "."}, rules={"currency": ["€"]})
        read = readings(cells=["1.234,50 €", "1,234.50", "", "٣٤"], dtype="number", policy=policy)
        assert [r["kind"] for r in read] == ["value", "invalid", "blank", "value"]
        assert read[0]["value"] == 1234.5 and read[3]["value"] == 34

    def test_a_decimal_column_takes_its_scale_from_its_cells(self):
        read = readings(cells=["1.5", "0.125", "2"], dtype="number", policy=PolicyModel(base="decimal"))
        assert [r["value"] for r in read] == [Decimal("1.5"), Decimal("0.125"), Decimal("2")]

    def test_a_stored_number_is_already_a_value(self):
        policy = PolicyModel(format={"decimalChar": ",", "groupChar": "."})
        read = readings(
            cells=["1234.5", "2.5e-05", "2024-01-01"], cell_types=["n", "n", "d"], dtype="number", policy=policy
        )
        assert read[0]["value"] == 1234.5 and read[1]["value"] == 2.5e-05
        assert read[2]["reason"] == "not-in-format"

    def test_a_declared_name_keeps_all_but_one_closing_dot(self):
        months = ["Jan..", *"Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()]
        policy = PolicyModel(format="d MMM yyyy", rules={"monthNames": months})
        read = readings(cells=["1 Jan.. 2024", "1 Jan. 2024"], dtype="date", policy=policy)
        assert [str(r["value"]) for r in read] == ["2024-01-01", "None"]

    def test_a_stored_boolean_and_number_read_across_with_a_warning(self):
        numbers = readings(cells=["TRUE", "FALSE"], cell_types=["b", "b"], dtype="number")
        assert [(r["value"], r["warnings"]) for r in numbers] == [
            (1.0, ["boolean-as-number"]),
            (0.0, ["boolean-as-number"]),
        ]
        booleans = readings(cells=["1", "0", "2"], cell_types=["n", "n", "n"], dtype="boolean")
        assert [(r["value"], r["reason"]) for r in booleans] == [(True, None), (False, None), (None, "not-in-format")]
        assert booleans[0]["warnings"] == ["number-as-boolean"]

    def test_a_cell_with_no_offset_beside_those_with_one_needs_a_zone(self):
        cells = ["2024-04-13T12:45:00Z", "2024-04-13T12:45:00"]
        read = readings(cells=cells, dtype="datetime")
        assert read[1]["reason"] == "no-zone"
        zoned = readings(cells=cells, dtype="datetime", policy=PolicyModel(rules={"zone": "UTC"}))
        assert [r["kind"] for r in zoned] == ["value", "value"]

    @pytest.mark.parametrize(
        "cell", ["1st April 2024", "c. 1850", "<5", "Mon–Fri", "12E4", "٣4", "½", "#N/A", "anything"]
    )
    def test_text_is_always_the_way_out(self, cell):
        reading = readings(cells=[cell], dtype="string")[0]
        assert (reading["kind"], reading["value"]) == ("value", cell)

    def test_a_negative_is_never_read_twice_into_a_positive(self):
        read = readings(cells=["(-5)"], dtype="number", policy=PolicyModel(rules={"negative": ["(x)"]}))
        assert read[0]["reason"] == "undeclared-sign"

    @pytest.mark.parametrize("name", ["count", "^a$", "*", "cell"])
    def test_a_columns_name_never_changes_its_reading(self, name):
        cells = pl.Series(name, ["1", "x"], dtype=pl.String)
        read = ReadingParser().column(cells=cells, dtype="number")
        assert read["kind"].to_list() == ["value", "invalid"]

    def test_each_combination_of_warnings_lists_in_order(self):
        reader = ReadingParser()
        codes = reader.WARNING_CODES[:4]
        combinations = list(itertools.product([False, True], repeat=len(codes)))
        count = len(combinations)
        read = pl.DataFrame(
            {
                reader.BLANK: [False] * count + [True, False],
                reader.TYPE: [CellType.STRING.value] * (count + 2),
                reader.REASON: [None] * count + [None, InvalidReason.NO_NUMBER.value],
                **{
                    code: [combination[i] for combination in combinations] + [True, True]
                    for i, code in enumerate(codes)
                },
            }
        )
        warnings = reader.outcome(read, pl.Series([1.0] * (count + 2)))[reader.WARNINGS].to_list()
        written = [[code for i, code in enumerate(codes) if combination[i]] for combination in combinations]
        assert warnings == [*written, [], []]

    def test_a_text_fields_stored_types_are_counted(self):
        types = pl.Series("id", ["s", "d", "n", "d", None], dtype=pl.String)
        assert ReadingParser().stored_types(types) == {"d": 2, "n": 1}

    def test_more_than_one_currency_is_counted(self):
        reader = ReadingParser()
        cells = pl.Series("amount", ["£5", "£6", "€7", "¬£8", "9", "‎£ 1"], dtype=pl.String)
        counted = {"£": 3, "€": 1, "¬£": 1}
        for policy, counts in (
            (PolicyModel(rules={"currency": ["£", "€", "¬£"]}), counted),
            (PolicyModel(), counted),
            (PolicyModel(rules={"currency": ["£"]}), {}),
        ):
            readings = reader.column(cells=cells, dtype="number", policy=policy)
            assert reader.numbers.currencies(readings=readings, policy=policy) == counts

    def test_commonly_typed_patterns_read(self):
        for typed in ("dd/mm/yyyy", "DD/MM/YYYY", "%d/%m/%Y", "dd/MM/yyyy"):
            read = readings(cells=["1/4/2024"], dtype="date", policy=PolicyModel(format=typed))
            assert str(read[0]["value"]) == "2024-04-01", typed

    def test_a_cells_name_keys_as_a_declared_one_does(self):
        dates = ReadingParser().dates
        names, periods = set(), set()
        for table in NameTables.languages().values():
            for entry in [*table["months"], *table["weekdays"]]:
                names |= set(RulesModel.spellings(entry))
            periods |= {*table["morning"], *table["afternoon"]}
        for spelled, one, many in (
            (names, RulesModel.name_key, dates.name_keys),
            (periods, dates.period_key, dates.period_keys),
        ):
            written = sorted(spelled)
            cells = dates.steps(pl.Series("cell", written, dtype=pl.String))
            assert many(cells).to_list() == [one(name) for name in written]

    def test_refusals_group_by_shape(self):
        reader = ReadingParser()
        cells = pl.Series("amount", ["#-1.50", "#-99.99", "5", "N/A"], dtype=pl.String)
        findings = reader.findings(field="amount", cells=cells, readings=reader.column(cells=cells, dtype="number"))
        shapes = {f.shape: (f.code, f.count, f.rows) for f in findings}
        assert shapes["#-9.99"] == ("undeclared-character", 1, [1])
        assert shapes["N/A"] == ("undeclared-character", 1, [4])
        assert all(f.message.endswith(".") and ". " in f.message for f in findings)
        assert "1 cell of shape `#-9.99`" in findings[0].message and "(`#`)" in findings[0].message
        assert {f.shape: f.unspecified for f in findings} == {"#-9.99": "#", "#-99.99": "#", "N/A": "N/A"}

    @pytest.mark.parametrize("policy", [None, {"format": {"decimalChar": ".", "groupChar": ","}}])
    @pytest.mark.parametrize("cell", ["..", ".. ", ".", ",", ". .", "-"])
    def test_marks_alone_are_no_number(self, cell, policy):
        policy = policy and PolicyModel(**policy)
        assert readings(cells=[cell], dtype="number", policy=policy)[0]["reason"] == "no-number"

    @pytest.mark.parametrize("dtype", ["number", "integer", "date", "year", "boolean"])
    @pytest.mark.parametrize("cell", [".. ", " ..", "n/a ", "\u00a0n/a"])
    def test_a_missing_value_with_spaces_says_so(self, dtype, cell):
        reader = ReadingParser()
        cells = pl.Series("a", [cell, "x"], dtype=pl.String)
        read = reader.column(cells=cells, dtype=dtype)
        found = {f.shape: f for f in reader.findings(field="a", cells=cells, readings=read, missing=["..", "n/a"])}
        assert (found[cell].code, found[cell].setting) == ("missing-spaces", "missingValues")
        assert found["x"].code != "missing-spaces"

    def test_a_missing_value_without_spaces_keeps_its_reason(self):
        reader = ReadingParser()
        cells = pl.Series("a", [".."], dtype=pl.String)
        read = reader.column(cells=cells, dtype="number")
        assert [f.code for f in reader.findings(field="a", cells=cells, readings=read, missing=[".."])] == ["no-number"]


def same(dtype: str, got, want) -> bool:
    """Whether a value read equals a key's: a number by its exact digits or, read as a float, to the float's precision."""
    if want == "NaN":
        return math.isnan(got)
    if want is None or pd.isna(got):
        return want is None and pd.isna(got)
    if dtype == "boolean":
        return bool(got) == want
    if dtype == "duration":
        return got.total_seconds() == want
    if dtype in ("number", "integer"):
        if isinstance(got, float):
            return math.isclose(got, float(want)) or (math.isnan(got) and want == "NaN")
        return Decimal(str(got)) == Decimal(want)
    written = str(got).replace(" ", "T") if dtype == "datetime" else str(got)
    return written[: len(want)] == want if dtype != "string" else written == want


def source_schema(datasource: qd.DataSourceDefinition, declare: dict) -> qd.SchemaDefinition:
    derived = qd.SchemaDefinition()
    derived.derive_model(data=datasource.get)
    written = json.loads(derived.get_json())
    for field in written["fields"]:
        if field["name"] in declare.get("fields", {}):
            field |= {"type": DESTINATION[field["name"]], "policy": declare["fields"][field["name"]]}
    written["missingValues"] = declare.get("missingValues", [])
    return qd.SchemaDefinition(source=written)


def transform(name: str, declare: dict) -> qd.TransformDefinition:
    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source=SOURCES / name, mimetype=LOCALES["files"][name]["mime"])
    destination = qd.SchemaDefinition()
    destination.set(schema={"name": "destination"})
    for field in LOCALES["destination"]["fields"]:
        destination.fields.add(term=field)
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(
        crosswalk={"name": name}, schema_source=source_schema(datasource, declare), schema_destination=destination
    )
    renames = [f"RENAME > '{field}' < ['{field}']" for field in DESTINATION]
    crosswalk.actions.add_multi(terms=[*declare.get("actions", []), *renames])
    return qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)


class TestLocaleColumns:
    """Each locale's own file, loaded by whyqd and read by its declarations, before any transform is wired to it."""

    READ_FIELDS = {name: dtype for name, dtype in DESTINATION.items() if dtype in READ}
    CLEAN = [name for name, entry in LOCALES["files"].items() if name == f"{entry['locale']}.csv"]
    MIXED = [name for name in LOCALES["files"] if name.startswith(("mixed", "footer"))]

    @staticmethod
    def columns(source: Path, mime: str) -> tuple[pl.DataFrame, pl.DataFrame]:
        """A file's table and each cell's stored type, by whyqd's own read."""
        reader = DataSourceParser()
        kind = MimeType[mime]
        grid, types, lines, dialect = reader.reader(mime=kind).grid(
            source=source, mime=kind, dialect=reader.declare(dialect=None)
        )
        _, (text, types), _ = reader.tables.table(
            grid=grid,
            lines=lines,
            dialect=dialect,
            source=source.name,
            place=reader.reader(mime=kind).PLACE,
            beside=[grid, types],
        )
        return text, types

    def readings(self, name: str, declare: dict) -> dict[str, pl.DataFrame]:
        text, types = self.columns(SOURCES / name, LOCALES["files"][name]["mime"])
        return {
            field: ReadingParser().column(
                cells=text[field],
                types=types[field],
                dtype=dtype,
                policy=PolicyModel(**declare[field]) if field in declare else None,
            )
            for field, dtype in self.READ_FIELDS.items()
        }

    @pytest.mark.parametrize("name", [*CLEAN, "excel-en_GB.xlsx"])
    def test_a_file_reads_as_the_true_values(self, name, machine_locale):  # noqa: F811
        entry = LOCALES["files"][name]
        readings = self.readings(name, entry["rounds"][-1]["declare"]["fields"])
        for field, dtype in self.READ_FIELDS.items():
            read = readings[field]
            assert read["reason"].drop_nulls().to_list() == [], (field, read)
            for got, want in zip(read["value"].to_list(), entry["values"], strict=True):
                assert same(dtype, got, want[field]), (field, got, want[field])

    @pytest.mark.parametrize("name", MIXED)
    def test_a_declaration_leaves_only_the_damage(self, name):
        round_ = LOCALES["files"][name]["rounds"][1]
        readings = self.readings(name, round_["declare"]["fields"])
        for field in self.READ_FIELDS:
            assert readings[field]["reason"].drop_nulls().len() == round_["halts"].get(field, 0), (
                field,
                readings[field],
            )

    def test_excels_swapped_dates_read_wrongly_only_until_declared(self):
        round_ = LOCALES["files"]["excel-en_GB.xlsx"]["rounds"]
        before = self.readings("excel-en_GB.xlsx", round_[1]["declare"]["fields"])["start"]
        assert str(before["value"][1]) == "1997-04-01"
        after = self.readings("excel-en_GB.xlsx", round_[2]["declare"]["fields"])["start"]
        assert str(after["value"][1]) == "1997-01-04"

    def test_excels_conversions_of_text_are_counted(self):
        _, types = self.columns(SOURCES / "excel-en_GB.xlsx", "XLSX")
        assert ReadingParser().stored_types(types["id"]) == {"d": 1, "n": 1}


class TestStockport:
    """A column Excel partly converted: its date cells were swapped under a month-first locale, its text is as published."""

    SOURCE = DATA / "sample" / "stockport" / "2026-09-04-stockport-original.XLSX"
    POLICY = PolicyModel(format="dd/MM/yyyy", rules={"cellFormats": {"d": "yyyy-dd-MM"}})

    def test_liability_start_reads_by_its_cell_types(self):
        text, types = TestLocaleColumns.columns(self.SOURCE, "XLSX")
        column, tags = text["LiabStart"], types["LiabStart"]
        assert (tags == "d").sum() == 4232 and (tags == "s").sum() == 2382
        read = ReadingParser().column(cells=column, types=tags, dtype="date", policy=self.POLICY)
        assert (read["kind"] == "value").sum() == 4232 + 2382


class TestConversion:
    @pytest.mark.parametrize("name", list(LOCALES["files"]))
    def test_a_file_converts_round_by_round(self, name, machine_locale):  # noqa: F811
        entry = LOCALES["files"][name]
        for round_ in entry["rounds"]:
            run = transform(name, round_["declare"])
            if round_["halts"]:
                with pytest.raises(ValueError):
                    run.process()
                counts = {}
                for found in run.report.findings:
                    if found.kind == "error":
                        counts[found.field] = counts.get(found.field, 0) + found.count
                assert counts == round_["halts"]
                continue
            run.process()
            if "differs" in round_:
                continue
        rows = run.data.to_dicts()
        assert len(rows) == len(entry["values"])
        for got, want in zip(rows, entry["values"], strict=True):
            for field, dtype in DESTINATION.items():
                assert same(dtype, got[field], want[field]), (field, got[field], want[field])
