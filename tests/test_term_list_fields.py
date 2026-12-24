# SPDX-License-Identifier: BSD-3-Clause
import json
import warnings
from pathlib import Path

import pytest

import whyqd as qd
from whyqd.sources.datasource import DataSourceParser

DIRECTORY = Path(__file__).resolve().parent / "data" / "term-lists"
KEY = json.loads((DIRECTORY / "key.json").read_text(encoding="utf-8"))
EDAM = "http://edamontology.org/"
OBO = "http://purl.obolibrary.org/obo/"
FORMATS = [f"{EDAM}format_2305", f"{EDAM}format_2330", f"{EDAM}format_2333"]


def imported(name: str, **kwargs) -> qd.TermListDefinition:
    term_list = qd.TermListDefinition()
    term_list.derive_model(source=DIRECTORY / name, **kwargs)
    return term_list


@pytest.fixture(scope="module")
def lists() -> dict[str, qd.TermListDefinition]:
    return {"so": imported("so-2026-08-07.owl"), "formats": imported("edam-live.owl", roots=FORMATS)}


def destination(lists: dict, feature: dict | None = None, file_format: dict | None = None) -> dict:
    """The example's destination, `feature` and `file_format` adding to its two fields citing a list."""
    return {
        "name": "annotation tracks",
        "fields": [
            {"name": "track", "type": "string"},
            {
                "name": "track_feature",
                "type": "string",
                "termList": lists["so"].reference().model_dump(exclude_none=True),
                **(feature or {}),
            },
            {
                "name": "track_file_format",
                "type": "string",
                "termList": lists["formats"].reference().model_dump(exclude_none=True),
                **(file_format or {}),
            },
        ],
    }


def data_source():
    """The example's source: a lab's tracks, each feature and format in its own words."""
    definition = qd.DataSourceDefinition()
    definition.derive_model(source=DIRECTORY / "source.csv", mimetype="csv")
    return definition.get


def crosswalk(lists: dict, scripts: list[str], **fields) -> qd.CrosswalkDefinition:
    source = qd.SchemaDefinition()
    source.derive_model(data=data_source())
    df = DataSourceParser().get(source=data_source())
    for name in ("feature", "format"):
        source.fields.set_categories(name=name, terms=df)
    built = qd.CrosswalkDefinition()
    built.set(
        schema_source=source,
        schema_destination=qd.SchemaDefinition(source=destination(lists, **fields), term_lists=lists.values()),
    )
    built.actions.add_multi(terms=["RENAME > 'track' < ['track']", *scripts])
    return built


def by_label(scripts_for: str, field: str, source: str) -> list[str]:
    """An action for each source label, naming its term in the key by the form asked for."""
    named = {"label": lambda t: t.label, "code": lambda t: t.code, "iri": lambda t: t.iri}[scripts_for]
    return [
        f"CATEGORISE > '{field}'::'{named(term)}' < '{source}'::['{label}']"
        for label, iri in KEY["terms"][field].items()
        for term in [TERMS[iri]]
    ]


TERMS = {t.iri: t for name in ("so-2026-08-07.owl",) for t in imported(name).get.terms}


