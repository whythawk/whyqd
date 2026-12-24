# SPDX-License-Identifier: BSD-3-Clause
"""A transform conforms to its destination schema or is not built, and says why.

An invalid cell fails a transform only where the crosswalk reads it, in a row that survives; each run finishes reading
first, so one report holds everything found; and a constraint applied is checked. Everywhere before the
transform, a problem warns.
"""

import csv
import json
import sys
import warnings
from datetime import date, datetime, timedelta
from pathlib import Path

import openpyxl
import polars as pl
import pytest

import whyqd as qd
from whyqd import ConformanceError
from whyqd.models import ActionScriptModel, FieldModel, PolicyModel
from whyqd.reading.conformance import ConformanceParser
from whyqd.sources.datasource import DataSourceParser

DATA = Path(__file__).resolve().parent / "data"
PRESENCE = json.loads((DATA / "synthetic-typing" / "typing-key.json").read_text(encoding="utf-8"))["categorise"]


def _derived(datasource):
    schema = qd.SchemaDefinition()
    schema.derive_model(data=datasource.get)
    return schema


def build(tmp_path, rows, source=None, destination=None, scripts=None, missing=None):
    """A transform of a CSV `rows`, each column mapped by name unless `scripts` says otherwise."""
    path = tmp_path / "source.csv"
    path.write_text("\n".join(",".join(row) for row in rows) + "\n", encoding="utf-8")
    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source=path, mimetype="CSV")
    derived = qd.SchemaDefinition()
    derived.derive_model(data=datasource.get)
    written = json.loads(derived.get_json())
    for field in written["fields"]:
        field |= (source or {}).get(field["name"], {})
    if missing:
        written["missingValues"] = missing
    schema_destination = qd.SchemaDefinition()
    schema_destination.set(schema={"name": "destination"})
    fields = destination or {name: {"type": "string"} for name in rows[0]}
    schema_destination.fields.add_multi(terms=[{"name": name, **parts} for name, parts in fields.items()])
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(schema_source=qd.SchemaDefinition(source=written), schema_destination=schema_destination)
    named = [name for name in fields if name in rows[0]]
    crosswalk.actions.add_multi(terms=scripts or [f"RENAME > '{name}' < ['{name}']" for name in named])
    return qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)


def errors(transform) -> list[tuple]:
    return sorted((f.field, f.code, f.count) for f in transform.report.findings if f.kind == "error")


def warned(transform) -> list[tuple]:
    return sorted((f.field, f.code) for f in transform.report.findings if f.kind == "warning")


