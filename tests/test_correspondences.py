# SPDX-License-Identifier: BSD-3-Clause
import json
import warnings
from pathlib import Path

import pytest

import whyqd as qd
from whyqd.dtypes import SourceTermFinding, TermMatch
from whyqd.models import CorrespondenceModel, MappingModel, ReasonModel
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
        reference = features.reference()
        assert (reference.source, reference.version, reference.checksum) == (
            FEATURES["iri"],
            FEATURES["release"],
            features.checksum,
        )

    def test_private_needs_its_source(self):
        private = qd.CorrespondenceDefinition(source=PRIVATE)
        with pytest.raises(ValueError, match=r"Correspondence `lab_features_to_so`.*whyqd:reference-source"):
            private.reference()
        assert private.reference(source="correspondences/features.correspondence").source.endswith(".correspondence")


@pytest.mark.parametrize(
    "use",
    [
        lambda empty: empty.checksum,
        lambda empty: empty.reference(source="empty.correspondence"),
        lambda empty: empty.store(directory="store"),
        lambda empty: empty.add(mappings=FEATURES["mappings"]),
        lambda empty: empty.diagnose(source_terms=["gene"]),
        lambda empty: qd.CorrespondenceDefinition().propose_model(
            correspondence=empty, source_terms=["gene"], release="1", source="empty.correspondence"
        ),
    ],
    ids=["checksum", "reference", "store", "add", "diagnose", "propose"],
)
def test_an_empty_correspondence_is_an_error_with_a_code(use):
    with pytest.raises(ValueError, match=r"\[whyqd:definition-empty\]"):
        use(qd.CorrespondenceDefinition())


class TestHeld:
    def test_held_under_its_checksum_and_found(self, tmp_path):
        features = qd.CorrespondenceDefinition(source=FEATURES)
        path = features.store(directory=tmp_path)
        assert path.name == f"{features.checksum.checksumValue}.correspondence"
        assert (
            CorrespondenceParser().find(reference=features.reference(), directory=tmp_path).mappings
            == features.get.mappings
        )

    def test_held_in_the_settings_folder_beside_a_term_list(self, tmp_path, monkeypatch):
        monkeypatch.setattr("whyqd.parsers.reference.settings.WHYQD_STORE", str(tmp_path))
        features, formats = qd.CorrespondenceDefinition(source=FEATURES), qd.TermListDefinition(source=FORMATS)
        features.store()
        formats.store()
        assert sorted(p.suffix for p in tmp_path.iterdir()) == [".correspondence", ".termlist"]
        assert CorrespondenceParser().find(reference=features.reference()).release == FEATURES["release"]
        assert TermListParser().find(reference=formats.reference()).release == FORMATS["release"]

    def test_no_folder_refused(self, monkeypatch):
        monkeypatch.setattr("whyqd.parsers.reference.settings.WHYQD_STORE", "")
        with pytest.raises(ValueError, match=r"store correspondence `lab_features_to_so`.*whyqd:reference-folder"):
            qd.CorrespondenceDefinition(source=FEATURES).store()

    def test_given_found_first(self, tmp_path):
        features = qd.CorrespondenceDefinition(source=FEATURES)
        found = CorrespondenceParser().find(reference=features.reference(), given=[features.get], directory=tmp_path)
        assert found is features.get

    def test_held_copy_edited_refused(self, tmp_path):
        features = qd.CorrespondenceDefinition(source=FEATURES)
        path = features.store(directory=tmp_path)
        path.write_text(path.read_text(encoding="utf-8").replace("SO_0000704", "SO_0000234"), encoding="utf-8")
        with pytest.raises(ValueError, match=r"Correspondence .*whyqd:reference-changed"):
            CorrespondenceParser().find(reference=features.reference(), directory=tmp_path)

    def test_missing_refused_without_fetching(self, tmp_path, monkeypatch):
        def never(**_):
            raise AssertionError("fetched unasked")

        monkeypatch.setattr(LocationParser, "download", lambda self, **kwargs: never(**kwargs))
        reference = qd.CorrespondenceDefinition(source=FEATURES).reference()
        with pytest.raises(ValueError, match=r"Correspondence .*whyqd:reference-missing"):
            CorrespondenceParser().find(reference=reference, directory=tmp_path)


class TestFetched:
    def test_fetched_when_asked_and_held(self, tmp_path, server):  # noqa: F811
        served, url = server
        features = qd.CorrespondenceDefinition(source=FEATURES)
        features.save(directory=served, filename="features.correspondence")
        reference = features.reference().model_copy(update={"source": f"{url}/features.correspondence"})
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
        labels = schema.fields.source_terms(name=column, terms=DataSourceParser().get(source=definition.get))
        expected = KEY["counts"][source][column]
        assert labels == expected and list(labels) == list(expected)

    def test_labels_stored_nowhere(self):
        schema = qd.SchemaDefinition()
        schema.derive_model(data=data_source())
        before = schema.get_json()
        schema.fields.source_terms(name="feature", terms=DataSourceParser().get(source=data_source()))
        assert schema.get_json() == before


