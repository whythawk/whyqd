# SPDX-License-Identifier: BSD-3-Clause
from pathlib import Path

import polars as pl
import pytest

import whyqd as qd

SOURCE_DIRECTORY = Path(__file__).resolve().parent / "data"
SOURCE_DATA = SOURCE_DIRECTORY / "working_test_world_bank_data.xlsx"
MIMETYPE = "xlsx"


class TestTutorialPopulation:
    @pytest.fixture(scope="class")
    def output(self, tmp_path_factory):
        """World Bank urban population time-series, in wide format. Demonstrate define a schema,
        create a method, import data, perform actions and generate a schema-compliant output.
        From https://databank.worldbank.org/reports.aspx?source=2&type=metadata&series=SP.URB.TOTL"""
        DIRECTORY = tmp_path_factory.mktemp("library")
        # 1. Import a data source and derive a source schema
        datasource = qd.DataSourceDefinition()
        # There are three sheets:
        # - Data, its header below three rows of title, which the read leaves out of the table
        # - Metadata - Countries
        # - Metadata - Indicators
        # We're only going to use the first
        datasource.derive_model(source=SOURCE_DATA, mimetype=MIMETYPE, dialect=[{"skipRows": 3}, {}, {}])
        schema_source = qd.SchemaDefinition()
        schema_source.derive_model(data=datasource.get[0])
        # 2. Create a destination schema
        schema: qd.models.SchemaModel = {
            "name": "urban_population",
            "title": "Urban population",
            "description": "Urban population refers to people living in urban areas as defined by national statistical offices. It is calculated using World Bank population estimates and urban ratios from the United Nations World Urbanization Prospects. Aggregation of urban and rural population may not add up to total population because of different country coverages.",
        }
        fields: list[qd.models.FieldModel] = [
            {
                "name": "indicator_code",
                "title": "Indicator Code",
                "type": "string",
                "description": "World Bank code reference for Indicator Name.",
                "constraints": {"required": True},
            },
            {
                "name": "country_name",
                "title": "Country Name",
                "type": "string",
                "description": "Official country names.",
                "constraints": {"required": True},
            },
            {
                "name": "country_code",
                "title": "Country Code",
                "type": "string",
                "description": "UN ISO 3-letter country code.",
                "constraints": {"required": True},
            },
            {
                "name": "indicator_name",
                "title": "Indicator Name",
                "type": "string",
                "description": "Indicator described in the data series.",
                "constraints": {"required": True},
            },
            {
                "name": "year",
                "title": "Year",
                "type": "year",
                "description": "Year of release.",
                "constraints": {"required": True},
            },
            {
                "name": "values",
                "title": "Values",
                "type": "number",
                "description": "Value for the Year and Indicator Name. Empty where a country reported none.",
            },
        ]
        schema_destination = qd.SchemaDefinition()
        schema_destination.set(schema=schema)
        schema_destination.fields.add_multi(terms=fields)
        schema_destination.save(path=DIRECTORY / "urban_population.json")
        # 3. Define a Crosswalk
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(schema_source=schema_source, schema_destination=schema_destination)
        # Create the crosswalk
        schema_scripts = [
            "DEBLANK",
            "DEDUPE",
            f"PIVOT_LONGER > ['year', 'values'] < {[c.name for c in datasource.model[0].columns][4:]}",
            "RENAME > 'indicator_code' < ['Indicator Code']",
            "RENAME > 'indicator_name' < ['Indicator Name']",
            "RENAME > 'country_code' < ['Country Code']",
            "RENAME > 'country_name' < ['Country Name']",
        ]
        crosswalk.actions.add_multi(terms=schema_scripts)
        # 4. Transform a data source
        transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get[0])
        transform.process()
        transform.save(directory=DIRECTORY)
        # 5. Validate a data source
        DESTINATION_DATA = DIRECTORY / transform.model.dataDestination.name
        DESTINATION_MIMETYPE = "parquet"
        TRANSFORM = DIRECTORY / f"{transform.model.name}.transform"
        valiform = qd.TransformDefinition()
        valiform.validate(
            transform=TRANSFORM, data_destination=DESTINATION_DATA, mimetype_destination=DESTINATION_MIMETYPE
        )
        return DESTINATION_DATA

    def test_tutorial_urban_population(self, output):
        df = pl.read_parquet(output)
        assert df.columns == ["indicator_code", "country_name", "country_code", "indicator_name", "year", "values"]
        # 264 countries, 60 years
        assert len(df) == 264 * 60

    def test_at_a_shell(self, output, shell):
        shell.put(SOURCE_DATA, "world_bank.xlsx")
        shell.put(output.parent / "urban_population.json", "urban_population.json")
        shell("""
whyqd source derive world_bank.xlsx --sheet Data --skip-rows 3 --output urban.data
whyqd schema derive urban.data
whyqd crosswalk new --source urban.schema --destination urban_population.json --output urban.crosswalk
whyqd crosswalk add urban.crosswalk "DEBLANK"
whyqd crosswalk add urban.crosswalk "DEDUPE"
whyqd crosswalk add urban.crosswalk "PIVOT_LONGER > ['year', 'values']" --columns E:BL --data urban.data
whyqd crosswalk add urban.crosswalk "RENAME > 'indicator_code' < ['Indicator Code']"
whyqd crosswalk add urban.crosswalk "RENAME > 'indicator_name' < ['Indicator Name']"
whyqd crosswalk add urban.crosswalk "RENAME > 'country_code' < ['Country Code']"
whyqd crosswalk add urban.crosswalk "RENAME > 'country_name' < ['Country Name']"
whyqd crosswalk validate urban.crosswalk --data urban.data
whyqd transform run urban.crosswalk urban.data --output urban.parquet
whyqd transform validate urban.transform
""")
        shell.same("urban.parquet", output)
