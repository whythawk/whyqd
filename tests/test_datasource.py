# SPDX-License-Identifier: BSD-3-Clause
from pathlib import Path
import polars as pl
import pytest
from pydantic import AnyUrl

import whyqd as qd
from whyqd.models import CitationModel
from whyqd.parsers.definition import DefinitionParser
from whyqd.reading.conformance import ConformanceParser
from whyqd.sources.datasource import DataSourceParser

DIRECTORY = Path(__file__).resolve().parent / "data"
DATA = {
    "SINGLE": DIRECTORY / "raw_E06000044_014_0.XLSX",
    "MULTI": DIRECTORY / "raw_multi_E06000044_014.xlsx",
    "CTHULHU": DIRECTORY / "HDR-2007-2008-Table-03.xlsx",
    "CSV": DIRECTORY / "test_data.csv",
}
MIMETYPE = "XLSX"
CSVTYPE = "CSV"
MODEL = {"SINGLE": DefinitionParser().load(source=DIRECTORY / "raw_E06000044_014_0.data")}


class TestDataSource:
    def test_single(self, tmp_path):
        # Create
        TEST_DIRECTORY = str(tmp_path) + "/"
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=DATA["SINGLE"], mimetype=MIMETYPE)
        citation = {
            "author": "Gavin Chait",
            "month": "feb",
            "year": 2020,
            "title": "Portsmouth City Council normalised database of commercial ratepayers",
            "url": "https://github.com/whythawk/whyqd/tree/master/tests/data",
        }
        datasource.set_citation(citation=citation)
        datasource.save(directory=TEST_DIRECTORY)
        datasource.validate()
        assert datasource.get.get_checksum("bytes")
        # The read finds the columns and rows 1.x found; its types and checksum are 2.0's, every cell text
        stored = qd.DataSourceDefinition(source=MODEL["SINGLE"]).get
        assert [c.name for c in datasource.get.columns] == [c.name for c in stored.columns]
        assert datasource.get.index == stored.index
        assert datasource.get.citation.url == AnyUrl(MODEL["SINGLE"]["citation"]["url"])

    def test_load_single(self):
        datasource = qd.DataSourceDefinition(source=MODEL["SINGLE"])
        datasource.validate()

    def test_derive_returns_what_it_derived(self):
        datasource = qd.DataSourceDefinition()
        assert datasource.derive_model(source=DATA["CSV"], mimetype=CSVTYPE) is datasource.get

    def test_a_citation_may_say_no_month_or_year(self):
        citation = CitationModel(author="A. N. Author", title="Undated", month=None, year=None)
        assert (citation.month, citation.year) == (None, None)

    def test_a_citation_at_index_0_cites_the_first_sheet_alone(self):
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=DATA["MULTI"], mimetype=MIMETYPE)
        datasource.set_citation(citation={"author": "A. N. Author", "title": "First"}, index=0)
        assert [m.citation.title if m.citation else None for m in datasource.get] == ["First", None, None]

    def test_nothing_is_cited_or_derived_from_before_there_is_a_data_source(self):
        datasource, empty = qd.DataSourceDefinition(), r"\[whyqd:definition-empty\]"
        with pytest.raises(ValueError, match=empty):
            datasource.get_citation()
        with pytest.raises(ValueError, match=empty):
            datasource.set_citation(citation={"author": "A. N. Author", "title": "Nothing"})
        with pytest.raises(ValueError, match=empty):
            qd.SchemaDefinition().derive_model(data=datasource.get)

    def test_a_workbook_saves_a_file_a_sheet(self, tmp_path):
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=DATA["MULTI"], mimetype=MIMETYPE)
        datasource.save(directory=tmp_path / "default")
        datasource.save(directory=tmp_path / "named", filename="chosen")
        sheets = ["Report1", "Report2", "Report3"]
        assert sorted(p.name for p in (tmp_path / "default").iterdir()) == [
            f"raw_multi_E06000044_014-{sheet}.data" for sheet in sheets
        ]
        assert sorted(p.name for p in (tmp_path / "named").iterdir()) == [f"chosen-{sheet}.data" for sheet in sheets]

    def test_multi(self):
        # Create
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=DATA["MULTI"], mimetype=MIMETYPE)
        assert isinstance(datasource.model, list)
        for i in range(len(datasource.model)):
            citation = {
                "author": "Gavin Chait",
                "month": "feb",
                "year": 2020 + i,
                "title": "Portsmouth City Council normalised database of commercial ratepayers",
                "url": "https://github.com/whythawk/whyqd/tree/master/tests/data",
            }
            datasource.set_citation(citation=citation, index=i)
        datasource.validate()

    def test_cthulhu(self):
        # Create
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=DATA["CTHULHU"], mimetype=MIMETYPE, dialect={"headerRowCount": 0})
        datasource.validate()

    def test_csv_verifies_by_its_bytes_else_its_cells(self, tmp_path):
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=DATA["CSV"], mimetype=CSVTYPE)
        assert datasource.get.get_checksum("table-1x") is None
        assert datasource.validate()
        # A trailing blank line changes the bytes, not a cell
        resaved = tmp_path / "resaved.csv"
        resaved.write_bytes(DATA["CSV"].read_bytes() + b"\n")
        datasource.get.path = str(resaved)
        with pytest.warns(UserWarning, match="saved again"):
            assert datasource.validate()
        changed = tmp_path / "changed.csv"
        changed.write_bytes(DATA["CSV"].read_bytes() + b"x\n")
        datasource.get.path = str(changed)
        with pytest.raises(ValueError, match="source-changed"):
            datasource.validate()

    def test_get_data_is_the_table_the_derive_read(self, tmp_path):
        source = tmp_path / "source.csv"
        source.write_bytes(DATA["CSV"].read_bytes())
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=source, mimetype=CSVTYPE)
        expected = DataSourceParser().get(source=datasource.get)
        # Gone, so the data can only be the derive's
        source.unlink()
        assert datasource.get_data().equals(expected)
        # A second derive replaces it
        other = tmp_path / "other.csv"
        other.write_text("Code\n1\n", encoding="utf-8")
        datasource.derive_model(source=other, mimetype=CSVTYPE)
        assert datasource.get_data()["Code"].to_list() == ["1"]

    def test_conforming_keeps_every_value_in_its_row(self):
        # Actions can leave rows out of key order; reading must keep every value in its row
        schema = qd.SchemaDefinition()
        schema.set(schema={"name": "coercion"})
        schema.fields.add_multi(terms=[{"name": "amount", "type": "number"}, {"name": "reliefs", "type": "list"}])
        df = pl.DataFrame(
            {"__row__": [7, 3], "amount": ["80.0", "88.5"], "reliefs": [["80.0", None], ["88.5", "12.0"]]}
        )
        df = ConformanceParser().destination(df=df, fields=schema.fields.get_all(), missing=[], policies={})
        assert df["__row__"].to_list() == [7, 3]
        assert df["amount"].to_list() == [80.0, 88.5]
        assert df["reliefs"].to_list() == [["80.0", None], ["88.5", "12.0"]]

    def test_a_column_takes_whyqds_types_only(self):
        with pytest.raises(ValueError):
            qd.models.ColumnModel(name="a", type="float64")