def b_labels(column: str) -> dict:
    """Source b's labels in one column, with their counts, by whyqd's own read."""
    definition = source_b()
    schema = qd.SchemaDefinition()
    schema.derive_model(data=definition.get)
    return schema.fields.source_terms(name=column, terms=DataSourceParser().get(source=definition.get))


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
        found = CorrespondenceParser().diagnose(
            model=curated("Feature type").get, source_terms=b_labels("Feature type")
        )
        assert list(found[SourceTermFinding.UNMAPPED]) == KEY["gaps"]["uncovered"]
        assert list(found[SourceTermFinding.NO_TERM_FOUND]) == KEY["gaps"]["unmapped"]
        assert found[SourceTermFinding.SEVERAL] == KEY["gaps"]["several"]

    def test_against_the_derived_correspondence(self, lists):  # noqa: F811
        derived = qd.CorrespondenceDefinition()
        derived.derive_model(
            crosswalk=crosswalk(lists, by_label("label", "track_feature", "feature")),
            release="2026-12",
            field="track_feature",
        )
        found = CorrespondenceParser().diagnose(model=derived.get, source_terms=b_labels("Feature type"))
        assert list(found[SourceTermFinding.UNMAPPED]) == KEY["gaps_derived"]["uncovered"]

    def test_reported_one_finding_a_kind(self):
        findings = curated("Feature type").diagnose(source_terms=b_labels("Feature type"))
        assert [(f.code, f.kind, f.count) for f in findings] == [
            ("no-term-found", "fact", 1),
            ("term-several", "warning", 1),
        ]
        assert "`gene/transcript`" in findings[1].message and "only a list field can contain" in findings[1].message

    def test_uncovered_a_warning_with_its_cells(self):
        (finding,) = curated("Feature type").diagnose(source_terms={"gene": 2, "Gene": 1, "operon": 4})
        assert (finding.code, finding.kind, finding.count) == ("term-unmapped", "warning", 6)
        assert "`gene` and `operon`" in finding.message

    @pytest.mark.parametrize("count, says", [(1, "in 1 cell."), (2, "in 2 cells.")])
    def test_one_cell_is_not_several(self, count, says):
        (finding,) = curated("Feature type").diagnose(source_terms={"operon": count})
        assert says in finding.message

    def test_labels_without_counts(self):
        (finding,) = curated("Feature type").diagnose(source_terms=["operon"])
        assert finding.count is None and "cells" not in finding.message


class TestDerived:
    def test_a_fields_terms_from_its_categorise_actions(self, lists):  # noqa: F811
        built = crosswalk(lists, by_label("label", "track_feature", "feature"))
        derived = qd.CorrespondenceDefinition()
        left = derived.derive_model(crosswalk=built, release="2026-12", field="track_feature")
        found = {m.subjectLabel: m.objectId for m in derived.get.mappings}
        assert found == KEY["derived"]["terms"]["feature"] and left == []
        assert derived.get.object == lists["so"].reference()
        assert all(m.reason.justification == "semapv:ManualMappingCuration" for m in derived.get.mappings)

    def test_columns_from_rename_and_categorise(self, lists):  # noqa: F811
        built = crosswalk(lists, by_label("label", "track_feature", "feature"))
        derived = qd.CorrespondenceDefinition()
        derived.derive_model(crosswalk=built, release="2026-12")
        assert {m.subjectLabel: m.objectLabel for m in derived.get.mappings} == KEY["derived"]["columns"]
        saved = json.loads(built.get_json())["schemaDestination"]["checksums"][0]
        assert derived.get.object.checksum.model_dump() == saved

    def test_an_action_reading_columns_together_left_out(self, lists):  # noqa: F811
        built = crosswalk(lists, ["UNITE > 'track_file_format' < ' '::['format', 'method']"])
        derived = qd.CorrespondenceDefinition()
        (left,) = derived.derive_model(crosswalk=built, release="2026-12")
        assert (left.code, left.kind, left.action) == ("correspondence-left-out", "fact", 1)
        assert {m.subjectLabel for m in derived.get.mappings} == {"track"}

    def test_an_action_by_presence_maps_its_columns_name_to_its_term(self, lists):  # noqa: F811
        built = crosswalk(lists, ["CATEGORISE > 'track_feature'::'gene' < 'feature'::[True]"])
        derived = qd.CorrespondenceDefinition()
        assert derived.derive_model(crosswalk=built, release="2026-12", field="track_feature") == []
        (mapping,) = derived.get.mappings
        gene = built.schema_destination.fields.get(name="track_feature").constraints.category
        assert (mapping.subjectLabel, mapping.objectId) == ("feature", next(c.iri for c in gene if c.name == "gene"))

    def test_an_action_by_presence_without_its_field_is_left_out_with_the_field_to_derive_with(self, lists):  # noqa: F811
        built = crosswalk(lists, ["CATEGORISE > 'track_feature'::'gene' < 'feature'::[True]"])
        derived = qd.CorrespondenceDefinition()
        (left,) = derived.derive_model(crosswalk=built, release="2026-12")
        assert left.message.endswith(
            "assigns `gene` where `feature` has a value, so the correspondence leaves it out. Derive with field "
            "`track_feature` to map the column to its term."
        )
        assert {m.subjectLabel for m in derived.get.mappings} == {"track"}

    @pytest.mark.parametrize("field", [None, "track_feature"])
    def test_an_action_by_absence_is_left_out(self, lists, field):  # noqa: F811
        built = crosswalk(lists, ["CATEGORISE > 'track_feature'::'gene' < 'feature'::[False]"])
        derived = qd.CorrespondenceDefinition()
        (left,) = derived.derive_model(crosswalk=built, release="2026-12", field=field)
        assert left.message.endswith(
            "assigns `gene` where `feature` has no value, which a correspondence cannot record, so the correspondence "
            "leaves it out."
        )
        assert "feature" not in {m.subjectLabel for m in derived.get.mappings}

    def test_a_field_with_no_list_refused(self, lists):  # noqa: F811
        built = crosswalk(lists, [])
        with pytest.raises(ValueError, match="whyqd:correspondence-unlisted"):
            qd.CorrespondenceDefinition().derive_model(crosswalk=built, release="2026-12", field="track")

    def test_columns_by_their_iris_where_the_schema_has_one(self, lists):  # noqa: F811
        built = crosswalk(lists, by_label("label", "track_feature", "feature"))
        built.get.schemaDestination.iri = TRACKS
        derived = qd.CorrespondenceDefinition()
        derived.derive_model(crosswalk=built, release="2026-12")
        expected = {label: f"{TRACKS}#{name}" for label, name in KEY["derived"]["columns"].items()}
        assert {m.subjectLabel: m.objectId for m in derived.get.mappings} == expected
        assert all(m.objectLabel is None for m in derived.get.mappings)
        assert derived.get.object.source == TRACKS

    def test_a_private_lists_term_by_its_code(self, lists):  # noqa: F811
        built = crosswalk(lists, [])
        mapped = CorrespondenceParser().mapping(
            subject="gene", target="SO:0000704", field="track_feature", schema=built.schema_destination, reason=REASON
        )
        assert (mapped.objectId, mapped.objectCode, mapped.target) == (None, "SO:0000704", "SO:0000704")


