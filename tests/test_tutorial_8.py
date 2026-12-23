# SPDX-License-Identifier: BSD-3-Clause
import json
from pathlib import Path

import polars as pl
import pytest

import whyqd as qd
from whyqd.config.settings import settings

SOURCE_DIRECTORY = Path(__file__).resolve().parent / "data" / "term-lists"
COUNTRIES = SOURCE_DIRECTORY / "countries-20261209.rdf"
WORLD_BANK = SOURCE_DIRECTORY / "world-bank-countries.json"
SCHEME = "http://publications.europa.eu/resource/authority/country"
# As the report spells them: two as the World Bank does, two that it spells otherwise, and one that has since divided
REPORT = "Country,HDI rank\nTurkey,84\nCuba,51\nViet Nam,105\nSwaziland,141\nSudan,147\n"
BY_HAND = [
    {"subjectLabel": "Viet Nam", "objectId": f"{SCHEME}/VNM"},
    {"subjectLabel": "Swaziland", "objectId": f"{SCHEME}/SWZ", "reason": {"comment": "Eswatini's name until 2018."}},
]
DIVIDED = "Includes what became South Sudan in 2011."
SCHEMA = {
    "name": "report",
    "fields": [
        {"name": "country_name", "type": "string", "constraints": {"required": True}},
        {"name": "country_code", "type": "string"},
        {"name": "hdi_rank", "type": "integer"},
    ],
}
ACTIONS = ["RENAME > 'country_name' < ['Country']", "RENAME > 'hdi_rank' < ['HDI rank']"]
CATEGORISE = "CATEGORISE > 'country_code' < 'Country'"


class TestTutorialCountries:
    @pytest.fixture(scope="class")
    def output(self, tmp_path_factory):
        """Countries as one source spells them, mapped to the EU's list by the mappings of another. Demonstrates a
        correspondence used again: mappings proposed, one of them corrected, the rest reviewed, and each code written."""
        DIRECTORY = tmp_path_factory.mktemp("library")
        (DIRECTORY / "report.csv").write_text(REPORT, encoding="utf-8")
        countries = qd.TermListDefinition()
        countries.derive_model(source=COUNTRIES, notation="ISO_3166_1_ALPHA_3")
        world_bank = qd.CorrespondenceDefinition(
            source={"name": "world_bank", "release": "1", "object": countries.reference(), "mappings": []}
        )
        world_bank.add(mappings=json.loads(WORLD_BANK.read_text(encoding="utf-8")))
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=DIRECTORY / "report.csv", mimetype="csv")
        schema_source = qd.SchemaDefinition()
        schema_source.derive_model(data=datasource.get)
        schema_source.fields.set_categories(name="Country", terms=datasource.get_data())
        report = qd.CorrespondenceDefinition()
        (unmatched,) = report.propose_model(
            correspondence=world_bank,
            source_terms=schema_source.fields.source_terms(name="Country", terms=datasource.get_data()),
            release="1",
            source="world_bank.correspondence",
        )
        assert unmatched.code == "term-unmatched" and "`Viet Nam` and `Swaziland`" in unmatched.message
        report.add(mappings=BY_HAND)
        # Spelt as the list spells it, and not the same place, so what was proposed for it is replaced
        report.add(
            mappings=[{"subjectLabel": "Sudan", "objectId": "sssom:NoTermFound", "reason": {"comment": DIVIDED}}]
        )
        report.review(release="1")
        name, code, rank = SCHEMA["fields"]
        cited = code | {"termList": countries.reference().model_dump(exclude_none=True), "termValue": "code"}
        destination = qd.SchemaDefinition(source=SCHEMA | {"fields": [name, cited, rank]}, term_lists=[countries])
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(schema_source=schema_source, schema_destination=destination, correspondences=[report])
        crosswalk.actions.add_multi(
            terms=[*ACTIONS, {"script": CATEGORISE, "correspondence": report.reference(source="report.correspondence")}]
        )
        transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
        transform.process()
        transform.save(path=DIRECTORY / "countries.parquet")
        return DIRECTORY / "countries.parquet"

    def test_each_country_has_its_code_but_the_one_that_divided(self, output):
        countries = pl.read_parquet(output)
        assert countries.select("country_name", "country_code").rows() == [
            ("Turkey", "TUR"),
            ("Cuba", "CUB"),
            ("Viet Nam", "VNM"),
            ("Swaziland", "SWZ"),
            ("Sudan", None),
        ]

    def test_at_a_shell(self, output, shell, monkeypatch):
        # `WHYQD_STORE=held`, as the person sets it before they start
        monkeypatch.setattr(settings, "WHYQD_STORE", "held")
        shell.put(COUNTRIES, "countries.rdf")
        shell.put(WORLD_BANK, "world_bank.json")
        shell.put(output.parent / "report.csv", "report.csv")
        shell.write("names.json", [json.dumps(BY_HAND)])
        shell.write("countries.json", [json.dumps(SCHEMA)])
        shell.write("actions.txt", ACTIONS)
        assert "whyqd:term-list-codes" in shell("whyqd termlist derive countries.rdf", code=1)
        shell(f"""
whyqd termlist derive countries.rdf --notation ISO_3166_1_ALPHA_3
whyqd termlist store countries.termlist
whyqd correspondence new --term-list countries.termlist --release 1 --output world_bank.correspondence
whyqd correspondence add world_bank.correspondence --mappings world_bank.json --release 1
whyqd source derive report.csv
whyqd schema derive report.data
whyqd schema field report.schema Country --categories-from report.data
whyqd correspondence propose world_bank.correspondence --data report.data --column Country --release 1 --output report.correspondence
whyqd correspondence add report.correspondence --mappings names.json --release 1
whyqd correspondence add report.correspondence --source-term Sudan --no-term --reason "{DIVIDED}" --release 1
whyqd correspondence review report.correspondence --all --release 1
whyqd correspondence store report.correspondence
whyqd schema field countries.json country_code --term-list countries.termlist --term-value code
whyqd crosswalk new --source report.schema --destination countries.json --output countries.crosswalk
whyqd crosswalk add countries.crosswalk --file actions.txt
whyqd crosswalk add countries.crosswalk "{CATEGORISE}" --correspondence report.correspondence
whyqd transform run countries.crosswalk report.data --output countries.parquet
whyqd transform validate countries.transform
""")
        shell.same("countries.parquet", output)
