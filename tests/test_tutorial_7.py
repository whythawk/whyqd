# SPDX-License-Identifier: BSD-3-Clause
import json
from pathlib import Path

import polars as pl
import pytest

import whyqd as qd
from whyqd.config.settings import settings

SOURCE_DIRECTORY = Path(__file__).resolve().parent / "data" / "term-lists"
SOURCE_DATA = SOURCE_DIRECTORY / "source.csv"
EDAM = "http://edamontology.org"
SCHEMA = {
    "name": "tracks",
    "fields": [
        {"name": "track", "type": "string", "constraints": {"required": True}},
        {"name": "technique", "type": "string"},
    ],
}
TREE = "CATEGORISE > 'technique'::'{term}' < 'method'::['phylogenetic tree construction']"
ACTIONS = [
    "RENAME > 'track' < ['track']",
    "CATEGORISE > 'technique'::'Genome annotation' < 'method'::['genome annotation']",
    TREE.format(term="Phylogenetic tree construction"),
]


class TestTutorialTermListVersion:
    @pytest.fixture(scope="class")
    def outputs(self, tmp_path_factory):
        """Tracks categorised by EDAM, an ontology, whose next version gives one term another label. Demonstrates a
        term list imported and cited, and a crosswalk moved to its next version, the action that no longer holds found
        and replaced."""
        DIRECTORY = tmp_path_factory.mktemp("library")
        lists = {}
        for version in ("1.24", "1.25"):
            lists[version] = qd.TermListDefinition()
            lists[version].derive_model(source=SOURCE_DIRECTORY / f"edam-{version}.owl")
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=SOURCE_DATA, mimetype="csv")
        schema_source = qd.SchemaDefinition()
        schema_source.derive_model(data=datasource.get)
        schema_source.fields.set_categories(name="method", terms=datasource.get_data())

        def built(version: str, actions: list[str]) -> qd.CrosswalkDefinition:
            track, technique = SCHEMA["fields"]
            cited = technique | {"termList": lists[version].reference().model_dump(exclude_none=True)}
            destination = qd.SchemaDefinition(source=SCHEMA | {"fields": [track, cited]}, term_lists=[lists[version]])
            crosswalk = qd.CrosswalkDefinition()
            crosswalk.set(schema_source=schema_source, schema_destination=destination)
            crosswalk.actions.add_multi(terms=actions)
            return crosswalk

        crosswalk = built("1.24", ACTIONS)
        report = crosswalk.diagnose(moving_to={EDAM: lists["1.25"]}, propose=True)
        (finding,), (proposal,) = report.findings, report.proposals
        assert (finding.code, finding.action) == ("term-relabelled", 2)
        # By its IRI, which a label's change leaves alone
        crosswalks = {"1.24": crosswalk, "1.25": built("1.25", [*ACTIONS[:2], TREE.format(term=proposal.value)])}
        outputs = {}
        for version, crosswalk in crosswalks.items():
            transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
            transform.process()
            outputs[version] = DIRECTORY / f"tracks-{version}.parquet"
            transform.save(path=outputs[version])
        return outputs

    def test_both_versions_give_each_track_the_same_term(self, outputs):
        was, now = (pl.read_parquet(path) for path in outputs.values())
        assert was.rows() == now.rows() and len(now) == 9
        assert dict(now.select("track", "technique").rows())["Species tree"] == f"{EDAM}/operation_0323"

    def test_at_a_shell(self, outputs, shell, monkeypatch):
        # `WHYQD_STORE=held`, as the person sets it before they start, so each list is held once and found after
        monkeypatch.setattr(settings, "WHYQD_STORE", "held")
        for version in outputs:
            shell.put(SOURCE_DIRECTORY / f"edam-{version}.owl", f"edam-{version}.owl")
        shell.put(SOURCE_DATA, "tracks.csv")
        shell.write("destination.json", [json.dumps(SCHEMA)])
        shell("""
whyqd termlist derive edam-1.24.owl
whyqd termlist store edam-1.24.termlist
whyqd schema field destination.json technique --term-list edam-1.24.termlist
whyqd source derive tracks.csv
whyqd schema derive tracks.data
whyqd schema field tracks.schema method --categories-from tracks.data
whyqd crosswalk new --source tracks.schema --destination destination.json --output tracks.crosswalk
whyqd crosswalk add tracks.crosswalk "RENAME > 'track' < ['track']"
whyqd crosswalk add tracks.crosswalk "CATEGORISE > 'technique'::'Genome annotation' < 'method'::['genome annotation']"
whyqd crosswalk add tracks.crosswalk "CATEGORISE > 'technique'::'Phylogenetic tree construction' < 'method'::['phylogenetic tree construction']"
whyqd transform run tracks.crosswalk tracks.data --output tracks-1.24.parquet
whyqd transform validate tracks-1.24.transform
whyqd termlist derive edam-1.25.owl
whyqd termlist store edam-1.25.termlist
""")
        assert "`Phylogenetic tree construction`" in shell(
            "whyqd termlist changes edam-1.24.termlist edam-1.25.termlist"
        )
        moving = shell("whyqd crosswalk diagnose tracks.crosswalk --moving-to edam-1.25.termlist --propose")
        assert f"Proposed, action 2: name `{EDAM}/operation_0323`" in moving
        shell("""
whyqd crosswalk remove tracks.crosswalk 2
whyqd crosswalk add tracks.crosswalk "CATEGORISE > 'technique'::'http://edamontology.org/operation_0323' < 'method'::['phylogenetic tree construction']"
whyqd schema field destination.json technique --term-list edam-1.25.termlist
whyqd crosswalk set tracks.crosswalk --destination destination.json
whyqd transform run tracks.crosswalk tracks.data --output tracks-1.25.parquet
whyqd transform validate tracks-1.25.transform
""")
        for version, output in outputs.items():
            shell.same(f"tracks-{version}.parquet", output)