RATES_SOURCE = {
    "name": "council",
    "fields": [{"name": name, "type": "string"} for name in ("Prop Ref", "RV", "Rateable Value", "Relief", "Notes")],
}
RATES_DESTINATION = {
    "name": "rates",
    "fields": [
        {"name": "ba_ref", "type": "string"},
        {"name": "rateable_value", "type": "string"},
        {"name": "charge", "type": "string"},
        {"name": "relief", "type": "string", "constraints": {"category": [{"name": "retail"}, {"name": "other"}]}},
    ],
}


def rates(*scripts: str, iri: str | None = None) -> qd.CrosswalkDefinition:
    built = qd.CrosswalkDefinition(
        schema_source=RATES_SOURCE, schema_destination=RATES_DESTINATION | ({"iri": iri} if iri else {})
    )
    built.actions.add_multi(terms=list(scripts))
    return built


def columns_for(built: qd.CrosswalkDefinition, *mappings: dict) -> qd.CorrespondenceDefinition:
    """A column correspondence for the crosswalk's destination schema, each mapping a column to a field by its name."""
    return qd.CorrespondenceDefinition(
        source={
            "name": "council columns",
            "release": "2026-12",
            "object": CorrespondenceParser().schema(crosswalk=built),
            "mappings": [{"objectLabel": m.pop("field"), **m} for m in mappings],
        }
    )


class TestDerivedActions:
    def test_a_rename_for_each_mapping_in_the_sources_column_order(self):
        built = rates()
        columns = columns_for(
            built, {"subjectLabel": "RV", "field": "rateable_value"}, {"subjectLabel": "Prop Ref", "field": "ba_ref"}
        )
        assert built.derive_actions(correspondence=columns, source="council.correspondence") == []
        assert [a.script for a in built.get.actions] == [
            "RENAME > 'ba_ref' < ['Prop Ref']",
            "RENAME > 'rateable_value' < ['RV']",
        ]

    def test_each_action_has_its_mappings_reason_and_references_the_correspondence(self):
        built = rates()
        reason = {"comment": "The council's reference", "author": ["A. N. Author"]}
        columns = columns_for(built, {"subjectLabel": "Prop Ref", "field": "ba_ref", "reason": reason})
        built.derive_actions(correspondence=columns, source="council.correspondence")
        (action,) = built.get.actions
        assert (action.reason.comment, action.reason.author) == (reason["comment"], reason["author"])
        assert action.reason.reference == columns.reference(source="council.correspondence")

    def test_an_absent_column_and_no_term_found_derive_nothing_without_a_word(self):
        built = rates()
        columns = columns_for(
            built,
            {"subjectLabel": "Property Reference", "field": "ba_ref"},
            {"subjectLabel": "Notes", "objectId": MappingModel.NO_TERM, "field": None},
        )
        assert built.derive_actions(correspondence=columns, source="c") == [] and built.get.actions == []

    def test_an_unreviewed_mapping_is_one_warning(self):
        built = rates()
        lexical = {"justification": MappingModel.LEXICAL}
        columns = columns_for(
            built,
            {"subjectLabel": "Prop Ref", "field": "ba_ref", "reason": lexical},
            {"subjectLabel": "RV", "field": "rateable_value", "reason": lexical},
        )
        (finding,) = built.derive_actions(correspondence=columns, source="c")
        assert (finding.code, finding.kind) == ("mapping-unreviewed", "warning")
        assert "2 mappings" in finding.message and "`Prop Ref` and `RV`" in finding.message
        assert built.get.actions == []

    def test_a_column_to_several_fields_and_columns_to_one_field_are_warnings(self):
        built = rates()
        columns = columns_for(
            built,
            {"subjectLabel": "RV", "field": "rateable_value"},
            {"subjectLabel": "RV", "field": "charge"},
            {"subjectLabel": "Rateable Value", "field": "ba_ref"},
            {"subjectLabel": "Prop Ref", "field": "ba_ref"},
        )
        findings = built.derive_actions(correspondence=columns, source="c")
        assert [(f.code, f.kind) for f in findings] == [("mapping-several", "warning")] * 2
        assert "maps `RV` to `rateable_value` and `charge`" in findings[0].message
        assert "maps `Rateable Value` and `Prop Ref` both to `ba_ref`" in findings[1].message
        assert built.get.actions == []

    def test_a_field_with_categories_needs_categorise(self):
        built = rates()
        (finding,) = built.derive_actions(
            correspondence=columns_for(built, {"subjectLabel": "Relief", "field": "relief"}), source="c"
        )
        assert (finding.code, finding.kind, finding.field) == ("mapping-categorised", "fact", "relief")
        assert built.get.actions == []

    @pytest.mark.parametrize(
        ("script", "says"),
        [
            ("RENAME > 'charge' < ['Prop Ref']", "Action 0 already reads `Prop Ref`, so no action is derived for it."),
            ("RENAME > 'ba_ref' < ['RV']", "Action 0 already writes `ba_ref`, so no action is derived for `Prop Ref`."),
        ],
    )
    def test_a_column_read_or_a_field_written_is_left_alone(self, script, says):
        built = rates(script)
        (finding,) = built.derive_actions(
            correspondence=columns_for(built, {"subjectLabel": "Prop Ref", "field": "ba_ref"}), source="c"
        )
        assert (finding.code, finding.kind, finding.message) == ("mapping-in-use", "fact", says)
        assert [a.script for a in built.get.actions] == [script]

    def test_a_field_by_its_iri_where_the_schema_has_one(self):
        built = rates(iri=TRACKS)
        columns = columns_for(built, {"subjectLabel": "Prop Ref", "objectId": f"{TRACKS}#ba_ref", "field": None})
        built.derive_actions(correspondence=columns, source="c")
        assert [a.script for a in built.get.actions] == ["RENAME > 'ba_ref' < ['Prop Ref']"]

    def test_a_proposal_reviewed_derives_its_actions(self):
        built = rates()
        lexical = {"justification": MappingModel.LEXICAL}
        columns = columns_for(
            built,
            {"subjectLabel": "Prop Ref", "field": "ba_ref", "reason": lexical},
            {"subjectLabel": "RV", "field": "rateable_value", "reason": lexical},
        )
        columns.review(release="2", source_terms=["Prop Ref"])
        assert columns.get.release == "2"
        (finding,) = built.derive_actions(correspondence=columns, source="c")
        assert finding.code == "mapping-unreviewed" and "`RV`" in finding.message
        assert [a.script for a in built.get.actions] == ["RENAME > 'ba_ref' < ['Prop Ref']"]
        columns.review(release="3")
        assert {m.reason.justification for m in columns.get.mappings} == {MappingModel.REVIEWED}

    def test_reviewing_a_term_with_no_proposed_mapping_is_an_error(self):
        columns = columns_for(rates(), {"subjectLabel": "Prop Ref", "field": "ba_ref"})
        with pytest.raises(ValueError, match=r"no proposed mapping of `Prop Ref`.*whyqd:mapping-not-proposed"):
            columns.review(release="2", source_terms=["Prop Ref"])

    def test_another_crosswalk_with_the_same_schemas_uses_its_correspondence(self):
        columns = columns_for(rates(), {"subjectLabel": "Prop Ref", "field": "ba_ref"})
        another = rates()
        assert another.schema_destination.get.uuid != rates().schema_destination.get.uuid
        another.derive_actions(correspondence=columns, source="c")
        assert [a.script for a in another.get.actions] == ["RENAME > 'ba_ref' < ['Prop Ref']"]

    def test_another_schemas_correspondence_is_an_error(self):
        columns = columns_for(rates(), {"subjectLabel": "Prop Ref", "field": "ba_ref"})
        other = qd.CrosswalkDefinition(
            schema_source=RATES_SOURCE, schema_destination=RATES_DESTINATION | {"name": "rates_2027"}
        )
        with pytest.raises(
            ValueError, match=r"not to this crosswalk's destination schema `rates_2027`.*correspondence-schema"
        ):
            other.derive_actions(correspondence=columns, source="c")

    def test_a_field_the_schema_lacks_is_an_error(self):
        built = rates()
        with pytest.raises(ValueError, match="whyqd:field-unknown"):
            built.derive_actions(
                correspondence=columns_for(built, {"subjectLabel": "Prop Ref", "field": "uprn"}), source="c"
            )

    def test_a_private_correspondence_needs_its_source(self):
        built = rates()
        with pytest.raises(ValueError, match="whyqd:reference-source"):
            built.derive_actions(correspondence=columns_for(built, {"subjectLabel": "Prop Ref", "field": "ba_ref"}))
        assert built.get.actions == []


