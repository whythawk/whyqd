# SPDX-License-Identifier: BSD-3-Clause
from pathlib import Path

import polars as pl
import pytest

import whyqd as qd

SOURCE_DIRECTORY = Path(__file__).resolve().parent / "data"
SOURCE_DATA = SOURCE_DIRECTORY / "tutorial-5-metadata-49-diatom-protein-coding-gene-annotations.xlsx"
SCHEMA_DESTINATION = SOURCE_DIRECTORY / "tutorial-5-fairtracks-convenience-schema.SCHEMA"
MIMETYPE = "xlsx"
# The sheets the standard has a place for, each with its crosswalk
CROSSWALK_SCRIPTS = {
    "Input_data_accession_numbers": [
        "SELECT > 'local_id' < ['Species name']",
        "SELECT > 'track_assembly_id' < ['Genome assembly accession number']",
        "NEW > 'track_feature' < ['http://purl.obolibrary.org/obo/SO_0000704']",
        "COLLATE > 'experiment_evidence_global_id' < ['RNAseq Libraries used for annotation','Legacy genome assembly accession number or protein source (protein sequence source used for annotation)','OrthoDB Proteins']",
        "COLLATE > 'experiment_annotation_method_name' < ['Annotation method']",
        "COLLATE > 'study_publication' < ['Data Zenodo DOI','Publication with Methods Descripton']",
        "SELECT > 'track_file_url' < ['Data File on Zenodo']",
        "SELECT > 'track_file_name' < ['Data File on Zenodo']",
        "NEW > 'study_study_name' < ['Annotation of protein-coding genes in 49 diatom genomes from the Bacillariophyta clade']",
        "NEW > 'study_contact_name' < ['Katharina Hoff']",
        "NEW > 'study_contact_email' < ['katharina.hoff@uni-greifswald.de']",
        "NEW > 'study_contact_orcid' < ['orcid:0000-0002-7333-8390']",
        "NEW > 'experiment_technique' < ['http://edamontology.org/operation_0362']",
        "NEW > 'track_file_format' < ['http://edamontology.org/format_1975']",
    ],
    "EnTAP_functional_annotation_sum": [
        "SELECT > 'local_id' < ['Species']",
        "NEW > 'experiment_compute_protocol_description' < ['https://docs.google.com/spreadsheets/d/1_1wKibSXbi8MQCTqpK03ytuQH71yn28xKuRS1i-mVSw/edit?gid=52185137#gid=52185137']",
    ],
    "BUSCO_scores": [
        "SELECT > 'local_id' < ['Species name']",
        "COLLATE > 'track_evaluation_method_value' < ['BUSCO scores genome level','BUSCO scores protein level']",
    ],
    "OMArk_scores": [
        "SELECT > 'local_id' < ['Species name']",
        "COLLATE > 'track_evaluation_method_value' < ['OMArk sum']",
    ],
}


class TestTutorialFairtracks:
    @pytest.fixture(scope="class")
    def outputs(self, tmp_path_factory):
        """The annotation of 49 diatom genomes, its metadata over several sheets, to FAIRtracks' convenience schema, a
        hierarchical standard laid flat. Demonstrates a crosswalk for each sheet, lists collated from several columns,
        and a merge of what they build."""
        DIRECTORY = tmp_path_factory.mktemp("library")
        schema_destination = qd.SchemaDefinition(source=SCHEMA_DESTINATION)
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=SOURCE_DATA, mimetype=MIMETYPE)
        outputs = {}
        for ds in datasource.get:
            sheet = ds.dialect.sheet
            if sheet not in CROSSWALK_SCRIPTS:
                continue
            schema_source = qd.SchemaDefinition()
            schema_source.derive_model(data=ds)
            crosswalk = qd.CrosswalkDefinition()
            crosswalk.set(schema_source=schema_source, schema_destination=schema_destination)
            crosswalk.actions.add_multi(terms=CROSSWALK_SCRIPTS[sheet])
            transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=ds)
            transform.process()
            transform.save(path=DIRECTORY / f"{sheet}.parquet")
            outputs[sheet] = DIRECTORY / f"{sheet}.parquet"
        return outputs

    def test_the_sheets_merge_to_one_row_for_each_genome(self, outputs):
        sequences, protocols, busco, omark = (pl.read_parquet(outputs[sheet]) for sheet in CROSSWALK_SCRIPTS)
        scores = busco.join(omark, on="local_id", suffix="_omark", validate="1:1").select(
            "local_id",
            pl.concat_list("track_evaluation_method_value", "track_evaluation_method_value_omark").alias("scores"),
        )
        df = sequences.join(protocols, on="local_id", validate="1:1").join(scores, on="local_id", validate="1:1")
        assert (len(df), df["local_id"].n_unique()) == (49, 49)
        # One for the genome, one for the protein, and OMArk's, as `track_evaluation_method_name` would name them
        assert df["scores"].list.len().unique().to_list() == [3]
        assert df["experiment_evidence_global_id"].list.len().unique().to_list() == [3]
        first = df.row(by_predicate=pl.col("local_id") == "Asterionella formosa", named=True)
        assert first["track_assembly_id"] == "GCA_002256025.1"
        assert first["scores"][0].startswith("C:95.0%") and first["scores"][1].startswith("C:98.0%")

    def test_at_a_shell(self, outputs, shell):
        shell.put(SOURCE_DATA, "diatoms.xlsx")
        shell.put(SCHEMA_DESTINATION, "fairtracks.json")
        for sheet, actions in CROSSWALK_SCRIPTS.items():
            shell.write(f"{sheet}.txt", actions)
            shell(f"""
whyqd source derive diatoms.xlsx --sheet {sheet} --output {sheet}.data
whyqd schema derive {sheet}.data
whyqd crosswalk new --source {sheet}.schema --destination fairtracks.json --output {sheet}.crosswalk
whyqd crosswalk add {sheet}.crosswalk --file {sheet}.txt
whyqd transform run {sheet}.crosswalk {sheet}.data --output {sheet}.parquet
whyqd transform validate {sheet}.transform
""")
            shell.same(f"{sheet}.parquet", outputs[sheet])