class TestFailing:
    def test_a_conforming_file_builds_and_reports_nothing(self, tmp_path):
        run = build(
            tmp_path, [["a", "b"], ["1", "2024-04-13"]], destination={"a": {"type": "number"}, "b": {"type": "date"}}
        )
        run.process()
        assert run.data["a"].to_list() == [1.0]
        assert str(run.data["b"].to_list()[0]).startswith("2024-04-13")
        assert run.report.findings == []

    def test_a_refusal_at_the_destination_halts_and_builds_nothing(self, tmp_path):
        run = build(tmp_path, [["a"], ["<5"], ["7"]], destination={"a": {"type": "number"}})
        with pytest.raises(ValueError, match=r"\[whyqd:transform-failed\]"):
            run.process()
        assert run.data is None
        assert errors(run) == [("a", "undeclared-character", 1)]

    @pytest.mark.parametrize("source", [None, {"a": {"type": "number"}}])
    def test_a_missing_value_with_spaces_is_named_wherever_the_type_is(self, tmp_path, source):
        rows = [["a"], [".."], [".. "], ["7"]]
        run = build(tmp_path, rows, source=source, destination={"a": {"type": "number"}}, missing=[".."])
        with pytest.raises(ConformanceError):
            run.process()
        assert errors(run) == [("a", "missing-spaces", 1)]

    def test_a_halt_is_a_conformance_error(self, tmp_path):
        assert issubclass(ConformanceError, ValueError)
        run = build(tmp_path, [["a"], ["<5"]], destination={"a": {"type": "number"}})
        with pytest.raises(ConformanceError):
            run.process()

    def test_strict_halts_on_a_warning(self, tmp_path):
        run = build(tmp_path, [["a"], ["£5"]], destination={"a": {"type": "number"}})
        with pytest.raises(ConformanceError, match=r"\[whyqd:transform-failed\]"):
            run.process(strict=True)
        assert run.data is None
        assert [f[:2] for f in errors(run)] == [("a", "currency-read")]

    def test_a_halt_leaves_nothing_to_save(self, tmp_path):
        run = build(tmp_path, [["a"], ["<5"]], destination={"a": {"type": "number"}})
        with pytest.raises(ValueError):
            run.process()
        with pytest.raises(ValueError, match=r"no output to save\. Run it first.*\[whyqd:transform-unbuilt\]"):
            run.save(directory=tmp_path)

    @pytest.mark.parametrize("missing", ["data source", "crosswalk", "data source and crosswalk"])
    def test_a_transform_without_its_parts_says_which_are_missing(self, tmp_path, missing):
        run = build(tmp_path, [["a"], ["5"]], destination={"a": {"type": "number"}})
        if "data source" in missing:
            run.model.dataSource = None
        if "crosswalk" in missing:
            run.model.crosswalk = None
        for method in (run.process, run.diagnose):
            with pytest.raises(
                ValueError, match=rf"has no {missing},.*Add (it|them) first.*\[whyqd:transform-unready\]"
            ):
                method()

    def test_a_save_makes_its_directory(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        run = build(tmp_path, [["a"], ["5"]], destination={"a": {"type": "number"}})
        run.process()
        run.save(directory=tmp_path / "new")
        saved = sorted(p.name for p in (tmp_path / "new").iterdir())
        assert len(saved) == 2 and saved[-1].endswith(".transform")

    @pytest.mark.parametrize("mimetype", ["csv", "parquet", "prq", "feather", "xlsx"])
    def test_an_output_is_named_with_its_formats_suffix_in_lower_case(self, tmp_path, mimetype):
        run = build(tmp_path, [["a"], ["5"]], destination={"a": {"type": "number"}})
        run.process()
        run.save(directory=tmp_path / "out", filename="rates.final", mimetype=mimetype)
        (output,) = [
            p.name
            for p in (tmp_path / "out").iterdir()
            if not p.name.endswith((".transform", DataSourceParser.METADATA_SUFFIX))
        ]
        suffix = {"prq": "parquet"}.get(mimetype, mimetype)
        assert output.endswith(f"-rates.final.{suffix}")
        assert run.get.dataDestination.path.endswith(output)

    @pytest.mark.parametrize("mimetype", ["pdf", "xls"])
    def test_a_format_whyqd_cannot_write_is_refused_before_anything_is_saved(self, tmp_path, mimetype):
        run = build(tmp_path, [["a"], ["5"]], destination={"a": {"type": "number"}})
        run.process()
        with pytest.raises(ValueError, match=rf"`{mimetype}`.*`xlsx`.*\[whyqd:format-unwritable\]"):
            run.save(directory=tmp_path / "out", mimetype=mimetype)
        assert not (tmp_path / "out").exists() or not any((tmp_path / "out").iterdir())
        assert run.get.dataDestination is None


class TestOutput:
    """A saved output records what it holds and how to prove it, and validates by that proof."""

    FORMATS = ["csv", "parquet", "feather", "xlsx"]

    def saved(self, tmp_path, mimetype, rows=None):
        rows = rows or [["a", "b", "c"], ["5", "2024-04-13", "x"], ["7", "", "y"]]
        destination = {"a": {"type": "integer"}, "b": {"type": "date"}, "c": {"type": "string"}}
        run = build(tmp_path, rows, destination=destination)
        run.process()
        run.save(directory=tmp_path / "out", mimetype=mimetype)
        return run, tmp_path / "out" / f"{run.get.name}.transform"

    @pytest.mark.parametrize("mimetype", FORMATS)
    def test_it_records_each_column_by_its_destination_type_and_its_checksums(self, tmp_path, mimetype):
        run, _ = self.saved(tmp_path, mimetype)
        output = run.get.dataDestination
        assert [(c.name, c.dtype) for c in output.columns] == [("a", "integer"), ("b", "date"), ("c", "string")]
        assert output.index == 2
        assert not output.preserve
        contents = sorted(c.content for c in output.checksums)
        assert contents == (["bytes"] if mimetype in ("parquet", "feather") else ["bytes", "fp0"])

    @pytest.mark.parametrize("mimetype", FORMATS)
    def test_it_validates_in_every_format(self, tmp_path, mimetype):
        run, definition = self.saved(tmp_path, mimetype)
        assert qd.TransformDefinition().validate(transform=definition, data_destination=run.get.dataDestination.path)

    @pytest.mark.parametrize("mimetype", ["csv", "parquet"])
    def test_an_output_changed_after_saving_is_refused(self, tmp_path, mimetype):
        run, definition = self.saved(tmp_path, mimetype)
        (tmp_path / "other").mkdir()
        other, _ = self.saved(tmp_path / "other", mimetype, rows=[["a", "b", "c"], ["6", "2024-04-13", "x"]])
        with pytest.raises(ValueError, match=r"is not the output this transform saved.*\[whyqd:output-changed\]"):
            qd.TransformDefinition().validate(transform=definition, data_destination=other.get.dataDestination.path)

    def text(self, tmp_path, mimetype, rows, destination, scripts):
        run = build(tmp_path, rows, destination=destination, scripts=scripts)
        run.process()
        run.save(directory=tmp_path / "out", mimetype=mimetype)
        path = Path(run.get.dataDestination.path)
        if mimetype == "csv":
            return list(csv.reader(path.open(encoding="utf-8", newline="")))
        return [[c for c in row] for row in openpyxl.load_workbook(path).active.iter_rows(values_only=True)]

    @pytest.mark.parametrize("mimetype", ["csv", "xlsx"])
    def test_a_list_is_written_as_its_items_joined_a_missing_one_empty(self, tmp_path, mimetype):
        rows = [["p", "q", "r"], ["a", "", "c"]]
        scripts = ["COLLATE > 'z' < ['p', 'q', 'r']"]
        written = self.text(tmp_path, mimetype, rows, {"z": {"type": "list"}}, scripts)
        assert written == [["z"], ["a||c"]]

    @pytest.mark.parametrize(
        "item_type, cells, joined",
        [
            (
                "datetime",
                ["2024-04-13T10:00:00", "2024-05-01T09:30:00"],
                "2024-04-13T10:00:00.000000|2024-05-01T09:30:00.000000",
            ),
            ("time", ["10:00:00", ""], "10:00:00.000000000|"),
            ("date", ["2024-04-13", "2024-05-01"], "2024-04-13|2024-05-01"),
            ("integer", ["5", "7"], "5|7"),
            ("boolean", ["true", "false"], "true|false"),
        ],
        ids=["datetime", "time", "date", "integer", "boolean"],
    )
    def test_typed_items_written_as_a_column_of_their_type(self, tmp_path, item_type, cells, joined):
        destination = {"z": {"type": "list", "itemType": item_type}, "s": {"type": item_type}}
        scripts = ["COLLATE > 'z' < ['p', 'q']", "RENAME > 's' < ['p']"]
        written = self.text(tmp_path, "csv", [["p", "q"], cells], destination, scripts)
        assert written[1][0] == joined
        assert written[1][0].split("|")[0] == written[1][1]

    @pytest.mark.parametrize("mimetype", ["csv", "xlsx"])
    @pytest.mark.parametrize(
        "item_type, cells",
        [
            ("string", [["a", "", "c"], ["b", "", ""], ["", "", ""], ["it's", '"q"', "[note]"]]),
            ("integer", [["5", "", "7"], ["1", "2", "3"]]),
            ("date", [["2024-04-13", "2024-05-01", ""]]),
        ],
        ids=["string", "integer", "date"],
    )
    def test_a_list_written_as_text_reads_back_the_same(self, tmp_path, mimetype, item_type, cells):
        destination = {"z": {"type": "list", "itemType": item_type}, "n": {"type": "string"}}
        rows = [["p", "q", "r", "n"], *[[*row, str(n)] for n, row in enumerate(cells)]]
        rows = [[f'"{cell.replace(chr(34), chr(34) * 2)}"' if '"' in cell else cell for cell in row] for row in rows]
        first = build(
            tmp_path,
            rows,
            destination=destination,
            scripts=["COLLATE > 'z' < ['p', 'q', 'r']", "RENAME > 'n' < ['n']"],
        )
        first.process()
        first.save(directory=tmp_path / "out", mimetype=mimetype)
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=first.get.dataDestination.path, mimetype=mimetype)
        schema = first.crosswalk.schema_destination
        crosswalk = qd.CrosswalkDefinition(schema_source=_derived(datasource), schema_destination=schema)
        crosswalk.actions.add_multi(terms=["RENAME > 'z' < ['z']", "RENAME > 'n' < ['n']"])
        second = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
        second.process()
        assert second.data["z"].to_list() == first.data["z"].to_list()

    @pytest.mark.parametrize(
        "cell, items",
        [
            ("small", ["small"]),
            ("small|retail", ["small", "retail"]),
            ("small||retail", ["small", None, "retail"]),
            ("[a]|b", ["[a]", "b"]),
            ("['small']", ["small"]),
            ("\"['small', None]\"", ["small", None]),
            ("\"['a|b', 'c']\"", ["a|b", "c"]),
            ("[]", None),
            ("  ", None),
        ],
    )
    def test_a_list_reads_from_text_in_either_form(self, tmp_path, cell, items):
        run = build(tmp_path, [["z", "n"], [cell, "1"]], destination={"z": {"type": "list"}})
        run.process()
        assert run.data["z"].to_list() == [items]

    def test_text_in_neither_form_of_a_list_is_reported_at_its_row(self, tmp_path):
        rows = [["z"], ["a|b"], ["[small and retail]"], ["[medium]"]]
        run = build(tmp_path, rows, destination={"z": {"type": "list", "constraints": {"required": True}}})
        with pytest.raises(ConformanceError, match=r"\[whyqd:transform-failed\]"):
            run.process()
        assert errors(run) == [("z", "list-form", 1), ("z", "list-form", 1)]
        assert sorted(f.rows[0] for f in run.report.findings) == [1, 2]
        assert {f.setting for f in run.report.findings} == {None}

    def test_a_value_that_is_not_text_is_a_list_of_one(self, tmp_path):
        source = {"a": {"type": "integer"}, "b": {"type": "date"}}
        destination = {"a": {"type": "list"}, "b": {"type": "list", "itemType": "date"}}
        run = build(tmp_path, [["a", "b"], ["5", ""], ["", "2024-04-13"]], source=source, destination=destination)
        run.process()
        assert run.data["a"].to_list() == [["5"], None]
        assert run.data["b"].to_list() == [None, [date(2024, 4, 13)]]

    @pytest.mark.parametrize("mimetype", ["csv", "xlsx"])
    def test_a_list_item_holding_the_separator_is_refused(self, tmp_path, mimetype):
        scripts = ["COLLATE > 'z' < ['p', 'q']"]
        run = build(tmp_path, [["p", "q"], ["a|b", "c"]], destination={"z": {"type": "list"}}, scripts=scripts)
        run.process()
        with pytest.raises(ValueError, match=r"`z`.*row 0.*\[whyqd:list-separator\]"):
            run.save(directory=tmp_path / "out", mimetype=mimetype)
        assert run.get.dataDestination is None

    def test_an_xlsx_output_without_its_extra_names_it(self, tmp_path, monkeypatch):
        run = build(tmp_path, [["a"], ["5"]], destination={"a": {"type": "number"}})
        run.process()
        monkeypatch.setitem(sys.modules, "xlsxwriter", None)
        with pytest.raises(ImportError, match=r"whyqd\[excel\]"):
            run.save(directory=tmp_path / "out", mimetype="xlsx")

    def test_a_boolean_and_a_duration_are_written_to_csv_as_text_reads_them(self, tmp_path):
        rows = [["b", "d"], ["true", "PT25M"]]
        destination = {"b": {"type": "boolean"}, "d": {"type": "duration"}}
        assert self.text(tmp_path, "csv", rows, destination, None) == [["b", "d"], ["true", "PT25M"]]

    @pytest.mark.parametrize("mimetype", ["csv", "parquet"])
    def test_a_run_building_another_output_is_refused(self, tmp_path, mimetype):
        run, definition = self.saved(tmp_path, mimetype)
        stored = json.loads(definition.read_text(encoding="utf-8"))
        for action in stored["crosswalk"]["actions"]:
            action["script"] = action["script"].replace("< ['c']", "< ['a']")
        with pytest.raises(ValueError, match=r"does not produce .*\[whyqd:output-unreproduced\]"):
            qd.TransformDefinition().validate(transform=stored, data_destination=run.get.dataDestination.path)

    def test_each_run_reports_everything_it_can(self, tmp_path):
        run = build(
            tmp_path,
            [["a", "b"], ["<5", "01/02/2024"], ["x", "2024-04-13"]],
            destination={"a": {"type": "number"}, "b": {"type": "date"}},
        )
        with pytest.raises(ValueError):
            run.process()
        assert {f[0] for f in errors(run)} == {"a", "b"}
        assert sum(f[2] for f in errors(run)) == 3

    def test_a_deleted_row_cannot_halt(self, tmp_path):
        rows = [["a"], ["1"], ["Total"]]
        declared = {"a": {"type": "number"}}
        with pytest.raises(ValueError):
            build(tmp_path, rows, source=declared, destination=declared).process()
        run = build(
            tmp_path, rows, source=declared, destination=declared, scripts=["DELETE_ROWS < [1]", "RENAME > 'a' < ['a']"]
        )
        run.process()
        assert run.data["a"].to_list() == [1.0]

    def test_a_field_no_action_reads_only_warns(self, tmp_path):
        run = build(
            tmp_path,
            [["a", "b"], ["1", "x"]],
            source={"b": {"type": "number"}},
            destination={"a": {"type": "number"}},
        )
        run.process()
        assert errors(run) == []
        assert warned(run) == [("b", "unread-invalid")]

    def test_a_declared_field_is_named_at_its_source(self, tmp_path):
        run = build(
            tmp_path,
            [["a"], ["<5"]],
            source={"a": {"type": "number"}},
            destination={"a": {"type": "number"}},
        )
        with pytest.raises(ValueError):
            run.process()
        assert [f[:2] for f in errors(run)] == [("a", "undeclared-character")]

    def test_a_missing_value_is_not_a_refusal(self, tmp_path):
        run = build(
            tmp_path,
            [["a"], ["N/A"], ["5"]],
            source={"a": {"type": "number"}},
            destination={"a": {"type": "number"}},
            missing=["N/A"],
        )
        run.process()
        assert run.data["a"].is_null().to_list() == [True, False]