RELIEFS = qd.TermListDefinition(
    source={
        "name": "reliefs",
        "release": "2026-04",
        "terms": [{"code": "EPR", "label": "Empty property relief"}, {"code": "SBR", "label": "Small business relief"}],
    }
)


def relieved(*fields: str, source: list[dict] | None = None, scripts: tuple[str, ...] = ()) -> qd.CrosswalkDefinition:
    """A crosswalk whose destination fields each reference the list of reliefs, from a council's columns."""
    cited = RELIEFS.reference(source="reliefs.termlist").model_dump(exclude_none=True)
    destination = {
        "name": "reliefs",
        "fields": [
            {"name": "ba_ref", "type": "string"},
            *({"name": f, "type": "string", "termList": cited} for f in fields),
        ],
    }
    flag = {"name": "SSB", "type": "number", "constraints": {"category": [{"name": True}, {"name": False}]}}
    built = qd.CrosswalkDefinition(
        schema_source={"name": "council", "fields": source or [flag, {"name": "Prop Ref", "type": "string"}]},
        schema_destination=qd.SchemaDefinition(source=destination, term_lists=[RELIEFS]),
    )
    built.actions.add_multi(terms=list(scripts))
    return built


TERM_COLUMNS = qd.CorrespondenceDefinition(
    source={
        "name": "council reliefs",
        "release": "2026-04",
        "object": RELIEFS.reference(source="reliefs.termlist"),
        "mappings": [{"subjectLabel": "SSB", "objectCode": "SBR"}, {"subjectLabel": "empty", "objectCode": "EPR"}],
    }
)


def column_terms(built: qd.CrosswalkDefinition, *given: qd.CorrespondenceDefinition):
    report = built.diagnose(correspondences=given or [TERM_COLUMNS], propose=True)
    found = [f for f in report.findings if f.code == "column-term"]
    return found, [p for p in report.proposals if p.setting == "action"]


class TestTermColumns:
    def test_a_column_named_for_a_term_is_a_fact_with_its_action_proposed(self):
        built = relieved("relief")
        (found,), (proposed,) = column_terms(built)
        assert (found.kind, found.field) == ("fact", "SSB")
        assert found.message == (
            "Source field `SSB` is named for `SBR`, a term of destination field `relief`, in correspondence "
            "`council_reliefs` (2026-04). No action reads it."
        )
        assert (proposed.field, proposed.value) == ("relief", "CATEGORISE > 'relief'::'SBR' < 'SSB'::[True]")
        built.actions.add(term=proposed.value)

    def test_several_candidate_fields_are_listed_and_nothing_proposed(self):
        (found,), proposed = column_terms(relieved("relief", "prior_relief"))
        assert "destination fields `relief` and `prior_relief`" in found.message
        assert found.message.endswith("Choose one.")
        assert proposed == []

    def test_a_column_an_action_reads_is_not_reported(self):
        found, _ = column_terms(relieved("relief", scripts=("CATEGORISE > 'relief'::'SBR' < 'SSB'::[True]",)))
        assert found == []

    def test_a_text_column_without_boolean_categories_is_reported_with_what_to_set_first(self):
        built = relieved("relief", source=[{"name": "SSB", "type": "string"}])
        (found,), _ = column_terms(built)
        assert found.message.endswith(
            "Its type is text; specify a number, a date, or a boolean first. Set its categories to `True` and `False` "
            "before you assign it."
        )

    def test_a_name_the_column_correspondence_also_maps_is_reported(self):
        built = relieved("relief")
        columns = columns_for(built, {"subjectLabel": "SSB", "field": "ba_ref"})
        (found,), _ = column_terms(built, TERM_COLUMNS, columns)
        assert "Correspondence `council_columns` also maps it to field `ba_ref`." in found.message

    def test_nothing_without_a_term_correspondence_for_a_listed_field(self):
        assert column_terms(relieved())[0] == []
        assert relieved("relief").diagnose().findings == []


