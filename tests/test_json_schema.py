# SPDX-License-Identifier: BSD-3-Clause
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

import whyqd as qd
from whyqd.config.settings import settings
from whyqd.parsers.format import FormatParser

from tests import test_definition_slots as slots
from tests.test_definition_slots import held_reliefs  # noqa: F401 (a fixture, found by its name)

DIRECTORY = Path(__file__).resolve().parent / "data"
FORMATS = FormatParser()
KINDS = {
    ".schema": ("schema", qd.SchemaDefinition, "source"),
    ".crosswalk": ("crosswalk", qd.CrosswalkDefinition, "crosswalk"),
    ".data": ("datasource", qd.DataSourceDefinition, "source"),
}
DEFINITIONS = sorted(p for p in DIRECTORY.iterdir() if p.suffix.lower() in KINDS)


def validator(kind: str, format: str | None = None) -> Draft202012Validator:
    schema = FORMATS.json_schema(kind=kind, format=format)
    return Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)


def errors(kind: str, definition: dict, format: str | None = None) -> list[str]:
    return [f"{e.json_path}: {e.message}" for e in validator(kind, format).iter_errors(definition)]


def as_list(definition: dict | list[dict]) -> list[dict]:
    return definition if isinstance(definition, list) else [definition]


class TestJsonSchemas:
    @pytest.mark.parametrize("kind", list(FORMATS.KINDS))
    def test_current_in_step_with_the_models(self, kind):
        assert FORMATS.json_schema(kind=kind) == FORMATS.generate_json_schema(kind=kind), (
            "The models changed: regenerate with `FormatParser().save_json_schemas()` and review the difference."
        )

    @pytest.mark.parametrize(
        "kind, format",
        [
            (kind, format)
            for format in settings.FORMAT_VERSIONS
            for kind in FORMATS.KINDS
            if not (format == "1.x" and kind in FORMATS.CURRENT_ONLY)
        ],
    )
    def test_valid_and_identified(self, kind, format):
        schema = FORMATS.json_schema(kind=kind, format=format)
        Draft202012Validator.check_schema(schema)
        assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
        assert schema["$id"] == f"https://w3id.org/whyqd/formats/{format}/{kind}.json"

    def test_unknown_kind_refused(self):
        with pytest.raises(ValueError, match="`method` is not a kind"):
            FORMATS.json_schema(kind="method")

    def test_unknown_format_refused(self):
        with pytest.raises(ValueError, match="`1.5`"):
            FORMATS.json_schema(kind="schema", format="1.5")

    def test_term_list_has_no_1x_schema(self):
        with pytest.raises(ValueError, match="whyqd:format-1x-refused"):
            FORMATS.json_schema(kind="termlist", format="1.x")


class TestTermList:
    LIST = {
        "name": "EDAM formats",
        "iri": "http://edamontology.org",
        "release": "1.25-20260626T1230Z",
        "origin": {
            "location": "http://edamontology.org/EDAM_1.25.owl",
            "mime": "application/rdf+xml",
            "checksums": [{"algorithm": "BLAKE2b-512", "checksumValue": "cd" * 64, "content": "bytes"}],
        },
        "roots": ["http://edamontology.org/format_1915"],
        "terms": [
            {"iri": "http://edamontology.org/format_1975", "code": "format_1975", "label": "GFF3"},
            {
                "iri": "http://edamontology.org/format_3700",
                "label": "Tabix index file format",
                "deprecated": True,
                "replacedBy": ["http://edamontology.org/format_3616"],
            },
        ],
    }

    def test_saved_as_2_0(self):
        written = FORMATS.write(model=qd.models.TermListModel(**self.LIST))
        assert errors("termlist", written) == []
        assert written["terms"][1]["replacedBy"] == ["http://edamontology.org/format_3616"]

    def test_1x_save_refused(self):
        with pytest.raises(ValueError, match="whyqd:format-1x-refused"):
            FORMATS.write(model=qd.models.TermListModel(**self.LIST), format="1.x")

    @pytest.mark.parametrize(
        "terms, code",
        [
            ([{"label": "GFF3", "code": "format_1975"}], "term-list-unidentified"),
            ([{"iri": "http://edamontology.org/format_1975", "label": "GFF3"}] * 2, "term-list-repeated"),
        ],
    )
    def test_terms_identified_once(self, terms, code):
        with pytest.raises(ValueError, match=f"whyqd:{code}"):
            qd.models.TermListModel(**self.LIST | {"terms": terms})

    def test_private_terms_by_code(self):
        private = self.LIST | {"iri": None, "terms": [{"code": "EPR", "label": "Empty property relief"}]}
        assert qd.models.TermListModel(**private).terms[0].identifier == "EPR"