class TestTypes:
    def test_a_number_written_as_text_reads_as_a_cell_would(self, tmp_path):
        run = build(
            tmp_path,
            [["a"], ["1"], ["1.5"], ["1e20"]],
            source={"a": {"type": "number"}},
            destination={"a": {"type": "string"}},
        )
        run.process()
        assert run.data["a"].to_list() == ["1", "1.5", "100000000000000000000"]

    def test_a_built_value_has_one_text_whichever_path_it_takes(self):
        cells, tags = ConformanceParser().as_cells(
            pl.Series(
                [timedelta(hours=25, minutes=30), datetime(2024, 4, 1, 9, 30), datetime(2024, 4, 1), ""],
                dtype=pl.Object,
            )
        )
        assert cells.to_list() == ["PT25H30M", "2024-04-01T09:30:00", "2024-04-01", ""]
        assert tags.to_list() == ["d", "d", "d", "s"]

    def test_a_conflict_is_found_with_no_cell_read(self, tmp_path):
        run = build(
            tmp_path, [["a"], ["2024-04-13"]], source={"a": {"type": "date"}}, destination={"a": {"type": "number"}}
        )
        with pytest.raises(ValueError):
            run.process()
        assert [(f.field, f.code, f.count) for f in run.report.findings] == [("a", "type-conflict", None)]

    def test_a_boolean_reads_as_a_number_and_says_so(self, tmp_path):
        run = build(
            tmp_path,
            [["a"], ["true"], ["false"]],
            source={"a": {"type": "boolean"}},
            destination={"a": {"type": "number"}},
        )
        run.process()
        assert run.data["a"].to_list() == [1.0, 0.0]
        assert warned(run) == [("a", "boolean-as-number")]

    def test_a_number_reads_as_a_boolean_and_says_so(self, tmp_path):
        run = build(
            tmp_path, [["a"], ["1"], ["0"]], source={"a": {"type": "number"}}, destination={"a": {"type": "boolean"}}
        )
        run.process()
        assert run.data["a"].to_list() == [True, False]
        assert warned(run) == [("a", "number-as-boolean")]

    def test_any_other_number_halts_as_a_boolean(self, tmp_path):
        run = build(
            tmp_path, [["a"], ["1"], ["2"]], source={"a": {"type": "number"}}, destination={"a": {"type": "boolean"}}
        )
        with pytest.raises(ValueError):
            run.process()
        assert errors(run) == [("a", "not-in-format", 1)]

    def test_a_datetime_mapped_to_a_date_drops_its_time_and_says_so(self, tmp_path):
        run = build(
            tmp_path,
            [["a"], ["2024-04-13 12:45:00"], ["2024-04-14 00:00:00"]],
            source={"a": {"type": "datetime"}},
            destination={"a": {"type": "date"}},
        )
        with pytest.warns(UserWarning, match=r"\[whyqd:transform-warned\]"):
            run.process()
        assert run.data["a"].to_list() == [date(2024, 4, 13), date(2024, 4, 14)]
        assert warned(run) == [("a", "time-dropped")]

    def test_several_written_dates_become_one_date(self, tmp_path):
        policy = {
            "format": "dd/mm/yyyy",
            "rules": {"alternateFormats": ["yyyy-mm-dd", "d mmmm yyyy"], "language": "en"},
        }
        run = build(
            tmp_path,
            [["a"], ["13/04/2024"], ["2024-04-14"], ["15 April 2024"]],
            source={"a": {"type": "date", "policy": policy}},
            destination={"a": {"type": "date"}},
        )
        run.process()
        assert [str(v)[:10] for v in run.data["a"].to_list()] == ["2024-04-13", "2024-04-14", "2024-04-15"]

    def test_a_workbooks_bare_serial_reads_and_warns_until_declared(self, tmp_path):
        path = tmp_path / "source.xlsx"
        book = openpyxl.Workbook()
        for row in (["a"], [45295], ["13/04/2024"]):
            book.active.append(row)
        book.save(path)
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=path, mimetype="XLSX")
        derived = json.loads(_derived(datasource).get_json())
        destination = qd.SchemaDefinition()
        destination.set(schema={"name": "destination"})
        destination.fields.add(term={"name": "a", "type": "date"})

        def run(policy):
            derived["fields"][0] |= {"type": "date", "policy": policy}
            crosswalk = qd.CrosswalkDefinition()
            crosswalk.set(schema_source=qd.SchemaDefinition(source=derived), schema_destination=destination)
            crosswalk.actions.add(term="RENAME > 'a' < ['a']")
            return qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)

        warned_run = run({"format": "dd/mm/yyyy"})
        with pytest.warns(UserWarning, match=r"\[whyqd:transform-warned\]"):
            warned_run.process()
        assert [str(v)[:10] for v in warned_run.data["a"].to_list()] == ["2024-01-04", "2024-04-13"]
        named = [str(found) for found in warned_run.report.findings if found.code == "serial-read"]
        assert len(named) == 1 and "`rules.serial`" in named[0]
        confirmed = run({"format": "dd/mm/yyyy", "rules": {"serial": "excel-1900"}})
        confirmed.process()
        assert [str(v)[:10] for v in confirmed.data["a"].to_list()] == ["2024-01-04", "2024-04-13"]
        assert warned(confirmed) == []

    @pytest.mark.parametrize(
        "scripts, expected",
        [
            (["RENAME > 'text' < ['n']"], ["n"]),
            (["RENAME > 'number' < ['n']", "RENAME > 'date' < ['d']"], []),
            # One use as text is enough
            (["RENAME > 'number' < ['n']", "RENAME > 'text' < ['n']"], ["n"]),
            (["UNITE > 'text' < ', '::['n', 'd']"], ["d", "n"]),
            (["CALCULATE > 'number' < [+ 'n']"], []),
            (["COLLATE > 'texts' < ['n']"], ["n"]),
            (["COLLATE > 'numbers' < ['n']"], []),
            # A value's date is compared, and only the value is written
            (["SELECT_NEWEST > 'text' < ['n' + 'd']"], ["n"]),
            # A pivot's first field has the columns' names, and its second their values
            (["PIVOT_LONGER > ['text', 'number'] < ['n']"], []),
            (["PIVOT_LONGER > ['number', 'text'] < ['n']"], ["n"]),
            # Through a field that a later action reads
            (["RENAME > 'number' < ['n']", "UNITE > 'text' < ', '::['number']"], ["n"]),
            (["CATEGORISE > 'kind'::'five' < 'n'::['5']"], ["n"]),
            (["CATEGORISE > 'present'::True < 'n'::[True]"], []),
        ],
    )
    def test_a_cell_stored_as_another_type_warns_only_where_it_is_used_as_text(self, tmp_path, scripts, expected):
        path = tmp_path / "source.xlsx"
        book = openpyxl.Workbook()
        for row in (["n", "d"], [5, date(2024, 4, 13)]):
            book.active.append(row)
        book.save(path)
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=path, mimetype="XLSX")
        source = _derived(datasource)
        if "CATEGORISE" in scripts[0]:
            source.fields.set_categories(name="n", **({"terms": ["5"]} if "'5'" in scripts[0] else {"as_bool": True}))
        destination = qd.SchemaDefinition()
        destination.set(schema={"name": "destination"})
        types = {"text": "string", "number": "number", "date": "date", "texts": "list", "kind": "string"}
        destination.fields.add_multi(
            terms=[
                *({"name": name, "type": dtype} for name, dtype in types.items()),
                {"name": "numbers", "type": "list", "itemType": "number"},
                {"name": "present", "type": "boolean"},
            ]
        )
        destination.fields.set_categories(name="kind", terms=["five"])
        destination.fields.set_categories(name="present", as_bool=True)
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(schema_source=source, schema_destination=destination)
        crosswalk.actions.add_multi(terms=scripts)
        assert crosswalk.crud.used_as_text() == set(expected)

    def test_a_number_becomes_an_integer_rounding_half_away_from_zero(self, tmp_path):
        run = build(
            tmp_path,
            [["a"], ["5.0"], ["6"], ["5.5"], ["-5.5"], ["2.5"]],
            source={"a": {"type": "number"}},
            destination={"a": {"type": "integer"}},
        )
        with pytest.warns(UserWarning, match=r"\[whyqd:transform-warned\]"):
            run.process()
        assert run.data["a"].to_list() == [5, 6, 6, -6, 3]
        assert warned(run) == [("a", "integer-rounded")]

    def test_text_is_kept_exactly(self, tmp_path):
        run = build(tmp_path, [["a"], ["'  x  y"], ["a\\b"]])
        run.process()
        assert run.data["a"].to_list() == ["'  x  y", "a\\b"]

    def test_whitespace_in_a_text_field_is_kept_and_fails_required(self, tmp_path):
        run = build(tmp_path, [["k", "a"], ["1", "   "]])
        run.process()
        assert run.data["a"].to_list() == ["   "]
        run = build(
            tmp_path,
            [["k", "a"], ["1", "   "]],
            destination={"k": {"type": "string"}, "a": {"type": "string", "constraints": {"required": True}}},
        )
        with pytest.raises(ValueError):
            run.process()
        assert errors(run) == [("a", "constraint-required", 1)]

    def test_a_date_reads_as_its_period(self, tmp_path):
        run = build(
            tmp_path, [["a"], ["2024-04-13"]], source={"a": {"type": "date"}}, destination={"a": {"type": "month"}}
        )
        run.process()
        assert str(run.data["a"].to_list()[0]).startswith("2024-04-30")

    def test_an_exact_destination_keeps_its_digits(self, tmp_path):
        run = build(
            tmp_path,
            [["a"], ["1234.10"], ["0.125"]],
            destination={"a": {"type": "number", "policy": {"base": "decimal"}}},
        )
        run.process()
        assert [str(v) for v in run.data["a"].to_list()] == ["1234.100", "0.125"]