VENUES = qd.TermListDefinition(
    source={
        "name": "venues",
        "release": "2026-04",
        "terms": [
            {"code": "RTL", "label": "Retail"},
            {"code": "PUB", "label": "Pub"},
            {"code": "CLB", "label": "Club"},
        ],
    }
)
VENUE_MAPPINGS = [
    {"subjectLabel": "Shop", "objectCode": "RTL"},
    {"subjectLabel": "Pub", "objectCode": "PUB"},
    {"subjectLabel": "Club", "objectCode": "CLB"},
]


def venue_correspondence(mappings: list[dict] = VENUE_MAPPINGS) -> qd.CorrespondenceDefinition:
    return qd.CorrespondenceDefinition(
        source={
            "name": "council venues",
            "release": "2026-04",
            "object": VENUES.reference(source="venues.termlist"),
            "mappings": mappings,
        }
    )


def by_venues(terms: list[str], *, correspondence=None, listed: bool = True) -> qd.CrosswalkDefinition:
    """A crosswalk categorising a council's `Kind` by a correspondence, its source schema listing `terms`."""
    given = correspondence or venue_correspondence()
    venue = {"name": "venue", "termList": VENUES.reference(source="venues.termlist").model_dump(exclude_none=True)}
    venue |= {"type": "list", "itemType": "string"} if listed else {"type": "string"}
    built = qd.CrosswalkDefinition(
        schema_source={
            "name": "council",
            "fields": [{"name": "Kind", "type": "string", "constraints": {"category": [{"name": t} for t in terms]}}],
        },
        schema_destination=qd.SchemaDefinition(source={"name": "d", "fields": [venue]}, term_lists=[VENUES]),
        correspondences=[given],
    )
    built.actions.add(
        term={
            "script": "CATEGORISE > 'venue' < 'Kind'",
            "correspondence": given.reference(source="venues.correspondence"),
        }
    )
    return built


def slots(built: qd.CrosswalkDefinition) -> list[tuple[str, list[str]]]:
    (action,) = built.get.actions
    return [(s.category.code, [str(c.name) for c in s.assigned]) for s in built.crud.expand(script=action)]


class TestFixedExpansion:
    def test_a_source_lacking_a_term_has_the_same_slots(self):
        expected = [("RTL", ["Shop"]), ("PUB", ["Pub"]), ("CLB", ["Club"])]
        assert slots(by_venues(["Shop", "Pub", "Club"])) == expected
        assert slots(by_venues(["Shop", "Club"])) == expected

    def test_a_run_on_a_source_lacking_a_term_writes_each_item_in_its_place(self, tmp_path):
        path = tmp_path / "source.csv"
        path.write_text("Kind\nShop\nClub\n", encoding="utf-8")
        data = qd.DataSourceDefinition()
        data.derive_model(source=path, mimetype="csv")
        transform = qd.TransformDefinition(crosswalk=by_venues(["Shop", "Club"]), data_source=data.get)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            transform.process()
        assert transform.data["venue"].to_list() == [["RTL", None, None], [None, None, "CLB"]]

    def test_the_slots_follow_each_terms_first_mapping(self):
        mappings = [VENUE_MAPPINGS[2], VENUE_MAPPINGS[0], {"subjectLabel": "Bar", "objectCode": "CLB"}]
        built = by_venues(["Shop", "Club"], correspondence=venue_correspondence(mappings))
        assert slots(built) == [("CLB", ["Club", "Bar"]), ("RTL", ["Shop"])]

    def test_a_source_term_to_two_terms_sits_in_both_slots_of_a_list(self):
        mappings = [*VENUE_MAPPINGS, {"subjectLabel": "Pub", "objectCode": "CLB"}]
        built = by_venues(["Shop", "Pub", "Club"], correspondence=venue_correspondence(mappings))
        assert slots(built) == [("RTL", ["Shop"]), ("PUB", ["Pub"]), ("CLB", ["Club", "Pub"])]
        (fact,) = [f for f in built.diagnose().findings if f.code == "terms-together"]
        assert "from `Pub` in `Kind`" in fact.message

    def test_its_items_are_reported_with_the_correspondence_and_its_terms(self):
        (items,) = [f for f in by_venues(["Shop", "Club"]).diagnose().findings if f.code == "list-items"]
        assert items.message == (
            "Field `venue` has 3 items: 1 to 3 from correspondence `council_venues` (2026-04) at action 0: `Retail`, "
            "`Pub`, and `Club`."
        )

    def test_a_source_term_to_two_terms_of_one_value_is_still_an_error(self):
        mappings = [*VENUE_MAPPINGS, {"subjectLabel": "Pub", "objectCode": "CLB"}]
        with pytest.raises(ValueError, match=r"field `venue` contains one value.*whyqd:correspondence-several"):
            by_venues(["Shop", "Pub", "Club"], correspondence=venue_correspondence(mappings), listed=False)


TRACKS = "https://example.org/schemas/annotation-tracks"
TRACK = {"name": "track", "type": "string"}
REASON = ReasonModel()


