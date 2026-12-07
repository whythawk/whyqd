# SPDX-License-Identifier: BSD-3-Clause
import json
from pathlib import Path

import pytest

import whyqd as qd
from whyqd.dtypes import LabelGap
from whyqd.models import CorrespondenceModel
from whyqd.parsers.correspondence import CorrespondenceParser
from whyqd.parsers.termlist import TermListParser
from whyqd.sources.datasource import DataSourceParser
from whyqd.sources.location import LocationParser
from tests.test_term_lists import FORMATS, server  # noqa: F401 (a fixture, found by its name)
from tests.test_term_list_fields import by_label, crosswalk, data_source, lists  # noqa: F401 (a fixture)

DIRECTORY = Path(__file__).resolve().parent / "data" / "correspondences"
KEY = json.loads((DIRECTORY / "key.json").read_text(encoding="utf-8"))
SO = "http://purl.obolibrary.org/obo/"
CITED = {
    "source": "http://purl.obolibrary.org/obo/so.owl",
    "version": "2026-08-07",
    "checksum": {"algorithm": "BLAKE2b-512", "checksumValue": "ab" * 64, "content": "definition"},
}
FEATURES = {
    "name": "lab features to SO",
    "iri": "https://example.org/correspondences/lab-features",
    "release": "2026-12",
    "object": CITED,
    "mappings": [
        {"subjectLabel": "gene", "objectId": f"{SO}SO_0000704"},
        {"subjectLabel": "protein coding gene", "objectId": f"{SO}SO_0001217"},
        {"subjectLabel": "assembly gap", "objectId": "sssom:NoTermFound"},
    ],
}
PRIVATE = FEATURES | {"iri": None}


class TestChecksum:
    def test_bookkeeping_names_the_models_fields(self):
        assert set(CorrespondenceModel.BOOKKEEPING) <= set(CorrespondenceModel.model_fields)

    def test_one_correspondence_one_checksum_however_named(self):
        renamed = qd.CorrespondenceDefinition(source=FEATURES | {"name": "features"})
        assert renamed.checksum == qd.CorrespondenceDefinition(source=FEATURES).checksum

    def test_a_changed_mapping_changes_it(self):
        changed = FEATURES | {"mappings": [FEATURES["mappings"][0] | {"objectId": f"{SO}SO_0000234"}]}
        assert (
            qd.CorrespondenceDefinition(source=changed).checksum
            != qd.CorrespondenceDefinition(source=FEATURES).checksum
        )


class TestCite:
    def test_published_by_its_iri(self):
        features = qd.CorrespondenceDefinition(source=FEATURES)
        reference = features.cite()
        assert (reference.source, reference.version, reference.checksum) == (
            FEATURES["iri"],
            FEATURES["release"],
            features.checksum,
        )

    def test_private_needs_its_source(self):
        private = qd.CorrespondenceDefinition(source=PRIVATE)
        with pytest.raises(ValueError, match=r"Correspondence `lab_features_to_so`.*whyqd:cited-source"):
            private.cite()
        assert private.cite(source="correspondences/features.correspondence").source.endswith(".correspondence")