class TestResolved:
    def test_a_field_takes_its_lists_terms(self, lists):
        schema = qd.SchemaDefinition(source=destination(lists), term_lists=lists.values())
        categories = schema.get.fields[1].constraints.category
        assert {c.iri for c in categories} == {t.iri for t in lists["so"].get.terms}
        assert schema.term_lists["track_feature"].release == lists["so"].get.release

    def test_one_term_one_identity_at_every_load(self, lists):
        first = qd.SchemaDefinition(source=destination(lists), term_lists=lists.values())
        second = qd.SchemaDefinition(source=destination(lists), term_lists=lists.values())
        assert [c.uuid for c in first.get.fields[1].constraints.category] == [
            c.uuid for c in second.get.fields[1].constraints.category
        ]

    def test_retired_without_label_named_by_its_iri(self, lists):
        schema = qd.SchemaDefinition(source=destination(lists), term_lists=lists.values())
        retired = schema.fields.get_category(name="track_feature", category=f"{OBO}SO_1000033")
        assert retired.name == f"{OBO}SO_1000033"

    def test_retired_with_another_terms_label_named_by_its_iri(self):
        """The EU's countries: `Belarus` is one term in use and one retired, and `Zaire` is two retired."""
        scheme = "http://publications.europa.eu/resource/authority/country"
        countries = imported("countries-20261209.rdf", iri=scheme, notation="ISO_3166_1_ALPHA_3")
        field = {"name": "country", "type": "string", "termList": countries.reference().model_dump(exclude_none=True)}
        schema = qd.SchemaDefinition(source={"name": "report", "fields": [field]}, term_lists=[countries])
        found = {c.iri.rpartition("/")[2]: c.name for c in schema.get.fields[0].constraints.category}
        assert (found["BLR"], found["BYS"]) == ("Belarus", f"{scheme}/BYS")
        assert (found["ZAR"], found["ZR0"]) == (f"{scheme}/ZAR", f"{scheme}/ZR0")
        # A retired term whose label no other has still has its label
        assert found["SUN"] == "Soviet Union"

    def test_two_terms_in_use_with_one_label_refused(self):
        terms = [{"code": "A", "label": "Relief"}, {"code": "B", "label": "Relief"}]
        reliefs = qd.TermListDefinition(source={"name": "reliefs", "release": "1", "terms": terms})
        reference = reliefs.reference(source="reliefs.termlist").model_dump(exclude_none=True)
        field = {"name": "relief", "type": "string", "termList": reference}
        with pytest.raises(ValueError, match="whyqd:category-repeated"):
            qd.SchemaDefinition(source={"name": "report", "fields": [field]}, term_lists=[reliefs])

    def test_found_by_label_code_or_iri(self, lists):
        schema = qd.SchemaDefinition(source=destination(lists), term_lists=lists.values())
        found = [schema.fields.get_category(name="track_feature", category=c) for c in ("gene", "SO:0000704")]
        found.append(schema.fields.get_category(name="track_feature", category=f"{OBO}SO_0000704"))
        assert len({c.uuid for c in found}) == 1

    def test_saved_by_citation_only(self, lists, tmp_path):
        schema = qd.SchemaDefinition(source=destination(lists), term_lists=lists.values())
        written = json.loads(schema.get_json())
        assert all("constraints" not in field for field in written["fields"][1:])
        assert written["fields"][1]["termList"]["checksum"] == lists["so"].checksum.model_dump()

    def test_held_copy_found_without_being_given(self, lists, tmp_path, monkeypatch):
        monkeypatch.setattr("whyqd.parsers.reference.settings.WHYQD_STORE", str(tmp_path))
        for term_list in lists.values():
            term_list.store()
        schema = qd.SchemaDefinition(source=destination(lists))
        assert len(schema.get.fields[2].constraints.category) == len(lists["formats"].get.terms)

    def test_missing_list_refused(self, lists, monkeypatch):
        monkeypatch.setattr("whyqd.parsers.reference.settings.WHYQD_STORE", "")
        with pytest.raises(ValueError, match="whyqd:reference-missing"):
            qd.SchemaDefinition(source=destination(lists))

    def test_inline_categories_refused(self, lists):
        schema = qd.SchemaDefinition(source=destination(lists), term_lists=lists.values())
        with pytest.raises(ValueError, match="whyqd:categories-from-list"):
            schema.fields.set_categories(name="track_feature", terms=["gene"])


class TestCrosswalk:
    @pytest.mark.parametrize("form", ["label", "code", "iri"])
    def test_actions_name_a_term_by_label_code_or_iri(self, lists, form):
        built = crosswalk(lists, by_label(form, "track_feature", "feature"))
        assert built.validate()

    def test_embedded_schema_saved_by_citation_and_reloaded(self, lists):
        built = crosswalk(lists, by_label("iri", "track_feature", "feature"))
        saved = json.loads(built.get_json())
        assert "constraints" not in saved["schemaDestination"]["fields"][1]
        again = qd.CrosswalkDefinition(crosswalk=saved, term_lists=lists.values())
        assert again.validate()


def output(built: qd.CrosswalkDefinition) -> qd.TransformDefinition:
    transform = qd.TransformDefinition(crosswalk=built, data_source=data_source())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        transform.process()
    return transform


def expected(part: str) -> list[str]:
    """Each source row's feature as the key's term, by the part named."""
    features = DataSourceParser().get(source=data_source())["feature"].to_list()
    return [getattr(TERMS[KEY["terms"]["track_feature"][label]], part) for label in features]