class TestIdentifiers:
    @pytest.mark.parametrize("side", ["subjectId", "objectId"])
    @pytest.mark.parametrize("value", ["R1", "SO:0000704", "features/gene", "sssom:Other"])
    def test_a_code_as_an_iri_refused(self, side, value):
        with pytest.raises(ValueError, match=rf"`{MappingModel.CODES[side]}`.*\[whyqd:iri-not-absolute\]"):
            MappingModel(subjectLabel="gene", objectLabel="track", **{side: value})

    def test_no_term_an_object_alone(self):
        assert MappingModel(subjectLabel="assembly gap", objectId=MappingModel.NO_TERM).target == MappingModel.NO_TERM
        with pytest.raises(ValueError, match=r"\[whyqd:iri-not-absolute\]"):
            MappingModel(subjectId=MappingModel.NO_TERM, objectLabel="track")

    @pytest.mark.parametrize("value", [f"{SO}SO_0000704", "urn:uuid:01a25b1a-8d04-718b-b825-808e937ad898"])
    def test_an_absolute_iri_read(self, value):
        assert MappingModel(subjectId=value, objectId=value).subject == value

    def test_codes_name_each_side(self):
        mapping = MappingModel(subjectCode="R01", objectCode="relief-retail")
        assert (mapping.subject, mapping.target) == ("R01", "relief-retail")

    @pytest.mark.parametrize(
        "mapping",
        [
            {"subjectLabel": "gene", "subjectId": f"{SO}SO_0000704", "objectLabel": "track"},
            {"subjectLabel": "gene", "objectId": f"{SO}SO_0000704", "objectCode": "SO:0000704"},
            {"subjectLabel": "gene", "objectId": f"{SO}SO_0000704", "objectLabel": "gene"},
            {"subjectLabel": "gene"},
        ],
    )
    def test_each_side_named_exactly_once(self, mapping):
        with pytest.raises(
            ValueError, match=r"mappings 0, by place.*exactly one.*\[whyqd:correspondence-unidentified\]"
        ):
            qd.CorrespondenceDefinition(source=PRIVATE | {"mappings": [mapping]})

    def test_a_correspondence_of_codes_round_trips(self):
        private = PRIVATE | {"mappings": [{"subjectCode": "R01", "objectCode": "relief-retail"}]}
        saved = json.loads(qd.CorrespondenceDefinition(source=private).get_json())
        assert saved["mappings"] == [{"subjectCode": "R01", "objectCode": "relief-retail"}]

    def test_a_schemas_iri_names_its_fields(self):
        schema = qd.SchemaDefinition(source={"name": "tracks", "iri": TRACKS, "fields": [TRACK]})
        assert schema.field_iri(name="track") == f"{TRACKS}#track"
        assert qd.SchemaDefinition(source={"name": "tracks", "fields": []}).field_iri(name="track") is None

    @pytest.mark.parametrize("iri", [f"{TRACKS}#fields", "schemas/tracks", "tracks"])
    def test_a_schemas_iri_absolute_without_a_fragment(self, iri):
        with pytest.raises(ValueError, match=r"\[whyqd:iri-not-absolute\]"):
            qd.SchemaDefinition(source={"name": "tracks", "iri": iri, "fields": []})

    def test_a_schemas_iri_not_saved_as_1x(self):
        schema = qd.SchemaDefinition(source={"name": "tracks", "iri": TRACKS, "fields": [TRACK]})
        with pytest.raises(ValueError, match=r"`iri` on `tracks` is new in 2\.0"):
            schema.get_json(format="1.x")


KEPT = "correspondences/derived.correspondence"


def derived(known: dict, field: str | None = "track_feature") -> qd.CorrespondenceDefinition:
    """Source a's crosswalk as a correspondence: its feature labels' terms, or its columns where no field is named."""
    correspondence = qd.CorrespondenceDefinition()
    correspondence.derive_model(
        crosswalk=crosswalk(known, by_label("label", "track_feature", "feature")), release="2026-12", field=field
    )
    return correspondence


def level(mapping) -> str:
    """The level a proposed mapping matched at, read back from its preprocessing."""
    return next(match.value for match in TermMatch if match.preprocessing == mapping.preprocessing)


class TestProposed:
    def test_each_label_at_the_level_its_key_names(self, lists):  # noqa: F811
        proposal = qd.CorrespondenceDefinition()
        proposal.propose_model(
            correspondence=derived(lists),
            source_terms=b_labels("Feature type"),
            release="2027-01",
            match="punctuation",
            source=KEPT,
        )
        found = {m.subjectLabel: {"term": m.objectId, "matches": level(m)} for m in proposal.get.mappings}
        assert found == {label: kept for label, kept in KEY["proposals"].items() if kept}

    @pytest.mark.parametrize("match", list(TermMatch))
    def test_no_level_beyond_the_one_declared(self, lists, match):  # noqa: F811
        proposal = qd.CorrespondenceDefinition()
        proposal.propose_model(
            correspondence=derived(lists),
            source_terms=b_labels("Feature type"),
            release="2027-01",
            match=match,
            source=KEPT,
        )
        allowed = list(TermMatch)[: list(TermMatch).index(match) + 1]
        expected = {label for label, kept in KEY["proposals"].items() if kept and TermMatch(kept["matches"]) in allowed}
        assert {m.subjectLabel for m in proposal.get.mappings} == expected

    def test_a_lexical_match_citing_what_it_matched(self, lists):  # noqa: F811
        given = derived(lists)
        proposal = qd.CorrespondenceDefinition()
        proposal.propose_model(
            correspondence=given, source_terms=["Gene"], release="2027-01", match="case", source=KEPT
        )
        (mapping,) = proposal.get.mappings
        assert (mapping.matchString, mapping.preprocessing) == ("gene", ["semapv:CaseNormalization"])
        assert mapping.reason.justification == "semapv:LexicalMatching"
        assert mapping.reason.reference == given.reference(source=KEPT)
        assert proposal.get.object == given.get.object and proposal.get.subject is None

    def test_each_mapping_its_own_reason(self, lists):  # noqa: F811
        proposal = qd.CorrespondenceDefinition()
        proposal.propose_model(
            correspondence=derived(lists), source_terms=["mRNA", "exon"], release="2027-01", source=KEPT
        )
        taken, other = proposal.get.mappings
        taken.reason.justification = "semapv:ManualMappingCuration"
        assert other.reason.justification == "semapv:LexicalMatching"

    def test_left_out_reported_with_their_cells(self, lists):  # noqa: F811
        proposal = qd.CorrespondenceDefinition()
        labels = b_labels("Feature type")
        (finding,) = proposal.propose_model(
            correspondence=derived(lists), source_terms=labels, release="2027-01", match="punctuation", source=KEPT
        )
        left = [label for label, kept in KEY["proposals"].items() if kept is None]
        assert (finding.code, finding.kind, finding.count) == (
            "term-unmatched",
            "fact",
            sum(labels[label] for label in left),
        )
        assert all(f"`{label}`" in finding.message for label in left)

    def test_mixed_evidence_proposes_none(self):
        mixed = FEATURES | {
            "mappings": [*FEATURES["mappings"], {"subjectLabel": "Gene", "objectId": f"{SO}SO_0000234"}]
        }
        proposal = qd.CorrespondenceDefinition()
        (finding,) = proposal.propose_model(
            correspondence=qd.CorrespondenceDefinition(source=mixed),
            source_terms=["GENE", "Gene"],
            release="2027-01",
            match="case",
        )
        assert (finding.code, finding.kind) == ("term-mixed", "warning") and "`GENE`" in finding.message
        assert [(m.subjectLabel, m.objectId) for m in proposal.get.mappings] == [("Gene", f"{SO}SO_0000234")]

    def test_no_term_found_proposed_as_it_is_mapped(self):
        proposal = qd.CorrespondenceDefinition()
        proposal.propose_model(
            correspondence=qd.CorrespondenceDefinition(source=FEATURES),
            source_terms=["Assembly gap"],
            release="2027-01",
            match="case",
        )
        assert [m.objectId for m in proposal.get.mappings] == ["sssom:NoTermFound"]

    def test_columns_across_the_two_releases_none(self, lists):  # noqa: F811
        proposal = qd.CorrespondenceDefinition()
        definition = source_b()
        schema = qd.SchemaDefinition()
        schema.derive_model(data=definition.get)
        headers = [field.name for field in schema.fields.get_all()]
        (finding,) = proposal.propose_model(
            correspondence=derived(lists, field=None),
            source_terms=headers,
            release="2027-01",
            match="punctuation",
            source=KEPT,
        )
        assert proposal.get.mappings == [] and finding.code == "term-unmatched"
        assert set(headers) == set(KEY["column_proposals"])

    def test_a_column_by_its_field_name_after_punctuation(self, lists):  # noqa: F811
        given = derived(lists, field=None)
        proposal = qd.CorrespondenceDefinition()
        proposal.propose_model(
            correspondence=given, source_terms=["Track_"], release="2027-01", match="punctuation", source=KEPT
        )
        (mapping,) = proposal.get.mappings
        assert (mapping.objectLabel, mapping.matchString) == ("track", "track")

    def test_private_needs_its_source(self, lists):  # noqa: F811
        with pytest.raises(ValueError, match="whyqd:reference-source"):
            qd.CorrespondenceDefinition().propose_model(
                correspondence=derived(lists), source_terms=["gene"], release="1"
            )