class TestHeld:
    def test_held_under_its_checksum_and_found(self, tmp_path):
        features = qd.CorrespondenceDefinition(source=FEATURES)
        path = features.hold(directory=tmp_path)
        assert path.name == f"{features.checksum.checksumValue}.correspondence"
        assert (
            CorrespondenceParser().find(reference=features.cite(), directory=tmp_path).mappings == features.get.mappings
        )

    def test_held_in_the_settings_folder_beside_a_term_list(self, tmp_path, monkeypatch):
        monkeypatch.setattr("whyqd.parsers.cited.settings.WHYQD_HELD", str(tmp_path))
        features, formats = qd.CorrespondenceDefinition(source=FEATURES), qd.TermListDefinition(source=FORMATS)
        features.hold()
        formats.hold()
        assert sorted(p.suffix for p in tmp_path.iterdir()) == [".correspondence", ".termlist"]
        assert CorrespondenceParser().find(reference=features.cite()).release == FEATURES["release"]
        assert TermListParser().find(reference=formats.cite()).release == FORMATS["release"]

    def test_no_folder_refused(self, monkeypatch):
        monkeypatch.setattr("whyqd.parsers.cited.settings.WHYQD_HELD", "")
        with pytest.raises(ValueError, match=r"hold correspondence `lab_features_to_so`.*whyqd:cited-folder"):
            qd.CorrespondenceDefinition(source=FEATURES).hold()

    def test_given_found_first(self, tmp_path):
        features = qd.CorrespondenceDefinition(source=FEATURES)
        found = CorrespondenceParser().find(reference=features.cite(), given=[features.get], directory=tmp_path)
        assert found is features.get

    def test_held_copy_edited_refused(self, tmp_path):
        features = qd.CorrespondenceDefinition(source=FEATURES)
        path = features.hold(directory=tmp_path)
        path.write_text(path.read_text(encoding="utf-8").replace("SO_0000704", "SO_0000234"), encoding="utf-8")
        with pytest.raises(ValueError, match=r"Correspondence .*whyqd:cited-changed"):
            CorrespondenceParser().find(reference=features.cite(), directory=tmp_path)

    def test_missing_refused_without_fetching(self, tmp_path, monkeypatch):
        def never(**_):
            raise AssertionError("fetched unasked")

        monkeypatch.setattr(LocationParser, "download", lambda self, **kwargs: never(**kwargs))
        reference = qd.CorrespondenceDefinition(source=FEATURES).cite()
        with pytest.raises(ValueError, match=r"Correspondence .*whyqd:cited-missing"):
            CorrespondenceParser().find(reference=reference, directory=tmp_path)


class TestFetched:
    def test_fetched_when_asked_and_held(self, tmp_path, server):  # noqa: F811
        served, url = server
        features = qd.CorrespondenceDefinition(source=FEATURES)
        features.save(directory=served, filename="features.correspondence")
        reference = features.cite().model_copy(update={"source": f"{url}/features.correspondence"})
        held = tmp_path / "held"
        found = CorrespondenceParser().find(reference=reference, directory=held, fetch=True)
        assert found.mappings == features.get.mappings
        assert (held / f"{features.checksum.checksumValue}.correspondence").exists()


def source_b() -> qd.DataSourceDefinition:
    definition = qd.DataSourceDefinition()
    definition.derive_model(source=DIRECTORY / "source-b.csv", mimetype="csv")
    return definition


class TestLabels:
    @pytest.mark.parametrize(
        "source, column", [("a", "feature"), ("a", "method"), ("b", "Feature type"), ("b", "Method")]
    )
    def test_each_label_counted_in_first_seen_order(self, source, column):
        definition = qd.DataSourceDefinition(source=data_source()) if source == "a" else source_b()
        schema = qd.SchemaDefinition()
        schema.derive_model(data=definition.get)
        labels = schema.fields.labels(name=column, terms=DataSourceParser().get(source=definition.get))
        expected = KEY["counts"][source][column]
        assert labels == expected and list(labels) == list(expected)

    def test_labels_stored_nowhere(self):
        schema = qd.SchemaDefinition()
        schema.derive_model(data=data_source())
        before = schema.get_json()
        schema.fields.labels(name="feature", terms=DataSourceParser().get(source=data_source()))
        assert schema.get_json() == before


def b_labels(column: str) -> dict:
    """Source b's labels in one column, with their counts, by whyqd's own read."""
    definition = source_b()
    schema = qd.SchemaDefinition()
    schema.derive_model(data=definition.get)
    return schema.fields.labels(name=column, terms=DataSourceParser().get(source=definition.get))


def curated(column: str) -> qd.CorrespondenceDefinition:
    """The curator's correspondence for one of source b's columns, by hand in the key."""
    mappings = [
        {"subjectLabel": m["label"], "objectId": m["object"], "predicate": m["predicate"]}
        for m in KEY["curated"]
        if m["column"] == column
    ]
    return qd.CorrespondenceDefinition(source=FEATURES | {"name": f"curated {column}", "mappings": mappings})


