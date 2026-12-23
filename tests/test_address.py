# SPDX-License-Identifier: BSD-3-Clause
"""A table's rows and columns as a spreadsheet names them and as whyqd does, each found from the other by what was
read. The sheet rows expected are read by openpyxl, apart from whyqd's own reader."""

from pathlib import Path

import openpyxl
import pytest

import whyqd as qd
from whyqd.sources.address import AddressParser
from whyqd.sources.excel import ExcelParser

DATA = Path(__file__).resolve().parent / "data"
WORKBOOK = DATA / "working_test_world_bank_data.xlsx"
DIALECT = [{"skipRows": 3}, {}, {}]


def derived(path: Path, mimetype: str, dialect=None, **given) -> qd.DataSourceDefinition:
    source = qd.DataSourceDefinition()
    source.derive_model(source=path, mimetype=mimetype, dialect=dialect, **given)
    return source


def written(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "source.csv"
    path.write_text(text, encoding="utf-8")
    return path


class TestLetters:
    @pytest.mark.parametrize("column", [0, 25, 26, 51, 52, 63, 701, 702, 16383])
    def test_letters_as_a_spreadsheet_writes_them(self, column):
        letters = openpyxl.utils.get_column_letter(column + 1)
        assert AddressParser().letters(column=column) == letters
        assert AddressParser().index(letters=letters) == column

    def test_columns_in_the_order_named_each_once(self):
        assert AddressParser().columns(letters="c, A:B,b", names=list("wxyz")) == ["y", "w", "x"]

    @pytest.mark.parametrize(
        "letters, code",
        [("1:2", "columns-form"), ("B:A", "columns-form"), ("", "columns-form"), ("A:E", "columns-absent")],
    )
    def test_refused(self, letters, code):
        with pytest.raises(ValueError, match=rf"\[whyqd:{code}\]"):
            AddressParser().columns(letters=letters, names=list("wxyz"))


class TestLayout:
    def test_each_sheet_of_a_workbook(self):
        data, countries, indicators = derived(WORKBOOK, "xlsx", DIALECT).structure()
        assert (data.sheet, str(data.header), str(data.rows), str(data.index)) == ("Data", "4:4", "5:268", "0:263")
        assert (str(data.letters), len(data.columns)) == ("A:BL", 64)
        assert (str(countries.header), str(countries.rows)) == ("1:1", "2:264")
        assert str(indicators.rows) == "2:2"

    def test_a_saved_data_source_gives_the_layout_it_was_derived_with(self, tmp_path):
        source = derived(WORKBOOK, "xlsx", DIALECT)
        source.save(directory=tmp_path)
        saved = [qd.DataSourceDefinition(source=path).structure()[0] for path in sorted(tmp_path.iterdir())]
        assert saved == sorted(source.structure(), key=lambda layout: layout.name)

    def test_no_header_and_no_rows(self, tmp_path):
        path = written(tmp_path, "a,b\n")
        alone = derived(path, "csv").structure()[0]
        assert (str(alone.header), alone.rows, alone.index) == ("1:1", None, None)
        bare = derived(path, "csv", {"headerRowCount": 0}).structure()[0]
        assert (bare.header, str(bare.rows), str(bare.index)) == (None, "1:1", "0:0")


class TestRowKeys:
    def test_a_key_is_the_row_the_spreadsheet_shows(self):
        source = derived(WORKBOOK, "xlsx", DIALECT)
        sheet = openpyxl.load_workbook(WORKBOOK, read_only=True)["Data"]
        rows = {n: row[0] for n, row in enumerate(sheet.iter_rows(max_col=1, values_only=True), 1)}
        table = source.get_data(sheet="Data")
        for row in (5, 6, 100, 268):
            (key,) = source.row_index(rows=str(row), sheet="Data")
            assert table.filter(table["__row__"] == key)["Country Name"].to_list() == [rows[row]]

    def test_ranges_in_the_order_named_each_once(self):
        source = derived(DATA / "HDR-2007-2008-Table-03.xlsx", "xlsx", {"headerRowCount": 0})
        assert source.row_index(rows="145:181,1:15,10") == [*range(144, 181), *range(15)]

    def test_a_range_passes_over_blank_rows_left_out(self, tmp_path):
        source = derived(written(tmp_path, "a,b\n1,2\n\n3,4\n\n5,6\n"), "csv", {"skipBlankRows": True})
        assert source.row_index(rows="2:6") == [0, 1, 2]
        assert source.row_index(rows="4") == [1]
        with pytest.raises(ValueError, match=r"line 3.*\[whyqd:rows-absent\]"):
            source.row_index(rows="3")

    def test_each_row_of_a_record_is_its_key(self, tmp_path):
        path = written(tmp_path, "a,b\nc\n1,2\n3\n4,5\n6\n")
        source = derived(path, "csv", {"rowsPerRecord": [2, 1]})
        assert str(source.structure()[0].header) == "1:2"
        assert [source.row_index(rows=str(n)) for n in (3, 4, 5, 6)] == [[0], [0], [1], [1]]

    def test_a_line_inside_a_quoted_cell_is_its_row(self, tmp_path):
        source = derived(written(tmp_path, 'a,b\n1,"x\ny"\n2,z\n'), "csv")
        assert [source.row_index(rows=str(n)) for n in (2, 3, 4)] == [[0], [0], [1]]

    @pytest.mark.parametrize(
        "rows, code",
        [("4", "rows-absent"), ("1:10", "rows-absent"), ("269", "rows-absent")]
        + [(rows, "rows-form") for rows in ("8:5", "A", "5:", ":5", "-1", "", "5;6")],
    )
    def test_refused(self, rows, code):
        with pytest.raises(ValueError, match=rf"\[whyqd:{code}\]"):
            derived(WORKBOOK, "xlsx", DIALECT).row_index(rows=rows, sheet="Data")


class TestShow:
    def test_rows_and_keys_show_the_same(self):
        source = derived(WORKBOOK, "xlsx", DIALECT)
        by_row = source.show(rows="5:6", letters="A:B,E", sheet="Data")
        assert by_row == source.show(index="0:1", letters="A:B,E", sheet="Data")
        assert (by_row.letters, by_row.columns) == (["A", "B", "E"], ["Country Name", "Country Code", "1960"])
        assert [(str(r.rows), r.index, r.cells[:2]) for r in by_row.rows] == [
            ("5:5", 0, ["Aruba", "ABW"]),
            ("6:6", 1, ["Afghanistan", "AFG"]),
        ]

    @pytest.mark.parametrize("given", [{}, {"rows": "5", "index": "0"}])
    def test_one_numbering_is_named(self, given):
        with pytest.raises(ValueError, match=r"\[whyqd:rows-numbering\]"):
            derived(WORKBOOK, "xlsx", DIALECT).show(**given, sheet="Data")

    def test_a_key_past_the_last_is_refused(self):
        with pytest.raises(ValueError, match=r"0:263.*\[whyqd:rows-absent\]"):
            derived(WORKBOOK, "xlsx", DIALECT).show(index="264", sheet="Data")


class TestSheets:
    def test_several_sheets_ask_for_one_and_list_them(self):
        with pytest.raises(ValueError, match=r"`Data`, `Metadata - Countries`.*\[whyqd:sheet-several\]"):
            derived(WORKBOOK, "xlsx", DIALECT).get_data()

    def test_a_schema_is_derived_from_one_of_several_sheets(self):
        source = derived(WORKBOOK, "xlsx", DIALECT)
        with pytest.raises(ValueError, match=r"3 sheets: `Data`, `Metadata - Countries`.*\[whyqd:sheet-several\]"):
            qd.SchemaDefinition().derive_model(data=source.get)
        schema = qd.SchemaDefinition()
        schema.derive_model(data=source.get[1])
        assert [field.name for field in schema.get.fields][:2] == ["Country Code", "Region"]

    def test_several_sheets_are_each_described_and_named(self):
        source = derived(WORKBOOK, "xlsx", DIALECT)
        names = [f"{WORKBOOK.name}::{s}" for s in ("Data", "Metadata - Countries", "Metadata - Indicators")]
        assert source.describe == [{"name": name, "title": None, "description": None} for name in names]
        assert repr(source) == f"Data: `{'`, `'.join(names)}`"

    @pytest.mark.parametrize("dialect", [{"skipRows": 3}, [{"skipRows": 3}, {}]], ids=["one", "two"])
    def test_settings_for_fewer_sheets_than_there_are_list_them(self, dialect):
        with pytest.raises(ValueError, match=r"3 sheets.*`Data`, `Metadata - Countries`.*\[whyqd:dialects-count\]"):
            derived(WORKBOOK, "xlsx", dialect)

    def test_a_sheet_the_workbook_does_not_have(self):
        with pytest.raises(ValueError, match=r"`Metadata - Indicators`.*\[whyqd:sheet-unknown\]"):
            derived(WORKBOOK, "xlsx", DIALECT).get_data(sheet="Dat")

    def test_a_sheet_of_a_text_file_is_refused(self, tmp_path):
        with pytest.raises(ValueError, match=r"no sheets.*\[whyqd:sheet-unknown\]"):
            derived(written(tmp_path, "a\n1\n"), "csv").get_data(sheet="Data")

    def test_one_sheet_derived_alone_is_the_one_derived_with_the_rest(self):
        alone = derived(WORKBOOK, "xlsx", {"skipRows": 3}, sheet="Data")
        every = derived(WORKBOOK, "xlsx", DIALECT)
        assert alone.exclude_uuid(model=alone.get) == every.exclude_uuid(model=every.get[0])
        assert alone.structure() == every.structure()[:1]

    def test_one_sheet_is_derived_without_reading_another(self, monkeypatch):
        read = []
        grid = ExcelParser.grid

        def counted(self, *, source, mime, dialect):
            read.append(dialect.sheet)
            return grid(self, source=source, mime=mime, dialect=dialect)

        monkeypatch.setattr(ExcelParser, "grid", counted)
        derived(WORKBOOK, "xlsx", sheet="Metadata - Countries")
        assert read == ["Metadata - Countries"]

    def test_a_sheet_to_derive_that_is_not_there(self, tmp_path):
        with pytest.raises(ValueError, match=r"`Metadata - Countries`.*\[whyqd:sheet-given\]"):
            derived(WORKBOOK, "xlsx", sheet="Countries")
        with pytest.raises(ValueError, match=r"no sheets.*\[whyqd:sheet-unknown\]"):
            derived(written(tmp_path, "a\n1\n"), "csv", sheet="Data")

    def test_one_sheet_needs_no_name(self):
        source = derived(DATA / "HDR-2007-2008-Table-03.xlsx", "xlsx", {"headerRowCount": 0})
        assert source.get_data().equals(source.get_data(sheet="Table 3"))