class TestCorrespondence:
    SO = "http://purl.obolibrary.org/obo/"
    PINNED = {
        "source": "http://purl.obolibrary.org/obo/so.owl",
        "version": "2026-08-07",
        "checksum": {"algorithm": "BLAKE2b-512", "checksumValue": "ab" * 64, "content": "definition"},
    }
    CORRESPONDENCE = {
        "name": "lab features to SO",
        "release": "2026-12",
        "object": PINNED,
        "mappings": [
            {"subjectLabel": "protein coding gene", "objectId": f"{SO}SO_0001217"},
            {
                "subjectLabel": "BRAKER2 prediction",
                "predicate": "skos:broadMatch",
                "objectId": f"{SO}SO_0000704",
                "reason": {"comment": "A gene predictor's output", "confidence": 0.8},
            },
            {"subjectLabel": "assembly gap", "objectId": "sssom:NoTermFound"},
        ],
    }

    def test_saved_as_2_0(self):
        written = FORMATS.write(model=qd.models.CorrespondenceModel(**self.CORRESPONDENCE))
        assert errors("correspondence", written) == []
        assert written["mappings"][2]["objectId"] == qd.models.MappingModel.NO_TERM

    def test_a_mapping_is_exact_and_curated_by_default(self):
        mapping = qd.models.CorrespondenceModel(**self.CORRESPONDENCE).mappings[0]
        assert (mapping.predicate, mapping.reason.justification) == ("skos:exactMatch", "semapv:ManualMappingCuration")

    def test_1x_save_refused(self):
        with pytest.raises(ValueError, match="whyqd:format-1x-refused"):
            FORMATS.write(model=qd.models.CorrespondenceModel(**self.CORRESPONDENCE), format="1.x")

    def test_has_no_1x_schema(self):
        with pytest.raises(ValueError, match="whyqd:format-1x-refused"):
            FORMATS.json_schema(kind="correspondence", format="1.x")

    @pytest.mark.parametrize("mapping", [{"objectId": f"{SO}SO_0000704"}, {"subjectLabel": "gene"}])
    def test_a_mapping_names_both_sides(self, mapping):
        with pytest.raises(ValueError, match="whyqd:correspondence-unidentified"):
            qd.models.CorrespondenceModel(**self.CORRESPONDENCE | {"mappings": [mapping]})

    def test_a_field_as_object_by_its_name(self):
        columns = self.CORRESPONDENCE | {"mappings": [{"subjectLabel": "Feature type", "objectLabel": "track_feature"}]}
        assert qd.models.CorrespondenceModel(**columns).mappings[0].target == "track_feature"


