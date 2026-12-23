# SPDX-License-Identifier: BSD-3-Clause
from pathlib import Path

import polars as pl
import pytest

import whyqd as qd

SOURCE_DIRECTORY = Path(__file__).resolve().parent / "data"
SOURCE_DATA = SOURCE_DIRECTORY / "HDR-2007-2008-Table-03.xlsx"
MIMETYPE = "xlsx"


class TestTutorialCthulhu:
    @pytest.fixture(scope="class")
    def flow(self, tmp_path_factory):
        """World Bank Human Development Report 2007 - 2008 in Cthulhu format. Demonstrate define a schema,
        create a method, import data, perform actions and generate a schema-compliant output.
        Copies at: https://github.com/whythawk/data-wrangling-and-validation/tree/master/data/lesson-spreadsheet"""
        DIRECTORY = tmp_path_factory.mktemp("library")
        ##################################### FIRST CROSSWALK #####################################
        # 1. Import a data source and derive a source schema
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=SOURCE_DATA, mimetype=MIMETYPE, dialect={"headerRowCount": 0})
        schema_source = qd.SchemaDefinition()
        schema_source.derive_model(data=datasource.get)
        # 2. Create a convenience schema
        NEW_COLUMNS = [
            "HDI rank",
            "Country",
            "Human poverty index (HPI-1) - Rank",
            "Reference 1",
            "Human poverty index (HPI-1) - Value (%)",
            "Probability at birth of not surviving to age 40 (% of cohort);;2000-05",
            "Reference 2",
            "Adult illiteracy rate (% aged 15 and older);;1995-2005",
            "Reference 3",
            "Population not using an improved water source (%);;2004",
            "Reference 4",
            "Children under weight for age (% under age 5);;1996-2005",
            "Reference 5",
            "Population below income poverty line (%) - $1 a day;;1990-2005",
            "Reference 6",
            "Population below income poverty line (%) - $2 a day;;1990-2005",
            "Reference 7",
            "Population below income poverty line (%) - National poverty line;;1990-2004",
            "Reference 8",
            "HPI-1 rank minus income poverty rank",
            "HDI Category",
        ]
        schema: qd.models.SchemaModel = {
            "name": "human-development-report-interim",
            "title": "UN Human Development Report 2007 - 2008",
            "description": """
                In 1990 the first Human Development Report introduced a new approach for
                advancing human wellbeing. Human development – or the human development approach - is about
                expanding the richness of human life, rather than simply the richness of the economy in which
                human beings live. It is an approach that is focused on people and their opportunities and choices.""",
        }
        fields: list[qd.models.FieldModel] = [{"name": c, "type": "string"} for c in NEW_COLUMNS]
        schema_interim = qd.SchemaDefinition()
        schema_interim.set(schema=schema)
        schema_interim.fields.add_multi(terms=fields)
        schema_interim.save(path=DIRECTORY / "interim.json")
        # 3. Define a Crosswalk
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(schema_source=schema_source, schema_destination=schema_interim)
        # Create the crosswalk
        schema_scripts = [
            f"DELETE_ROWS < {list(range(15)) + list(range(144, datasource.get.index))}",
            "PIVOT_CATEGORIES > 'HDI Category' < 'column_0'::[15, 45, 121]",
        ]
        indices = [0, 1, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21]
        for i, j in enumerate(indices):
            source_field = schema_source.fields.get_all()[j]
            interim_field = schema_interim.fields.get_all()[i]
            schema_scripts.append(f"RENAME > '{interim_field.name}' < ['{source_field.name}']")
        crosswalk.actions.add_multi(terms=schema_scripts)
        renames = schema_scripts[2:]
        # 4. Transform an interim data source
        transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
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
        interim = DESTINATION_DATA
        ##################################### SECOND CROSSWALK #####################################
        # 6. Create a destination schema
        schema: qd.models.SchemaModel = {
            "name": "human-development-report",
            "title": "UN Human Development Report 2007 - 2008",
            "description": """
                In 1990 the first Human Development Report introduced a new approach for
                advancing human wellbeing. Human development – or the human development approach - is about
                expanding the richness of human life, rather than simply the richness of the economy in which
                human beings live. It is an approach that is focused on people and their opportunities and choices.""",
        }
        fields: list[qd.models.FieldModel] = [
            {
                "name": "country_name",
                "type": "string",
                "description": "The country's name, as the report spells it.",
                "constraints": {"required": True},
            },
            {
                "name": "hdi_category",
                "type": "string",
                "description": "The report's category for the country, by its human development index.",
                "constraints": {"required": True},
            },
            {
                "name": "indicator_name",
                "type": "string",
                "description": "What was measured, and its unit.",
                "constraints": {"required": True},
            },
            {
                "name": "year",
                "type": "string",
                "description": "The year or period of the data, if the report states one.",
            },
            {
                "name": "publication_year",
                "type": "year",
                "description": "The year the report was published, and not the year of the data.",
                "constraints": {"required": True},
            },
            {
                "name": "values",
                "type": "number",
                "description": "The indicator's value. Empty if there are no data, or if the report has only <2.",
            },
            {
                "name": "reference",
                "type": "string",
                "description": "The report's footnotes for the country, across all of its indicators.",
            },
        ]
        schema_destination = qd.SchemaDefinition()
        schema_destination.set(schema=schema)
        schema_destination.fields.add_multi(terms=fields)
        schema_destination.save(path=DIRECTORY / "report.json")
        # What the source holds beside its numbers, which mean nothing as a value here
        schema_destination.get.missingValues = ["..", "<2"]
        # 7. Define a Crosswalk
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(schema_source=schema_interim, schema_destination=schema_destination)
        # Create the crosswalk
        reference_columns = [c.name for c in schema_interim.fields.get_all() if c.name.startswith("Reference")]
        schema_scripts = [
            f"UNITE > 'reference' < {reference_columns}",
            "RENAME > 'country_name' < ['Country']",
            "RENAME > 'hdi_category' < ['HDI Category']",
            "NEW > 'publication_year' < ['2007']",
            "PIVOT_LONGER > ['indicator_name', 'values'] < ['HDI rank', 'Human poverty index (HPI-1) - Rank', 'Human poverty index (HPI-1) - Value (%)', 'Probability at birth of not surviving to age 40 (% of cohort);;2000-05', 'Adult illiteracy rate (% aged 15 and older);;1995-2005', 'Population not using an improved water source (%);;2004', 'Children under weight for age (% under age 5);;1996-2005', 'Population below income poverty line (%) - $1 a day;;1990-2005', 'Population below income poverty line (%) - $2 a day;;1990-2005', 'Population below income poverty line (%) - National poverty line;;1990-2004', 'HPI-1 rank minus income poverty rank']",
            "SEPARATE > ['indicator_name', 'year'] < ';;'::['indicator_name']",
            "DEBLANK",
            "DEDUPE",
        ]
        crosswalk.actions.add_multi(terms=schema_scripts)
        # 8. Transform an interim data source
        transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=transform.get.dataDestination)
        transform.process()
        transform.save(directory=DIRECTORY)
        # 9. Validate a data source
        DESTINATION_DATA = DIRECTORY / transform.model.dataDestination.name
        DESTINATION_MIMETYPE = "parquet"
        TRANSFORM = DIRECTORY / f"{transform.model.name}.transform"
        valiform = qd.TransformDefinition()
        valiform.validate(
            transform=TRANSFORM, data_destination=DESTINATION_DATA, mimetype_destination=DESTINATION_MIMETYPE
        )
        return {"interim": interim, "report": DESTINATION_DATA, "renames": renames, "actions": schema_scripts}

    def test_tutorial_cthulhu(self, flow):
        # The sheet's rows, without the 52 deleted and the three headings made categories
        assert len(pl.read_parquet(flow["interim"])) == 181 - 52 - 3
        report = pl.read_parquet(flow["report"])
        assert len(report) == 126 * 11
        rank = report.filter(indicator_name="Human poverty index (HPI-1) - Rank")
        # As the sheet's own notes count them
        assert rank["values"].count() == 108
        # The sheet states no year for a rank, and a period for the probability
        sierra_leone = report.filter(country_name="Sierra Leone")
        assert sierra_leone["hdi_category"].unique().to_list() == ["LOW HUMAN DEVELOPMENT"]
        assert sierra_leone.select("year", "values").rows()[1:4:2] == [(None, 102), ("2000-05", 45.6)]
        assert sierra_leone["publication_year"].dt.year().unique().to_list() == [2007]

    def test_at_a_shell(self, flow, shell):
        shell.put(SOURCE_DATA, "hdr.xlsx")
        for schema in ("interim.json", "report.json"):
            shell.put(flow["report"].parent / schema, schema)
        # Two names hold `$1` and `$2`, which a shell changes and a file does not
        shell.write("renames.txt", ["# The columns, in the order they come", *flow["renames"]])
        shell.write("actions.txt", flow["actions"])
        shell("""
whyqd source derive hdr.xlsx --header-row-count 0
whyqd schema derive hdr.data
whyqd crosswalk new --source hdr.schema --destination interim.json --output interim.crosswalk
whyqd crosswalk add interim.crosswalk "DELETE_ROWS" --rows 1:15,145:181 --data hdr.data
whyqd crosswalk add interim.crosswalk "PIVOT_CATEGORIES > 'HDI Category' < 'column_0'" --rows 16,46,122 --data hdr.data
whyqd crosswalk add interim.crosswalk --file renames.txt
whyqd transform run interim.crosswalk hdr.data --output interim.parquet
whyqd transform validate interim.transform
""")
        shell.same("interim.parquet", flow["interim"])
        shell("""
whyqd source derive interim.parquet
whyqd schema derive interim.data
whyqd schema set report.json --missing-value ".." --missing-value "<2"
whyqd crosswalk new --source interim.schema --destination report.json --output report.crosswalk
whyqd crosswalk add report.crosswalk --file actions.txt
whyqd transform run report.crosswalk interim.data --output report.parquet
whyqd transform validate report.transform
""")
        shell.same("report.parquet", flow["report"])