FEATURE_KEY = json.loads((DIRECTORY.parent / "term-lists" / "key.json").read_text(encoding="utf-8"))
CITING = "CATEGORISE > 'track_feature' < 'feature'"


def features(known: dict, mappings: list[dict] | None = None) -> qd.CorrespondenceDefinition:
    """Source a's features to SO, as derived from the term-lists example's own crosswalk, or with `mappings` instead;
    `known` the term lists, as the `lists` fixture gives them."""
    derived = qd.CorrespondenceDefinition()
    derived.derive_model(
        crosswalk=crosswalk(known, by_label("label", "track_feature", "feature")),
        release="2026-12",
        field="track_feature",
    )
    if mappings is not None:
        derived.set(
            correspondence=derived.get.model_copy(update={"mappings": [qd.models.MappingModel(**m) for m in mappings]})
        )
    return derived


def citing(known: dict, correspondence: qd.CorrespondenceDefinition, held, monkeypatch) -> qd.CrosswalkDefinition:
    """Source a's crosswalk categorising its features by `correspondence`, held under `held`."""
    monkeypatch.setattr("whyqd.parsers.reference.settings.WHYQD_STORE", str(held))
    correspondence.store()
    action = {
        "script": CITING,
        "correspondence": correspondence.reference(source="correspondences/features.correspondence"),
    }
    return crosswalk(known, [action])


def run(built: qd.CrosswalkDefinition) -> qd.TransformDefinition:
    transform = qd.TransformDefinition(crosswalk=built, data_source=data_source())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        transform.process()
    return transform


class TestCiting:
    def test_a_run_writes_as_actions_written_out(self, lists, tmp_path, monkeypatch):  # noqa: F811
        transform = run(citing(lists, features(lists), tmp_path, monkeypatch))
        rows = DataSourceParser().get(source=data_source())["feature"].to_list()
        assert transform.data["track_feature"].to_list() == [FEATURE_KEY["terms"]["track_feature"][r] for r in rows]

    def test_recorded_and_saved_as_one_action(self, lists, tmp_path, monkeypatch):  # noqa: F811
        cited = features(lists)
        built = citing(lists, cited, tmp_path, monkeypatch)
        assert run(built).get.references[-1].checksum == cited.checksum
        saved = json.loads(built.get_json())["actions"]
        assert [s["script"] for s in saved][1:] == [CITING]

    def test_an_uncovered_label_halts(self, lists, tmp_path, monkeypatch):  # noqa: F811
        mappings = [m.model_dump() for m in features(lists).get.mappings if m.subjectLabel != "CDS"]
        built = citing(lists, features(lists, mappings), tmp_path, monkeypatch)
        with pytest.raises(
            ValueError, match=r"Field `feature` has source terms .*: `CDS`, in 1 cell\..*whyqd:term-unmapped"
        ):
            run(built)

    def test_no_term_found_writes_nothing(self, lists, tmp_path, monkeypatch):  # noqa: F811
        mappings = [
            m.model_dump() | ({"objectId": "sssom:NoTermFound"} if m.subjectLabel == "CDS" else {})
            for m in features(lists).get.mappings
        ]
        transform = run(citing(lists, features(lists, mappings), tmp_path, monkeypatch))
        rows = DataSourceParser().get(source=data_source())["feature"].to_list()
        assert transform.data["track_feature"].to_list()[rows.index("CDS")] is None

    def test_a_label_to_several_terms_refused(self, lists, tmp_path, monkeypatch):  # noqa: F811
        mappings = [m.model_dump() for m in features(lists).get.mappings]
        mappings.append({"subjectLabel": "gene", "objectId": f"{SO}SO_0000234"})
        with pytest.raises(ValueError, match="whyqd:correspondence-several"):
            citing(lists, features(lists, mappings), tmp_path, monkeypatch)

    def test_another_list_refused(self, lists, tmp_path, monkeypatch):  # noqa: F811
        other = features(lists)
        other.set(correspondence=other.get.model_copy(update={"object": lists["formats"].reference()}))
        with pytest.raises(ValueError, match="whyqd:correspondence-mismatched"):
            citing(lists, other, tmp_path, monkeypatch)

    def test_a_term_list_without_its_checksum_is_the_error_reported(self, lists, tmp_path, monkeypatch):  # noqa: F811
        written = features(lists)
        onto = written.get.object.model_copy(update={"checksum": None})
        written.set(correspondence=written.get.model_copy(update={"object": onto}))
        with pytest.raises(ValueError, match=r"without its checksum.*whyqd:correspondence-unpinned"):
            citing(lists, written, tmp_path, monkeypatch)

    def test_none_of_the_labels_refused(self, lists, tmp_path, monkeypatch):  # noqa: F811
        none = features(lists, [{"subjectLabel": "operon", "objectId": f"{SO}SO_0000704"}])
        with pytest.raises(ValueError, match="whyqd:correspondence-mismatched"):
            citing(lists, none, tmp_path, monkeypatch)

    def test_given_rather_than_held(self, lists):  # noqa: F811
        cited = features(lists)
        built = crosswalk(lists, [])
        reference = cited.reference(source="correspondences/features.correspondence")
        again = qd.CrosswalkDefinition(
            crosswalk=json.loads(built.get_json()), term_lists=lists.values(), correspondences=[cited]
        )
        again.actions.add(term={"script": CITING, "correspondence": reference.model_dump(mode="json")})
        assert again.validate()