class TestStoredDefinitions:
    @pytest.mark.parametrize("path", DEFINITIONS, ids=lambda p: p.name)
    def test_1x_as_stored(self, path):
        kind = KINDS[path.suffix.lower()][0]
        for definition in as_list(json.loads(path.read_text(encoding="utf-8"))):
            assert errors(kind, definition, "1.x") == []

    @pytest.mark.parametrize("path", DEFINITIONS, ids=lambda p: p.name)
    def test_saved_as_2_0(self, path):
        kind, definition, keyword = KINDS[path.suffix.lower()]
        for written in as_list(json.loads(definition(**{keyword: path}).get_json())):
            assert errors(kind, written) == []

    @pytest.mark.parametrize("path", DEFINITIONS, ids=lambda p: p.name)
    def test_saved_as_1x(self, path):
        kind, definition, keyword = KINDS[path.suffix.lower()]
        for written in as_list(json.loads(definition(**{keyword: path}).get_json(format="1.x"))):
            assert errors(kind, written, "1.x") == []

    def test_run_transform_as_2_0(self):
        transform = qd.TransformDefinition(
            crosswalk=DIRECTORY / "test_crosswalk.crosswalk", data_source=DIRECTORY / "raw_E06000044_014_0.data"
        )
        transform.process()
        assert errors("transform", json.loads(transform.get_json())) == []

    def test_every_new_part_as_2_0(self, held_reliefs):
        source = slots.data_source(dialect=slots.DIALECT, profile=slots.PROFILE)
        assert errors("datasource", json.loads(qd.DataSourceDefinition(source=source).get_json())) == []
        steps = {slots.RENAME: {"reason": slots.REASON}, slots.CATEGORISE: slots.CITING}
        crosswalk = slots.crosswalk(steps=steps, termList=slots.PINNED, termValue="code", code="EPR")
        crosswalk["schemaSource"]["fields"][0] |= {"type": "number", "policy": slots.POLICIES[0]}
        crosswalk["schemaDestination"] |= {"title": slots.TITLES, "description": slots.TITLES}
        crosswalk["schemaDestination"]["fields"][slots.CATEGORY]["constraints"]["enum"][0]["title"] = slots.TITLES
        assert errors("crosswalk", json.loads(qd.CrosswalkDefinition(crosswalk=crosswalk).get_json())) == []

    def test_a_currency_valid(self):
        written = json.loads(qd.SchemaDefinition(source=slots.with_currency("GBP")).get_json())
        assert errors("schema", written) == []
        written["fields"][0]["currency"] = "gbp"
        assert errors("schema", written)

    def test_a_malformed_language_tag_fails(self):
        written = json.loads(qd.SchemaDefinition(source=DIRECTORY / "test_schema.schema").get_json())
        assert errors("schema", written | {"title": {"en_GB": "Rates"}})
        assert errors("schema", written | {"title": {}})

    def test_wrong_format_version_fails(self):
        written = json.loads(qd.SchemaDefinition(source=DIRECTORY / "test_schema.schema").get_json())
        assert errors("schema", written | {"formatVersion": "3.0"})
        written.pop("formatVersion")
        assert errors("schema", written)


CONTEXT = FORMATS.context_iri(version=settings.FORMAT_CURRENT)
SCHEMA = DIRECTORY / "test_schema.schema"


class TestContext:
    def test_saved_naming_its_context_first(self):
        written = json.loads(qd.SchemaDefinition(source=SCHEMA).get_json())
        assert next(iter(written.items())) == (FormatParser.CONTEXT, CONTEXT)
        assert errors("schema", written) == []

    def test_saved_as_1x_naming_none(self):
        assert FormatParser.CONTEXT not in json.loads(qd.SchemaDefinition(source=SCHEMA).get_json(format="1.x"))

    def test_read_back_as_written(self):
        written = json.loads(qd.SchemaDefinition(source=SCHEMA).get_json())
        assert json.loads(qd.SchemaDefinition(source=written).get_json()) == written

    def test_read_without_one(self):
        written = json.loads(qd.SchemaDefinition(source=SCHEMA).get_json())
        written.pop(FormatParser.CONTEXT)
        assert qd.SchemaDefinition(source=written).get.name == "test_schema"

    @pytest.mark.parametrize(
        "context",
        [
            "https://example.org/context.jsonld",
            f"{FormatParser.JSON_SCHEMA_ROOT}/1.x/{FormatParser.CONTEXT_FILE}",
            [CONTEXT],
            {"name": "http://schema.org/name"},
        ],
    )
    def test_another_refused(self, context):
        written = json.loads(qd.SchemaDefinition(source=SCHEMA).get_json()) | {FormatParser.CONTEXT: context}
        with pytest.raises(ValueError, match=r"\[whyqd:context-foreign\]"):
            qd.SchemaDefinition(source=written)
        assert errors("schema", written)

    def test_any_on_a_1x_definition_refused(self):
        stored = json.loads(SCHEMA.read_text(encoding="utf-8")) | {FormatParser.CONTEXT: CONTEXT}
        with pytest.raises(ValueError, match=r"format, 1\.x, names none.*\[whyqd:context-foreign\]"):
            qd.SchemaDefinition(source=stored)

    @pytest.mark.parametrize("cited", [slots.RELIEFS, slots.RELIEF_LABELS], ids=["term list", "correspondence"])
    def test_out_of_a_cited_definitions_checksum(self, cited):
        saved = json.loads(cited.get_json())
        assert saved[FormatParser.CONTEXT] == CONTEXT
        assert type(cited)(source=saved).cite().checksum == cited.cite().checksum