class TestConstraints:
    @pytest.mark.parametrize(
        "constraints, cells, code, count",
        [
            ({"required": True}, ["1", "", "2"], "constraint-required", 1),
            ({"unique": True}, ["1", "1", "2"], "constraint-unique", 2),
            ({"minimum": 2}, ["1", "2", "3"], "constraint-minimum", 1),
            ({"maximum": 2}, ["1", "2", "3"], "constraint-maximum", 1),
        ],
        ids=lambda v: v if isinstance(v, str) else "",
    )
    def test_a_number_constraint_is_checked(self, tmp_path, constraints, cells, code, count):
        rows = [["key", "a"], *[[str(i), cell] for i, cell in enumerate(cells)]]
        run = build(
            tmp_path, rows, destination={"key": {"type": "string"}, "a": {"type": "number", "constraints": constraints}}
        )
        with pytest.raises(ValueError):
            run.process()
        assert errors(run) == [("a", code, count)]

    @pytest.mark.parametrize(
        "constraints, code", [({"minimum": 2}, "constraint-minimum"), ({"maximum": 2}, "constraint-maximum")]
    )
    def test_an_exact_decimals_bounds_are_checked(self, tmp_path, constraints, code):
        rows = [["key", "a"], ["0", "1.5"], ["1", "2.0"], ["2", "2.5"]]
        exact = {"type": "number", "policy": {"base": "decimal"}, "constraints": constraints}
        run = build(tmp_path, rows, destination={"key": {"type": "string"}, "a": exact})
        with pytest.raises(ValueError):
            run.process()
        assert errors(run) == [("a", code, 1)]

    @pytest.mark.parametrize(
        "constraints, code", [({"minLength": 2}, "constraint-min-length"), ({"maxLength": 2}, "constraint-max-length")]
    )
    def test_a_string_length_is_checked(self, tmp_path, constraints, code):
        cell = "x" if "minLength" in constraints else "xyz"
        run = build(tmp_path, [["a"], [cell]], destination={"a": {"type": "string", "constraints": constraints}})
        with pytest.raises(ValueError):
            run.process()
        assert errors(run) == [("a", code, 1)]

    def test_a_refused_cell_is_not_counted_again_by_required(self, tmp_path):
        run = build(tmp_path, [["a"], ["x"]], destination={"a": {"type": "number", "constraints": {"required": True}}})
        with pytest.raises(ValueError):
            run.process()
        assert errors(run) == [("a", "undeclared-character", 1)]


