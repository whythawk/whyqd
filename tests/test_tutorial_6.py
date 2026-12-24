# SPDX-License-Identifier: BSD-3-Clause
import json
from datetime import date
from pathlib import Path

import polars as pl
import pytest

import whyqd as qd

SOURCE_DATA = Path(__file__).resolve().parent / "data" / "synthetic-layouts" / "two-line-records.csv"
SCHEMA = {
    "name": "reliefs",
    "title": "Business rates reliefs",
    "fields": [
        {"name": "reference", "type": "string", "constraints": {"required": True}},
        {"name": "address", "type": "string"},
        {"name": "value", "type": "integer"},
        {"name": "start", "type": "date", "constraints": {"required": True}},
        {"name": "contact", "type": "string"},
    ],
}
ACTIONS = [
    "RENAME > 'reference' < ['Propref']",
    "RENAME > 'address' < ['Property Address']",
    "RENAME > 'value' < ['R/V']",
    "RENAME > 'start' < ['Start Date']",
    "RENAME > 'contact' < ['Contact']",
]


class TestTutorialDifficultFile:
    @pytest.fixture(scope="class")
    def output(self, tmp_path_factory):
        """A file whose every record, header included, runs over two lines. Demonstrates loading a difficult file: see
        how it read, find the setting that corrects it, declare it, and read it again."""
        DIRECTORY = tmp_path_factory.mktemp("library")
        # 1. As it reads with nothing declared: the last column's name becomes the first row
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=SOURCE_DATA, mimetype="csv")
        assert datasource.get_data()["Propref"][0] == "Contact"
        # 2. What would correct it, which nothing applies until it is declared
        (report,) = datasource.diagnose(source=SOURCE_DATA, mimetype="csv", propose=True)
        (proposal,) = report.proposals
        dialect = {proposal.setting: proposal.value, "trim": True}
        datasource.derive_model(source=SOURCE_DATA, mimetype="csv", dialect=dialect)
        # 3. What the cells hold, which only a person can say
        schema_source = qd.SchemaDefinition()
        schema_source.derive_model(data=datasource.get)
        schema_source.get.missingValues = ["N/A"]
        schema_source.fields.update(term={"name": "Start Date", "type": "date", "policy": {"format": "dd/MM/yyyy"}})
        # 4. The crosswalk and transform
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(schema_source=schema_source, schema_destination=qd.SchemaDefinition(source=SCHEMA))
        crosswalk.actions.add_multi(terms=ACTIONS)
        transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
        transform.process()
        transform.save(path=DIRECTORY / "reliefs.parquet")
        qd.TransformDefinition().validate(
            transform=DIRECTORY / "reliefs.transform",
            data_destination=DIRECTORY / "reliefs.parquet",
            mimetype_destination="parquet",
        )
        return DIRECTORY / "reliefs.parquet"

    def test_each_record_is_one_row(self, output):
        df = pl.read_parquet(output)
        assert len(df) == 6
        assert df.row(2, named=True) == {
            "reference": "NN04105100003115",
            "address": "At Station Road, Pangbourne, Reading, RG8 7AN",
            "value": 8600,
            "start": date(2024, 2, 5),
            "contact": "Parish Clerk",
        }
        # `N/A` means missing, as the source schema says, and `trim` leaves nothing of a space
        assert df["contact"].to_list() == [None, None, "Parish Clerk", None, None, "Landlord"]

    def test_deleting_the_second_lines_loses_the_contacts(self):
        """The tempting correction succeeds, with the right number of rows, and nothing reports what it lost."""
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=SOURCE_DATA, mimetype="csv")
        schema_source = qd.SchemaDefinition()
        schema_source.derive_model(data=datasource.get)
        schema_source.fields.update(term={"name": "Start Date", "type": "date", "policy": {"format": "dd/MM/yyyy"}})
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(schema_source=schema_source, schema_destination=qd.SchemaDefinition(source=SCHEMA))
        crosswalk.actions.add_multi(terms=["DELETE_ROWS < [0, 2, 4, 6, 8, 10, 12]", *ACTIONS[:-1]])
        transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
        transform.process()
        assert transform.data.shape == (6, 4) and "contact" not in transform.data.columns
        assert transform.diagnose().findings == []

    def test_at_a_shell(self, output, shell):
        shell.put(SOURCE_DATA, "reliefs.csv")
        shell.write("reliefs.json", [json.dumps(SCHEMA)])
        looked = shell("whyqd source diagnose reliefs.csv --propose --preview")
        assert "line 2: Contact" in looked and "Proposed: `--rows-per-record 5,1`" in looked
        shell("""
whyqd source derive reliefs.csv --rows-per-record 5,1 --trim both --output source.data
whyqd schema derive source.data
whyqd schema set source.schema --missing-value "N/A"
whyqd crosswalk new --source source.schema --destination reliefs.json --output reliefs.crosswalk
whyqd crosswalk add reliefs.crosswalk "RENAME > 'reference' < ['Propref']"
whyqd crosswalk add reliefs.crosswalk "RENAME > 'address' < ['Property Address']"
whyqd crosswalk add reliefs.crosswalk "RENAME > 'value' < ['R/V']"
whyqd crosswalk add reliefs.crosswalk "RENAME > 'start' < ['Start Date']"
whyqd crosswalk add reliefs.crosswalk "RENAME > 'contact' < ['Contact']"
""")
        # `05/02/2024` is February's or May's, so it halts until the source says which, at the line a person would look
        halted = shell("whyqd transform run reliefs.crosswalk source.data --output reliefs.parquet", code=1)
        assert "`start`" in halted and "first at line 3" in halted
        shell("""
whyqd schema field source.schema "Start Date" --type date --format dd/MM/yyyy
whyqd crosswalk set reliefs.crosswalk --source source.schema
whyqd transform run reliefs.crosswalk source.data --output reliefs.parquet
whyqd transform validate reliefs.transform
""")
        shell.same("reliefs.parquet", output)