class TestGaps:
    def test_against_the_curated_correspondence(self):
        found = CorrespondenceParser().gaps(model=curated("Feature type").get, labels=b_labels("Feature type"))
        assert list(found[LabelGap.UNCOVERED]) == KEY["gaps"]["uncovered"]
        assert list(found[LabelGap.UNMAPPED]) == KEY["gaps"]["unmapped"]
        assert found[LabelGap.SEVERAL] == KEY["gaps"]["several"]

    def test_against_the_derived_correspondence(self, lists):  # noqa: F811
        derived = qd.CorrespondenceDefinition()
        derived.derive_model(
            crosswalk=crosswalk(lists, by_label("label", "track_feature", "feature")),
            release="2026-12",
            field="track_feature",
        )
        found = CorrespondenceParser().gaps(model=derived.get, labels=b_labels("Feature type"))
        assert list(found[LabelGap.UNCOVERED]) == KEY["gaps_derived"]["uncovered"]

    def test_reported_one_finding_a_kind(self):
        findings = curated("Feature type").gaps(labels=b_labels("Feature type"))
        assert [(f.code, f.kind, f.count) for f in findings] == [
            ("label-unmapped", "fact", 1),
            ("label-several", "fault", 1),
        ]
        assert "`gene/transcript`" in findings[1].message

    def test_uncovered_a_warning_with_its_cells(self):
        (finding,) = curated("Feature type").gaps(labels={"gene": 2, "Gene": 1, "operon": 4})
        assert (finding.code, finding.kind, finding.count) == ("label-uncovered", "warning", 6)
        assert "`gene` and `operon`" in finding.message

    def test_labels_without_counts(self):
        (finding,) = curated("Feature type").gaps(labels=["operon"])
        assert finding.count is None and "cells" not in finding.message


class TestDerived:
    def test_a_fields_terms_from_its_categorise_steps(self, lists):  # noqa: F811
        built = crosswalk(lists, by_label("label", "track_feature", "feature"))
        derived = qd.CorrespondenceDefinition()
        left = derived.derive_model(crosswalk=built, release="2026-12", field="track_feature")
        found = {m.subjectLabel: m.objectId for m in derived.get.mappings}
        assert found == KEY["derived"]["terms"]["feature"] and left == []
        assert derived.get.object == lists["so"].cite()
        assert all(m.reason.justification == "semapv:ManualMappingCuration" for m in derived.get.mappings)

    def test_columns_from_rename_and_categorise(self, lists):  # noqa: F811
        built = crosswalk(lists, by_label("label", "track_feature", "feature"))
        derived = qd.CorrespondenceDefinition()
        derived.derive_model(crosswalk=built, release="2026-12")
        assert {m.subjectLabel: m.objectLabel for m in derived.get.mappings} == KEY["derived"]["columns"]
        saved = json.loads(built.get_json())["schemaDestination"]["checksums"][0]
        assert derived.get.object.checksum.model_dump() == saved

    def test_a_step_reading_columns_together_left_out(self, lists):  # noqa: F811
        built = crosswalk(lists, ["UNITE > 'track_file_format' < ' '::['format', 'method']"])
        derived = qd.CorrespondenceDefinition()
        (left,) = derived.derive_model(crosswalk=built, release="2026-12")
        assert (left.code, left.kind, left.step) == ("correspondence-left-out", "fact", 1)
        assert {m.subjectLabel for m in derived.get.mappings} == {"track"}

    def test_a_step_by_presence_left_out(self, lists):  # noqa: F811
        built = crosswalk(lists, ["CATEGORISE > 'track_feature'::'gene' < 'feature'::[True]"])
        derived = qd.CorrespondenceDefinition()
        (left,) = derived.derive_model(crosswalk=built, release="2026-12", field="track_feature")
        assert "present" in left.message and derived.get.mappings == []

    def test_a_field_with_no_list_refused(self, lists):  # noqa: F811
        built = crosswalk(lists, [])
        with pytest.raises(ValueError, match="whyqd:correspondence-unlisted"):
            qd.CorrespondenceDefinition().derive_model(crosswalk=built, release="2026-12", field="track")


class TestSaved:
    def test_round_trips(self, tmp_path):
        features = qd.CorrespondenceDefinition(source=FEATURES)
        features.save(directory=tmp_path)
        again = qd.CorrespondenceDefinition(source=tmp_path / "lab_features_to_so.correspondence")
        assert again.checksum == features.checksum
        assert again.get.mappings[2].objectId == "sssom:NoTermFound"