class TestUnlisted:
    """A value that is none of its field's categories is warned of, by its count and first row, never shown."""

    RELIEFS = ("retail", "charity")

    def run(self, tmp_path, rows, terms=RELIEFS, scripts=None, source=None, **parts):
        constraints = {"enum": [{"name": term} for term in terms]} | parts.pop("constraints", {})
        destination = {"a": {"type": "string", "constraints": constraints} | parts}
        transform = build(tmp_path, rows, source=source, destination=destination, scripts=scripts)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            transform.process()
        return transform

    def unlisted(self, transform) -> list[tuple]:
        return [(f.field, f.count, f.rows) for f in transform.report.findings if f.code == "value-unlisted"]

    def test_text_copied_from_the_data(self, tmp_path):
        run = self.run(tmp_path, [["a"], ["retail"], ["Retail"], ["nursery"], ["charity"]])
        assert self.unlisted(run) == [("a", 2, [1])]
        assert run.data["a"].to_list() == ["retail", "Retail", "nursery", "charity"]
        (found,) = [f for f in run.report.findings if f.code == "value-unlisted"]
        assert found.kind == "warning" and "2 unlisted values" in found.message and "nursery" not in found.message

    def test_each_item_of_a_list(self, tmp_path):
        rows = [["p", "q"], ["retail", ""], ["retail", "2024-04-13"], ["2024-04-01", "2024-04-13"]]
        run = self.run(tmp_path, rows, scripts=["COLLATE > 'a' < ['p', 'q']"], type="list")
        assert self.unlisted(run) == [("a", 3, [1])]

    @pytest.mark.parametrize("blank", ["", "  "])
    def test_a_blank_is_not_a_value(self, tmp_path, blank):
        assert self.unlisted(self.run(tmp_path, [["key", "a"], ["1", blank], ["2", "retail"]])) == []

    @pytest.mark.parametrize("dtype", ["string", "list"])
    @pytest.mark.parametrize("terms", [RELIEFS, (True, False)], ids=["text", "boolean"])
    def test_an_assigned_term_is_listed(self, tmp_path, dtype, terms):
        source = {"b": {"constraints": {"enum": [{"name": "x"}, {"name": "y"}]}}}
        scripts = [f"CATEGORISE > 'a'::{term!r} < 'b'::['{cell}']" for term, cell in zip(terms, "xy", strict=True)]
        run = self.run(tmp_path, [["b"], ["x"], ["y"]], terms=terms, scripts=scripts, source=source, type=dtype)
        assert self.unlisted(run) == [] and run.data["a"].null_count() == 0

    def test_a_specified_default_is_listed(self, tmp_path):
        source = {"b": {"constraints": {"enum": [{"name": "x"}, {"name": "y"}]}}}
        scripts = ["CATEGORISE > 'a'::'retail' < 'b'::['x']"]
        constraints = {"default": {"name": "unknown"}}
        run = self.run(tmp_path, [["b"], ["x"], ["y"]], scripts=scripts, source=source, constraints=constraints)
        assert run.data["a"].to_list() == ["retail", "unknown"] and self.unlisted(run) == []

    @pytest.mark.parametrize(
        "dtype, terms, cells",
        [
            ("integer", ("1", "2"), ["1", "3"]),
            ("number", ("1", "2.50"), ["2.5", "3"]),
            ("date", ("2024-04-13",), ["2024-04-13", "2024-05-13"]),
            ("boolean", (True,), ["true", "false"]),
        ],
        ids=lambda v: v if isinstance(v, str) else "",
    )
    def test_a_typed_fields_terms_are_coerced_as_its_cells_are(self, tmp_path, dtype, terms, cells):
        run = self.run(tmp_path, [["a"], *[[cell] for cell in cells]], terms=terms, type=dtype)
        assert self.unlisted(run) == [("a", 1, [1])]

    def test_a_typed_lists_terms_are_coerced_as_its_items_are(self, tmp_path):
        scripts = ["COLLATE > 'a' < ['p', 'q']"]
        rows = [["p", "q"], ["1", "2"], ["2", "3"]]
        run = self.run(tmp_path, rows, terms=("1", "2"), scripts=scripts, type="list", itemType="integer")
        assert self.unlisted(run) == [("a", 1, [1])]

    def test_strict_makes_it_an_error(self, tmp_path):
        constraints = {"enum": [{"name": "retail"}]}
        run = build(tmp_path, [["a"], ["nursery"]], destination={"a": {"type": "string", "constraints": constraints}})
        with pytest.raises(ConformanceError):
            run.process(strict=True)