class TestWritten:
    @pytest.mark.parametrize("form", [None, "iri", "code", "label"])
    def test_a_cell_holds_its_fields_term_value(self, lists, form):
        feature = {"termValue": form} if form else {}
        built = crosswalk(lists, by_label("label", "track_feature", "feature"), feature=feature)
        transform = output(built)
        assert transform.data["track_feature"].to_list() == expected(form or "iri")
        assert "value-unlisted" not in [f.code for f in transform.report.findings]

    def test_a_label_copied_where_the_iri_is_written_is_unlisted(self, lists):
        transform = output(crosswalk(lists, ["RENAME > 'track_feature' < ['feature']"]))
        (found,) = [f for f in transform.report.findings if f.code == "value-unlisted"]
        assert (found.field, found.count) == ("track_feature", transform.data.height)

    def test_a_code_the_term_lacks_refused_as_the_crosswalk_loads(self, lists):
        script = f"CATEGORISE > 'track_file_format'::'{EDAM}format_1975' < 'format'::['GFF3']"
        with pytest.raises(ValueError, match="whyqd:term-value-missing"):
            crosswalk(lists, [script], file_format={"termValue": "code"})

    def test_a_default_is_the_lists_term(self, lists):
        built = crosswalk(
            lists,
            by_label("label", "track_feature", "feature")[:1],
            feature={"constraints": {"default": {"name": "SO:0000147"}}},
        )
        written = output(built).data["track_feature"].to_list()
        assert set(written) == {f"{OBO}SO_0000704", f"{OBO}SO_0000147"}

    def test_a_default_saved_by_name_and_reloaded(self, lists):
        schema = qd.SchemaDefinition(
            source=destination(lists, feature={"constraints": {"default": {"name": f"{OBO}SO_0000147"}}}),
            term_lists=lists.values(),
        )
        saved = json.loads(schema.get_json())["fields"][1]["constraints"]["default"]
        assert set(saved) == {"uuid", "name"} and saved["name"] == "exon"
        again = qd.SchemaDefinition(source=json.loads(schema.get_json()), term_lists=lists.values())
        assert again.get.fields[1].constraints.default.iri == f"{OBO}SO_0000147"

    def test_a_default_the_list_lacks_refused(self, lists):
        with pytest.raises(ValueError, match="whyqd:default-unknown"):
            qd.SchemaDefinition(
                source=destination(lists, feature={"constraints": {"default": {"name": "exxon"}}}),
                term_lists=lists.values(),
            )

    def test_a_default_without_the_code_asked_refused(self, lists):
        with pytest.raises(ValueError, match="whyqd:term-value-missing"):
            qd.SchemaDefinition(
                source=destination(
                    lists, file_format={"termValue": "code", "constraints": {"default": {"name": "GFF3"}}}
                ),
                term_lists=lists.values(),
            )


class TestRecorded:
    @pytest.fixture
    def saved(self, lists, tmp_path, monkeypatch) -> dict:
        """A transform over the example saved, its lists held in a folder of their own."""
        held = tmp_path / "held"
        monkeypatch.setattr("whyqd.parsers.reference.settings.WHYQD_STORE", str(held))
        paths = {name: term_list.store() for name, term_list in lists.items()}
        transform = output(crosswalk(lists, by_label("iri", "track_feature", "feature")))
        transform.save(directory=tmp_path, mimetype="parquet")
        return {
            "paths": paths,
            "transform": tmp_path / f"{transform.get.name}.transform",
            "output": transform.get.dataDestination.path,
            "references": transform.get.references,
        }

    def validate(self, saved: dict, **kwargs) -> bool:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return qd.TransformDefinition().validate(
                transform=saved["transform"], data_destination=saved["output"], **kwargs
            )

    def test_a_run_records_each_list_cited(self, lists, saved):
        assert saved["references"] == [lists["so"].reference(), lists["formats"].reference()]

    def test_validated_by_its_held_lists(self, saved):
        assert self.validate(saved)

    def test_validated_by_its_lists_given(self, lists, saved, monkeypatch):
        monkeypatch.setattr("whyqd.parsers.reference.settings.WHYQD_STORE", "")
        assert self.validate(saved, term_lists=lists.values())

    def test_a_held_copy_changed_refused(self, saved):
        path = saved["paths"]["so"]
        changed = json.loads(path.read_text(encoding="utf-8"))
        changed["terms"][0]["label"] = "relabelled"
        path.write_text(json.dumps(changed), encoding="utf-8")
        with pytest.raises(ValueError, match="whyqd:reference-changed"):
            self.validate(saved)

    def test_a_held_copy_gone_refused(self, saved):
        saved["paths"]["formats"].unlink()
        with pytest.raises(ValueError, match="whyqd:reference-missing"):
            self.validate(saved)

    def test_a_record_edited_refused(self, saved):
        written = json.loads(saved["transform"].read_text(encoding="utf-8"))
        written["references"] = written["references"][:1]
        saved["transform"].write_text(json.dumps(written), encoding="utf-8")
        with pytest.raises(ValueError, match="whyqd:references-unrecorded"):
            self.validate(saved)


class TestRetired:
    def run(self, lists, *, strict: bool = False) -> qd.TransformDefinition:
        built = crosswalk(lists, by_label("iri", "track_feature", "feature"))
        transform = qd.TransformDefinition(crosswalk=built, data_source=data_source())
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            transform.process(strict=strict)
        return transform

    def test_assigning_a_retired_term_warns(self, lists):
        transform = self.run(lists)
        found = [f for f in transform.report.findings if f.code == "term-deprecated"]
        assert len(found) == 1
        assert f"{OBO}SO_0000167" in found[0].message

    def test_a_fault_under_strict(self, lists):
        with pytest.raises(qd.ConformanceError) as halted:
            self.run(lists, strict=True)
        assert any(f.code == "term-deprecated" for f in halted.value.report.findings)
