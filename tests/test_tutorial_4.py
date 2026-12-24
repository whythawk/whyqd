# SPDX-License-Identifier: BSD-3-Clause
from pathlib import Path

import pytest

import whyqd as qd

SOURCE_DIRECTORY = Path(__file__).resolve().parent / "data"
SOURCE_DATA = SOURCE_DIRECTORY / "raw-e07000066-tutorial-4.xlsx"
MIMETYPE = "xlsx"
DESTINATION_MIMETYPE = "csv"
SCHEMA_NAME = "test_schema.json"
SCHEMA_DESTINATION = SOURCE_DIRECTORY / SCHEMA_NAME
CATEGORY_FIELDS = ["MandRlfCd", "DiscRlfCd", "AddRlfCd", "SBRFlag", "ChgType"]
SCRIPTS = [
    "NEW > 'la_code' < ['E07000066']",
    "RENAME > 'ba_ref' < ['PlaceRef']",
    "RENAME > 'occupant_name' < ['FOIName']",
    "RENAME > 'occupation_state_date' < ['LiabStart']",
    "UNITE > 'postcode' < ', '::['PropAddress1','PropAddress2','PropAddress3','PropAddress4','PropAddress5','PropPostCode']",
    "CATEGORISE > 'occupation_state_reliefs'::'exempt' < 'MandRlfCd'::['CASC','EDUC80','MAND80','PCON','POSTO2']",
    "CATEGORISE > 'occupation_state_reliefs'::'discretionary' < 'DiscRlfCd'::['DIS100','DISC10','DISC15','DISC30','DISC40','DISC50','DISCXX','POSTOF']",
    "CATEGORISE > 'occupation_state_reliefs'::'retail' < 'AddRlfCd'::['RETDS3']",
    "CATEGORISE > 'occupation_state_reliefs'::'small_business' < 'SBRFlag'::['yes']",
    "CATEGORISE > 'occupation_state'::False < 'ChgType'::['V']",
    "COLLATE > 'prop_ba_rates' < ['MandRlf', 'DiscRlf', 'AdditionalRlf', ~]",
]


class TestTutorialVariations:
    @pytest.fixture(scope="class")
    def transformed(self, tmp_path_factory):
        """Basildon ratepayer data consist of dates in US format, and numbers as currency strings.

        Demonstrating create method, date and number coersions, array collations, and explode."""
        DIRECTORY = tmp_path_factory.mktemp("library")
        # 1. Import a data source and derive a source schema
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=SOURCE_DATA, mimetype=MIMETYPE)
        schema_source = qd.SchemaDefinition()
        schema_source.derive_model(data=datasource.get)
        for field in schema_source.fields.get_all():
            if field.name in ["LiabStart"]:
                field.dtype = "date"
                field.policy = {
                    "format": "M/d/yy",
                    # Excel exchanged the day and month of each date it stored
                    "rules": {"yearStart": 1950, "cellFormats": {"d": "yyyy-dd-MM"}},
                }
            if field.name in ["MandRlf", "DiscRlf", "AdditionalRlf"]:
                field.dtype = "number"
                field.policy = {"format": {"groupChar": ","}, "rules": {"currency": ["£"]}}
        for cat_field in CATEGORY_FIELDS:
            if cat_field in datasource.get_data().columns:
                schema_source.fields.set_categories(name=cat_field, terms=datasource.get_data())
        # 2. Import and modify a destination schema
        schema_destination = qd.SchemaDefinition()
        schema_destination.set(schema=SCHEMA_DESTINATION)
        for field in schema_destination.fields.get_all():
            if field.name in ["occupation_state_reliefs", "prop_ba_rates"]:
                field.dtype = "list"
        # 3. Define a Crosswalk
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(schema_source=schema_source, schema_destination=schema_destination)
        crosswalk.actions.add_multi(terms=SCRIPTS)
        crosswalk.save(directory=DIRECTORY)
        # 4. Transform a data source
        transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
        transform.process()
        transform.save(directory=DIRECTORY, mimetype=DESTINATION_MIMETYPE)
        # 5. Validate a data source
        DESTINATION_DATA = DIRECTORY / transform.model.dataDestination.name
        TRANSFORM = DIRECTORY / f"{transform.model.name}.transform"
        valiform = qd.TransformDefinition()
        valiform.validate(
            transform=TRANSFORM, data_destination=DESTINATION_DATA, mimetype_destination=DESTINATION_MIMETYPE
        )
        return transform.data, DESTINATION_DATA

    def test_tutorial_basildon_rates_data_variations(self, transformed):
        # 6. Explode the array data columns
        df, _ = transformed
        for column in ["occupation_state_reliefs", "prop_ba_rates"]:
            assert all(isinstance(x, list) and len(x) == 4 for x in df[column].to_list()), column
        # The rating year starts on 1 April, and so do more accounts than on any other day
        assert df["occupation_state_date"].dt.strftime("%d %m").value_counts(sort=True).row(0) == ("01 04", 1143)
        df = df.explode(["occupation_state_reliefs", "prop_ba_rates"]).drop_nulls("occupation_state_reliefs")
        # The source has no amount for a small business relief
        assert (len(df), df["prop_ba_rates"].count()) == (1127 + 1980, 1127)

    def test_at_a_shell(self, transformed, shell):
        shell.put(SOURCE_DATA, "basildon.xlsx")
        shell.put(SCHEMA_DESTINATION, "occupation.json")
        shell.write("actions.txt", SCRIPTS)
        shell("""
whyqd source derive basildon.xlsx
whyqd schema derive basildon.data
""")
        for field in CATEGORY_FIELDS:
            shell(f"whyqd schema field basildon.schema {field} --categories-from basildon.data")
        shell("""
whyqd schema field occupation.json occupation_state_reliefs --type list
whyqd schema field occupation.json prop_ba_rates --type list
whyqd crosswalk new --source basildon.schema --destination occupation.json --output basildon.crosswalk
whyqd crosswalk add basildon.crosswalk --file actions.txt
""")
        # Nothing yet says how the dates are written, so it halts, naming the field and the first row
        halted = shell("whyqd transform run basildon.crosswalk basildon.data --output basildon.csv", code=1)
        assert "`occupation_state_date`" in halted and "first at row 5" in halted
        dates = "whyqd schema field basildon.schema LiabStart --type date --format M/d/yy --year-start 1950"
        shell(dates)
        for field in ("MandRlf", "DiscRlf", "AdditionalRlf"):
            shell(f"whyqd schema field basildon.schema {field} --type number --group-char , --currency-mark £")
        # Every date is now valid, and those Excel stored are swapped
        shell("whyqd crosswalk set basildon.crosswalk --source basildon.schema")
        proposed = shell("whyqd transform diagnose basildon.crosswalk basildon.data --propose")
        assert "[whyqd:dates-swapped]" in proposed and "--cell-format yyyy-dd-MM" in proposed
        shell(f"{dates} --cell-format yyyy-dd-MM")
        shell("""
whyqd crosswalk set basildon.crosswalk --source basildon.schema
whyqd crosswalk validate basildon.crosswalk --data basildon.data
whyqd transform run basildon.crosswalk basildon.data --output basildon.csv
whyqd transform validate basildon.transform
""")
        shell.same("basildon.csv", transformed[1])