class TestUnlistedTerms:
    """A source term that is none of its field's categories, which `CATEGORISE` would leave out without a word."""

    SCRIPTS = ("CATEGORISE > 'a'::'retail' < 'b'::['x']",)

    def build(self, tmp_path, cells, terms=("x", "y"), scripts=SCRIPTS, missing=None, **parts):
        source = {"b": {"constraints": {"enum": [{"name": term} for term in terms]}} | parts}
        destination = {"a": {"type": "string", "constraints": {"enum": [{"name": "retail"}]}}}
        rows = [["key", "b"], *[[str(i), cell] for i, cell in enumerate(cells)]]
        return build(tmp_path, rows, source=source, destination=destination, scripts=list(scripts), missing=missing)

    def unlisted(self, findings) -> list[tuple]:
        return [(f.kind, f.field, f.count) for f in findings if f.code == "term-unlisted"]

    def test_a_run_warns_and_the_crosswalk_returns_them(self, tmp_path):
        run = self.build(tmp_path, ["x", "new", "y", "new"])
        with pytest.warns(UserWarning, match=r"\[whyqd:transform-warned\]"):
            run.process()
        assert run.data["a"].to_list() == ["retail", None, None, None]
        assert self.unlisted(run.report.findings) == [("warning", "b", 2)]
        crosswalk, source = run.crosswalk, run.model.dataSource
        assert self.unlisted(crosswalk.diagnose(data_source=source).findings) == [("warning", "b", 2)]
        assert crosswalk.unlisted(data_source=source) == {"b": {"new": 2}}
        assert crosswalk.validate(data_source=source)

    def test_a_listed_term_no_action_assigns_is_deliberate(self, tmp_path):
        run = self.build(tmp_path, ["x", "y"])
        run.process()
        assert run.report.findings == []

    def test_strict_makes_it_an_error(self, tmp_path):
        with pytest.raises(ConformanceError):
            self.build(tmp_path, ["x", "new"]).process(strict=True)

    @pytest.mark.parametrize("blank", ["", "  ", "N/A"])
    def test_a_blank_or_missing_value_is_not_a_term(self, tmp_path, blank):
        run = self.build(tmp_path, ["x", blank], missing=["N/A"])
        assert run.crosswalk.unlisted(data_source=run.model.dataSource) == {}

    def test_a_typed_fields_terms_are_matched_as_the_action_matches_them(self, tmp_path):
        scripts = ["CATEGORISE > 'a'::'retail' < 'b'::['1']"]
        run = self.build(tmp_path, ["1", "01", "3"], terms=("1", "2"), scripts=scripts, type="integer")
        assert run.crosswalk.unlisted(data_source=run.model.dataSource) == {"b": {"3": 1}}

    def test_any_value_lists_no_terms(self, tmp_path):
        scripts = ["CATEGORISE > 'a'::'retail' < 'b'::[True]"]
        run = self.build(tmp_path, ["x", "new"], terms=(True, False), scripts=scripts)
        assert run.crosswalk.unlisted(data_source=run.model.dataSource) == {}

    def test_a_field_no_action_categorises_is_not_checked(self, tmp_path):
        run = self.build(tmp_path, ["x", "new"], scripts=["RENAME > 'a' < ['key']"])
        assert run.crosswalk.unlisted(data_source=run.model.dataSource) == {}


class TestWarnings:
    @pytest.mark.parametrize(
        "cell, code",
        [
            ("£5", "currency-read"),
            ("(5)", "sign-read"),
            ("5%", "percent-read"),
            ("1.234.567", "marks-read"),
            ("1e3", "exponent-read"),
        ],
    )
    def test_a_declared_type_reads_what_has_one_reading_and_warns(self, tmp_path, cell, code):
        run = build(tmp_path, [["a"], [cell]], destination={"a": {"type": "number"}})
        with pytest.warns(UserWarning, match=r"\[whyqd:transform-warned\]"):
            run.process()
        assert warned(run) == [("a", code)]

    def test_declaring_a_reading_confirms_it(self, tmp_path):
        declared = {"a": {"type": "number", "policy": {"rules": {"currency": ["£"]}}}}
        run = build(tmp_path, [["a"], ["£5"]], source=declared, destination={"a": {"type": "number"}})
        run.process()
        assert run.data["a"].to_list() == [5.0]
        assert warned(run) == []

    def test_a_read_with_something_to_check_warns_and_builds(self, tmp_path):
        run = build(
            tmp_path,
            [["a"], ["2024-04-13 12:45"]],
            source={"a": {"type": "date"}},
            destination={"a": {"type": "date"}},
        )
        with pytest.warns(UserWarning, match=r"\[whyqd:transform-warned\]"):
            run.process()
        assert warned(run) == [("a", "time-dropped")]

    def test_several_currencies_warn(self, tmp_path):
        policy = {"rules": {"currency": ["£", "€"]}}
        declared = {"a": {"type": "number", "policy": policy}}
        run = build(tmp_path, [["a"], ["£5"], ["€6"]], source=declared, destination={"a": {"type": "number"}})
        with pytest.warns(UserWarning):
            run.process()
        assert warned(run) == [("a", "several-currencies")]

    def test_several_undeclared_currencies_warn(self, tmp_path):
        run = build(tmp_path, [["a"], ["£5"], ["$6"]], destination={"a": {"type": "number"}})
        with pytest.warns(UserWarning):
            run.process()
        assert warned(run) == [("a", "currency-read"), ("a", "several-currencies")]

    def test_one_currency_seen_does_not_warn(self, tmp_path):
        declared = {"a": {"type": "number", "policy": {"rules": {"currency": ["£", "€"]}}}}
        run = build(tmp_path, [["a"], ["£5"]], source=declared, destination={"a": {"type": "number"}})
        run.process()
        assert warned(run) == []


