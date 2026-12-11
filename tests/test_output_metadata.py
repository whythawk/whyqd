# SPDX-License-Identifier: BSD-3-Clause
"""A CSV output's CSV on the Web metadata: written beside it and only beside a CSV, read as RDF with CSV on the Web's
context held in `tests/data/csvw/context.jsonld` (https://www.w3.org/ns/csvw.jsonld) and never fetched, and each list
cell read back by its rules for parsing a cell (https://www.w3.org/TR/tabular-data-model/#parsing-cells)."""

import csv
import datetime
import decimal
import json
import warnings
from pathlib import Path

import polars as pl
import pytest

import whyqd as qd
from whyqd.config.settings import settings
from whyqd.dtypes import MimeType
from whyqd.parsers.provenance import ProvenanceParser
from whyqd.sources.datasource import DataSourceParser
from tests.test_term_list_fields import FORMATS, by_label, crosswalk, data_source, imported

rdflib = pytest.importorskip("rdflib")

CSVW = json.loads((Path(__file__).resolve().parent / "data" / "csvw" / "context.jsonld").read_text(encoding="utf-8"))
CSVW_NS = rdflib.Namespace("http://www.w3.org/ns/csvw#")
READER = DataSourceParser()

LISTS = {
    "two items": ["a", "b"],
    "a missing item between": ["a", None, "b"],
    "an empty list": [],
    "a missing list": None,
    "one missing item": [None],
}
# What a CSV on the Web reader recovers of each, as `set` writes them
RECOVERED = {
    "two items": True,
    "a missing item between": True,
    "an empty list": True,
    "a missing list": False,
    "one missing item": False,
}


def read(metadata: dict, location: Path):
    """The metadata's graph, CSV on the Web's context held, its relative URLs resolved against where it was written."""
    document = metadata | {"@context": CSVW["@context"]}
    return rdflib.Graph().parse(data=json.dumps(document), format="json-ld", base=location.as_uri())


def csvw_cell(text: str) -> list | None:
    """A cell of a string column with a separator, by CSV on the Web's steps, its `null` and `default` the empty string."""
    if text == "":
        return []
    return [item or None for item in text.split(DataSourceParser.SEPARATOR)]


@pytest.fixture(scope="module")
def saved(tmp_path_factory) -> tuple[qd.TransformDefinition, Path]:
    lists = {"so": imported("so-2026-08-07.owl"), "formats": imported("edam-live.owl", roots=FORMATS)}
    transform = qd.TransformDefinition(
        crosswalk=crosswalk(lists, by_label("label", "track_feature", "feature")), data_source=data_source()
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        transform.process()
    directory = tmp_path_factory.mktemp("metadata")
    transform.save(directory=directory, mimetype="csv")
    return transform, directory


class TestSaved:
    def test_beside_the_csv(self, saved):
        transform, directory = saved
        output = Path(transform.model.dataDestination.path)
        assert (directory / f"{output.name}{DataSourceParser.METADATA_SUFFIX}").exists()

    def test_names_the_csv_the_run_and_the_record(self, saved):
        transform, directory = saved
        output = Path(transform.model.dataDestination.path)
        location = directory / f"{output.name}{DataSourceParser.METADATA_SUFFIX}"
        g = read(json.loads(location.read_text(encoding=settings.FILE_ENCODING)), location)
        table = next(g.subjects(CSVW_NS.url, None))
        # CSV on the Web's context types `url` as a literal `xsd:anyURI`, which its own processor resolves
        assert str(g.value(table, CSVW_NS.url)) == output.name
        assert str(g.value(table, rdflib.PROV.wasGeneratedBy)) == f"{ProvenanceParser.URN}{transform.model.uuid}"
        record = rdflib.URIRef((directory / transform.filename()).resolve().as_uri())
        assert (table, rdflib.PROV.has_provenance, record) in g

    def test_the_record_and_output_unchanged(self, saved):
        transform, _ = saved
        assert DataSourceParser.METADATA_SUFFIX not in transform.get_json()

    @pytest.mark.parametrize("mimetype", ["parquet", "feather", "xlsx"])
    def test_none_for_another_format(self, saved, mimetype, tmp_path):
        transform, _ = saved
        transform.save(directory=tmp_path, mimetype=mimetype)
        assert list(tmp_path.glob(f"*{DataSourceParser.METADATA_SUFFIX}")) == []


class TestColumns:
    def test_each_datatype_as_the_frame_holds_it(self, tmp_path):
        frame = pl.DataFrame(
            {
                "text": ["a"],
                "count": [1],
                "rate": [0.5],
                "exact": [decimal.Decimal("1.25")],
                "flag": [True],
                "day": [datetime.date(2024, 4, 1)],
                "moment": [datetime.datetime(2024, 4, 1, 10)],
                "clock": [datetime.time(10)],
                "length": [datetime.timedelta(minutes=25)],
                "counts": [[1, 2]],
            }
        )
        metadata = READER.metadata(df=frame, source=tmp_path / "out.csv", activity="urn:uuid:x", record="r")
        datatypes = {column["titles"]: column["datatype"] for column in metadata["tableSchema"]["columns"]}
        assert datatypes == {
            "text": "string",
            "count": "integer",
            "rate": "number",
            "exact": "decimal",
            "flag": "boolean",
            "day": "date",
            "moment": "datetime",
            "clock": "time",
            "length": "duration",
            "counts": "integer",
        }

    def test_a_writer_column_described_as_text(self, tmp_path):
        frame = pl.DataFrame({"postcode": [[1, 2]]})
        writers = {"postcode": lambda series: series.cast(pl.List(pl.String)).list.join(" ")}
        metadata = READER.metadata(
            df=frame, source=tmp_path / "out.csv", activity="urn:uuid:x", record="r", writers=writers
        )
        assert metadata["tableSchema"]["columns"] == [{"name": "postcode", "titles": "postcode", "datatype": "string"}]

    @pytest.mark.parametrize(
        "name, written",
        [("rate", "rate"), ("rate payer", "rate%20payer"), ("_x", "%5Fx"), ("a-b.c", "a%2Db%2Ec"), ("é", "%C3%A9")],
    )
    def test_a_name_as_a_uri_template_variable(self, name, written):
        assert READER.column_name(name) == written


class TestLists:
    @pytest.fixture(scope="class")
    def written(self, tmp_path_factory) -> tuple[dict, dict[str, str]]:
        frame = pl.DataFrame(
            {"case": list(LISTS), "reliefs": list(LISTS.values())},
            schema={"case": pl.String, "reliefs": pl.List(pl.String)},
        )
        path = READER.set(df=frame, source=tmp_path_factory.mktemp("lists") / "out.csv", mimetype=MimeType.CSV)
        metadata = READER.metadata(df=frame, source=path, activity="urn:uuid:x", record="r")
        with path.open(newline="", encoding=settings.FILE_ENCODING) as f:
            cells = {row["case"]: row["reliefs"] for row in csv.DictReader(f)}
        return metadata, cells

    def test_separated_and_ordered(self, written):
        metadata, _ = written
        column = metadata["tableSchema"]["columns"][1]
        assert column["separator"] == DataSourceParser.SEPARATOR and column["ordered"] is True

    @pytest.mark.parametrize("case", list(LISTS))
    def test_what_a_reader_recovers(self, written, case):
        _, cells = written
        assert (csvw_cell(cells[case]) == LISTS[case]) is RECOVERED[case]