class TestResolved:
    def without_cds(self, lists):  # noqa: F811
        mappings = [m.model_dump() for m in features(lists).get.mappings if m.subjectLabel != "CDS"]
        return features(lists, mappings)

    def test_uncovered_labels_as_data(self, lists, tmp_path, monkeypatch):  # noqa: F811
        built = citing(lists, self.without_cds(lists), tmp_path, monkeypatch)
        assert built.unmapped(data_source=data_source()) == {1: {"CDS": 1}}

    def test_diagnose_reports_them_before_a_run(self, lists, tmp_path, monkeypatch):  # noqa: F811
        built = citing(lists, self.without_cds(lists), tmp_path, monkeypatch)
        (found,) = [f for f in built.diagnose(data_source=data_source()).findings if f.code == "term-unmapped"]
        assert (found.kind, found.action) == ("error", 1)
        assert "Map each term" in found.message

    def test_mapped_cited_again_and_run(self, lists, tmp_path, monkeypatch):  # noqa: F811
        missing = self.without_cds(lists)
        built = citing(lists, missing, tmp_path, monkeypatch)
        (label,) = built.unmapped(data_source=data_source())[1]
        missing.add(mappings=[{"subjectLabel": label, "objectId": f"{SO}SO_0000316"}], release="2026-12-b")
        missing.store()
        (action,) = [s for s in built.actions.get_all() if s.correspondence]
        cited = missing.reference(source="correspondences/features.correspondence")
        built.actions.update(term=action.model_copy(update={"correspondence": cited}))
        assert built.unmapped(data_source=data_source()) == {}
        rows = DataSourceParser().get(source=data_source())["feature"].to_list()
        assert run(built).data["track_feature"].to_list() == [FEATURE_KEY["terms"]["track_feature"][r] for r in rows]

    def test_a_mapped_term_the_source_schema_does_not_list_is_an_error(self, lists, tmp_path, monkeypatch):  # noqa: F811
        built = citing(lists, features(lists), tmp_path, monkeypatch)
        (source,) = [f for f in built.schema_source.fields.get_all() if f.name == "feature"]
        source.constraints.category = [c for c in source.constraints.category if c.name != "CDS"]
        assert built.unmapped(data_source=data_source()) == {}
        assert built.unlisted(data_source=data_source()) == {"feature": {"CDS": 1}}
        (found,) = [f for f in built.diagnose(data_source=data_source()).findings if f.kind == "error"]
        assert (found.code, found.field, found.count) == ("term-unlisted", "feature", 1)
        with pytest.raises(ValueError, match=r"Field `feature` .*: `CDS`, in 1 cell\..*whyqd:term-unlisted"):
            run(built)

    def test_add_refuses_a_mapping_missing_a_side(self, lists):  # noqa: F811
        with pytest.raises(ValueError, match="whyqd:correspondence-unidentified"):
            features(lists).add(mappings=[{"subjectLabel": "operon"}])

    def test_add_holds_one_label_to_two_terms_an_action_refuses(self, lists, tmp_path, monkeypatch):  # noqa: F811
        two = features(lists)
        two.add(mappings=[{"subjectLabel": "gene", "objectId": f"{SO}SO_0000234"}])
        assert len(two.get.mappings) == len(features(lists).get.mappings) + 1
        with pytest.raises(ValueError, match="whyqd:correspondence-several"):
            citing(lists, two, tmp_path, monkeypatch)

    def test_add_replaces_a_proposed_mapping_until_it_is_reviewed(self, lists):  # noqa: F811
        proposed = qd.CorrespondenceDefinition()
        proposed.propose_model(correspondence=features(lists), source_terms=["gene", "CDS"], release="1", source="f")
        count = len(proposed.get.mappings)
        corrected = {"subjectLabel": "gene", "objectId": MappingModel.NO_TERM}
        proposed.add(mappings=[corrected], release="2")
        assert [m.target for m in proposed.get.mappings if m.subject == "gene"] == [MappingModel.NO_TERM]
        assert len(proposed.get.mappings) == count
        # Once reviewed, a mapping is a decision, and another is added beside it
        proposed.review(release="3")
        proposed.add(mappings=[{"subjectLabel": "CDS", "objectId": MappingModel.NO_TERM}], release="4")
        assert len([m for m in proposed.get.mappings if m.subject == "CDS"]) == 2


class TestSaved:
    def test_round_trips(self, tmp_path):
        features = qd.CorrespondenceDefinition(source=FEATURES)
        features.save(directory=tmp_path)
        again = qd.CorrespondenceDefinition(source=tmp_path / "lab_features_to_so.correspondence")
        assert again.checksum == features.checksum
        assert again.get.mappings[2].objectId == "sssom:NoTermFound"