class TestActions:
    def test_a_built_date_reads_by_the_actions_policy(self, tmp_path):
        run = build(
            tmp_path,
            [["d", "m", "y"], ["01", "02", "2024"]],
            destination={"when": {"type": "date"}},
            scripts=["UNITE > 'when' < '/'::['d','m','y']"],
        )
        with pytest.raises(ValueError):
            run.process()
        assert errors(run) == [("when", "two-readings", 1)]
        script = run.crosswalk.crud.get_all()[0]
        script.policy = PolicyModel(format="dd/mm/yyyy")
        run.crosswalk.crud.get_all()[0].policy = script.policy
        run.process()
        assert str(run.data["when"].to_list()[0]).startswith("2024-02-01")

    def test_an_actions_policy_is_checked_against_its_destination(self, tmp_path):
        run = build(
            tmp_path,
            [["d", "m"], ["13", "04"]],
            destination={"when": {"type": "number"}},
            scripts=["UNITE > 'when' < '/'::['d','m']"],
        )
        run.crosswalk.crud.get_all()[0].policy = PolicyModel(format="dd/MM")
        with pytest.raises(ValueError, match=r"\[whyqd:policy-conflict\]"):
            run.process()

    def test_a_destination_cannot_say_how_a_publisher_wrote_it(self, tmp_path):
        run = build(tmp_path, [["a"], ["5"]], destination={"a": {"type": "date", "policy": {"format": "dd/MM/yyyy"}}})
        with pytest.raises(ValueError, match=r"\[whyqd:policy-on-destination\]"):
            run.process()

    def test_calculate_reads_each_input_by_its_declaration(self, tmp_path):
        pounds = {"type": "number", "policy": {"rules": {"currency": ["£"]}}}
        run = build(
            tmp_path,
            [["a", "b"], ["£5", "2"]],
            source={"a": pounds},
            destination={"total": {"type": "number"}},
            scripts=["CALCULATE > 'total' < [+ 'a', - 'b']"],
        )
        run.process()
        assert run.data["total"].to_list() == [3.0]

    def test_calculate_halts_on_an_input_it_cannot_read(self, tmp_path):
        run = build(
            tmp_path,
            [["a", "b"], ["<5", "2"]],
            destination={"total": {"type": "number"}},
            scripts=["CALCULATE > 'total' < [+ 'a', - 'b']"],
        )
        with pytest.raises(ValueError):
            run.process()
        assert errors(run) == [("a", "undeclared-character", 1)]

    def test_select_newest_reads_its_dates_by_their_declaration(self, tmp_path):
        run = build(
            tmp_path,
            [["old", "old_date", "new", "new_date"], ["a", "01/02/2020", "b", "01/02/2024"]],
            source={
                "old_date": {"type": "date", "policy": {"format": "dd/mm/yyyy"}},
                "new_date": {"type": "date", "policy": {"format": "dd/mm/yyyy"}},
            },
            destination={"latest": {"type": "string"}},
            scripts=["SELECT_NEWEST > 'latest' < ['old' + 'old_date', 'new' + 'new_date']"],
        )
        run.process()
        assert run.data["latest"].to_list() == ["b"]

    def test_unite_renders_a_date_as_its_date(self, tmp_path):
        run = build(
            tmp_path,
            [["x", "d"], ["a", "2024-01-02"]],
            source={"d": {"type": "date"}},
            destination={"z": {"type": "string"}},
            scripts=["UNITE > 'z' < '|'::['x', 'd']"],
        )
        run.process()
        assert run.data["z"].to_list() == ["a|2024-01-02"]

    @pytest.mark.parametrize("after, expected", [([], ["x", None, None, "y, z"]), (["DEBLANK"], ["x", None, "y, z"])])
    def test_unite_of_blank_cells_is_blank(self, tmp_path, after, expected):
        run = build(
            tmp_path,
            # The second and third rows are blank, the third by a space and a hard space
            [["a", "b"], ["x", " "], ["", ""], [" ", "\u00a0"], ["y", "z"]],
            destination={"z": {"type": "string"}},
            scripts=["UNITE > 'z' < ', '::['a', 'b']", *after],
        )
        run.process()
        assert run.data["z"].to_list() == expected

    def test_calculate_of_blank_cells_is_blank(self, tmp_path):
        run = build(
            tmp_path,
            [["a", "b"], ["5", ""], ["", ""], ["0", ""]],
            destination={"total": {"type": "number"}},
            scripts=["CALCULATE > 'total' < [+ 'a', - 'b']"],
        )
        run.process()
        assert run.data["total"].to_list() == [5.0, None, 0.0]

    @pytest.mark.parametrize(
        "after",
        ["RENAME > 'z' < ['a']", "PIVOT_LONGER > ['name_2', 'value_2'] < ['a']"],
    )
    def test_a_column_pivoted_into_rows_cannot_be_read_after(self, tmp_path, after):
        fields = ["name", "value", "name_2", "value_2", "z"]
        run = build(
            tmp_path,
            [["id", "a", "b"], ["1", "x", "y"]],
            destination={name: {"type": "string"} for name in fields},
            scripts=["PIVOT_LONGER > ['name', 'value'] < ['a', 'b']", after],
        )
        with pytest.raises(ValueError, match=r"`a`.*`PIVOT_LONGER`.*\[whyqd:field-pivoted\]"):
            run.process()

    def test_a_built_field_is_read_after_it_is_built_and_not_before(self, tmp_path):
        split, joined = "SEPARATE > ['p', 'q'] < '-'::['a']", "UNITE > 'z' < '+'::['q', 'p']"
        given = [["id", "a"], ["1", "x-y"]]
        fields = {name: {"type": "string"} for name in ("p", "q", "z")}
        run = build(tmp_path, given, destination=fields, scripts=[split, joined])
        run.process()
        assert run.data["z"].to_list() == ["y+x"]
        run = build(tmp_path, given, destination=fields, scripts=[joined, split])
        with pytest.raises(ValueError, match=r"Action 0 .*`q` and `p` before.*\[whyqd:field-unbuilt\]"):
            run.process()

    def test_a_column_read_before_its_pivot_runs(self, tmp_path):
        run = build(
            tmp_path,
            [["id", "a", "b"], ["1", "x", "y"]],
            destination={"name": {"type": "string"}, "value": {"type": "string"}, "z": {"type": "string"}},
            scripts=["RENAME > 'z' < ['a']", "PIVOT_LONGER > ['name', 'value'] < ['a', 'b']"],
        )
        run.process()
        assert run.data["z"].to_list() == ["x", "x"]

    def test_categorise_matches_a_typed_source_by_its_text(self, tmp_path):
        codes = {"type": "integer", "constraints": {"category": [{"name": "1"}, {"name": "2"}]}}
        run = build(
            tmp_path,
            [["k", "a"], ["0", "1"], ["1", "2"]],
            source={"a": codes},
            destination={
                "k": {"type": "string"},
                "z": {"type": "string", "constraints": {"category": [{"name": "x"}]}},
            },
            scripts=["RENAME > 'k' < ['k']", "CATEGORISE > 'z'::'x' < 'a'::['1']"],
        )
        run.process()
        assert run.data["z"].eq("x").fill_null(False).to_list() == [True, False]

    def test_dedupe_compares_lists_by_value(self, tmp_path):
        run = build(
            tmp_path,
            [["a", "c"], ["x", "1"], ["x", "1"]],
            destination={"b": {"type": "list"}},
            scripts=["COLLATE > 'b' < ['a', 'c']", "DEDUPE"],
        )
        run.process()
        assert run.data["b"].to_list() == [["x", "1"]]


class TestListItems:
    COLLATE = ["COLLATE > 'z' < ['p', 'q']"]

    def run(self, tmp_path, rows, item_type=None):
        parts = {"type": "list"} | ({"itemType": item_type} if item_type else {})
        return build(tmp_path, rows, destination={"z": parts}, scripts=self.COLLATE)

    def test_each_item_read_as_its_type(self, tmp_path):
        run = self.run(tmp_path, [["p", "q"], ["2024-04-13", "2024-05-01"]], "date")
        run.process()
        assert run.data["z"].to_list() == [[date(2024, 4, 13), date(2024, 5, 1)]]
        assert run.data["z"].dtype == pl.List(pl.Date)

    def test_numbers_and_an_empty_item(self, tmp_path):
        run = self.run(tmp_path, [["p", "q"], ["5", ""], ["7", "8"]], "integer")
        run.process()
        assert run.data["z"].to_list() == [[5, None], [7, 8]]

    def test_untyped_items_stay_text(self, tmp_path):
        run = self.run(tmp_path, [["p", "q"], ["5", "2024-04-13"]])
        run.process()
        assert run.data["z"].to_list() == [["5", "2024-04-13"]]

    def test_an_item_that_cannot_be_read_halts_at_its_row(self, tmp_path):
        run = self.run(tmp_path, [["p", "q"], ["5", "7"], ["8", "TBC"]], "integer")
        with pytest.raises(ConformanceError):
            run.process()
        (error,) = [f for f in run.report.findings if f.kind == "error"]
        assert (error.field, error.rows) == ("z", [1])


class TestDiagnose:
    def test_a_schema_is_checked_before_any_crosswalk_exists(self, tmp_path):
        path = tmp_path / "source.csv"
        path.write_text("a,b\n<5,x\n7,y\n", encoding="utf-8")
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=path, mimetype="CSV")
        schema = qd.SchemaDefinition()
        schema.derive_model(data=datasource.get)
        schema.fields.get(name="a").dtype = "number"
        report = qd.DataSourceDefinition().diagnose(source=path, mimetype="CSV", schema=schema)[0]
        assert [(f.field, f.code, f.count) for f in report.findings if f.kind == "error"] == [
            ("a", "undeclared-character", 1)
        ]

    def test_without_a_schema_nothing_is_typed(self, tmp_path):
        path = tmp_path / "source.csv"
        path.write_text("a\n£5\n", encoding="utf-8")
        report = qd.DataSourceDefinition().diagnose(source=path, mimetype="CSV")[0]
        assert [f for f in report.findings if f.field] == []


class TestPresence:
    """A field's categories derived as booleans, and `CATEGORISE` assigning `True` to a cell holding a value of its type."""

    RELIEF = {"k": {"type": "string"}, "relief": {"type": "string", "constraints": {"category": [{"name": "present"}]}}}
    SCRIPTS = ["RENAME > 'k' < ['k']", "CATEGORISE > 'relief'::'present' < 'a'::[True]"]
    HALTS = [(name, c["text"]) for name, g in PRESENCE["groups"].items() for c in g["cases"] if c["outcome"] == "halts"]

    @staticmethod
    def field(group: dict) -> dict:
        constraints = {"category": [{"name": True}, {"name": False}]}
        return {
            "type": group["type"],
            "constraints": constraints | ({"zeroAsTrue": True} if group["zeroAsTrue"] else {}),
        }

    @pytest.mark.parametrize("name", list(PRESENCE["groups"]))
    def test_a_cell_is_present_as_the_key_says(self, tmp_path, name):
        group = PRESENCE["groups"][name]
        cases = [c for c in group["cases"] if c["outcome"] != "halts"]
        rows = [["k", "a"], *[[str(i), c["text"]] for i, c in enumerate(cases)]]
        run = build(tmp_path, rows, source={"a": self.field(group)}, destination=self.RELIEF, scripts=self.SCRIPTS)
        run.process()
        assert run.data["relief"].eq("present").fill_null(False).to_list() == [c["outcome"] == "present" for c in cases]

    @pytest.mark.parametrize("name, text", HALTS)
    def test_a_cell_that_cannot_be_its_type_halts(self, tmp_path, name, text):
        group = PRESENCE["groups"][name]
        run = build(
            tmp_path,
            [["k", "a"], ["0", text]],
            source={"a": self.field(group)},
            destination=self.RELIEF,
            scripts=self.SCRIPTS,
        )
        with pytest.raises(ValueError):
            run.process()

    def test_zero_as_true_is_written_by_set_categories(self):
        schema = qd.SchemaDefinition()
        schema.set(schema={"name": "source"})
        schema.fields.add(term={"name": "a", "type": "number"})
        schema.fields.set_categories(name="a", as_bool=True, zero_as_true=True)
        assert schema.fields.get(name="a").constraints.zeroAsTrue is True

    @pytest.mark.parametrize("dtype", ["date", "string", "boolean"])
    def test_zero_as_true_is_refused_on_a_field_with_no_zero(self, dtype):
        with pytest.raises(ValueError):
            FieldModel(name="a", type=dtype, constraints={"zeroAsTrue": True})


class TestBarkingAndDagenham:
    """A fixed-width export split into a workbook: each relief is present where its start date is, and a spacer of
    padding is blank, never present."""

    HERE = DATA / "sample" / "barking-dagenham"
    RELIEFS = {
        "empty_from": "empty",
        "mand_from": "mandatory",
        "disc_from": "discretionary",
        "sbrr_from": "small_business",
        "rtl_from": "retail",
    }

    def transform(self, declared: bool) -> qd.TransformDefinition:
        stored = qd.TransformDefinition(transform=self.HERE / "barking-dagenham.TRANSFORM")
        source = stored.get.dataSource.model_copy(update={"path": str(self.HERE / "source-data.XLSX")})
        crosswalk = stored.get.crosswalk
        for field in crosswalk.schemaSource.fields:
            if field.name.strip() in [*self.RELIEFS, "liable_from"]:
                field.dtype = "date"
                field.policy = PolicyModel(format="dd.MM.yyyy") if declared else None
        return qd.TransformDefinition(crosswalk=crosswalk, data_source=source)

    def cells(self, name: str) -> list[str]:
        """A column's cells as the workbook holds them, read apart from whyqd."""
        rows = list(
            openpyxl.load_workbook(self.HERE / "source-data.XLSX", read_only=True).active.iter_rows(values_only=True)
        )
        column = [str(h).strip() for h in rows[0]].index(name)
        return ["" if row[column] is None else str(row[column]).strip() for row in rows[1:]]

    def test_a_day_that_could_be_a_month_halts_until_the_order_is_declared(self):
        run = self.transform(declared=False)
        with pytest.raises(ValueError):
            run.process()
        want = {}
        for name in self.RELIEFS:
            for cell in self.cells(name):
                day, month, _ = (cell.split(".") + ["", "", ""])[:3]
                if cell and int(day) <= 12 and day != month:
                    want[name] = want.get(name, 0) + 1
        got = {}
        for found in run.report.findings:
            if found.kind == "error" and found.code == "two-readings" and found.field.strip() in self.RELIEFS:
                got[found.field.strip()] = got.get(found.field.strip(), 0) + found.count
        assert got == want

    def test_a_relief_is_present_where_its_start_date_is(self):
        run = self.transform(declared=True)
        run.process()
        types = [value or [] for value in run.data["occupierReliefType"].to_list()]
        for name, term in self.RELIEFS.items():
            assert [term in held for held in types] == [bool(cell) for cell in self.cells(name)], name


class TestUsdate:
    def test_a_1x_usdate_upgrades_to_a_month_first_date(self):
        stored = json.loads((DATA / "test_basildon_source.schema").read_text(encoding="utf-8"))
        stored["fields"][0]["type"] = "usdate"
        with warnings.catch_warnings():
            warnings.simplefilter("error", FutureWarning)
            field = qd.SchemaDefinition(source=stored).get.fields[0]
        assert field.dtype == "date"
        assert field.policy.format == "MM/dd/yyyy"

    @pytest.mark.parametrize("pattern", ["MM/yyyy", "dd/MM"])
    def test_its_pattern_is_checked_as_a_date_s(self, pattern):
        with pytest.raises(ValueError, match=r"\[whyqd:policy-pattern\]"):
            PolicyModel(format=pattern).check(name="f", dtype="usdate")

    def test_it_saves_back_as_1x_wrote_it(self):
        stored = json.loads((DATA / "test_basildon_source.schema").read_text(encoding="utf-8"))
        stored["fields"][0]["type"] = "usdate"
        written = json.loads(qd.SchemaDefinition(source=stored).get_json(format="1.x"))
        assert written["fields"][0]["type"] == "usdate"
        assert "policy" not in written["fields"][0]

    def test_it_reads_month_first_and_is_deprecated_in_2_0(self, tmp_path):
        with pytest.warns(FutureWarning, match=r"`a`.*\[whyqd:usdate-deprecated\]"):
            run = build(
                tmp_path,
                [["a"], ["04/13/2024"], ["04-13-2024"]],
                source={"a": {"type": "usdate"}},
                destination={"a": {"type": "date"}},
            )
        run.process()
        assert [str(v)[:10] for v in run.data["a"].to_list()] == ["2024-04-13", "2024-04-13"]


def test_a_run_leaves_an_action_policy_as_written(tmp_path):
    action = {"script": "NEW > 'a' < ['01/02/2024 3:30']", "policy": {"format": "dd/MM/yyyy h:mm"}}
    run = build(tmp_path, [["x"], ["1"]], destination={"a": {"type": "datetime"}}, scripts=[action])
    run.process()
    assert str(run.data["a"][0]) == "2024-02-01 03:30:00"
    assert run.crosswalk.actions.get_all()[0].policy.format == "dd/MM/yyyy h:mm"


def test_an_action_script_model_holds_its_policy():
    held = ActionScriptModel(script="NEW > 'a' < ['1']", policy={"format": "dd/MM/yyyy"})
    assert held.policy.format == "dd/MM/yyyy"
