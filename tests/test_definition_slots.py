# SPDX-License-Identifier: BSD-3-Clause
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import whyqd as qd
from whyqd.crud import CRUDAction
from whyqd.models import ActionScriptModel
from whyqd.models.text import TextParser
from whyqd.parsers.format import FormatParser

DIRECTORY = Path(__file__).resolve().parent / "data"
DATA_SOURCE = DIRECTORY / "test_basildon_source.data"
SCHEMA = DIRECTORY / "test_schema.schema"

DIALECT = {
    "encoding": "windows-1252",
    "encodingMethod": "declared",
    "delimiter": ";",
    "quoteChar": None,
    "doubleQuote": False,
    "skipRows": 2,
    "headerRowCount": 0,
    "skipBlankRows": True,
    "trim": "start",
    "rowsPerRecord": [47, 1],
    "sheet": "Rates",
}
PROFILE = {
    "cellTypes": {"s": 98, "n": 2},
    "blank": 3,
    "whitespace": 1,
    "hardSpace": 4,
    "zeroWidth": 1,
    "control": 1,
    "dateLike": 5,
    "zeroPadded": 6,
}
POLICIES = [
    {"base": "decimal", "format": {"decimalChar": ",", "groupChar": ".", "pattern": "#.##0,00"}},
    {"base": "date", "format": "dd.MM.yy", "rules": {"yearStart": 1950, "cellFormats": {"d": "yyyy-dd-MM"}}},
    {"base": "boolean", "format": "Y|N", "rules": {"alternateFormats": ["Yes|No"]}},
]
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
GERMAN = {"decimalChar": ",", "groupChar": "."}
# Each policy a field of that type refuses, by the code that says so
MISFITS = [
    ("number", {"format": "dd.MM.yyyy"}, "policy-conflict"),
    ("number", {"base": "date"}, "policy-conflict"),
    ("number", {"rules": {"yearStart": 1950}}, "policy-conflict"),
    ("number", {"rules": {"alternateFormats": ["#.##0"]}}, "policy-conflict"),
    ("integer", {"base": "decimal"}, "policy-conflict"),
    ("integer", {"rules": {"percent": "%"}}, "policy-conflict"),
    ("integer", {"rules": {"nonFinite": True}}, "policy-conflict"),
    ("date", {"format": GERMAN}, "policy-conflict"),
    ("date", {"base": "decimal"}, "policy-conflict"),
    ("date", {"format": "yyyy-MM-dd", "rules": {"currency": ["£"]}}, "policy-conflict"),
    ("string", {"format": "dd.MM.yyyy"}, "policy-conflict"),
    ("string", {"rules": {"marks": ["#"]}}, "policy-conflict"),
    ("boolean", {"format": "Y"}, "policy-conflict"),
    ("boolean", {"format": "Y|N", "rules": {"alternateFormats": ["A|B|C"]}}, "policy-conflict"),
    ("date", {"format": "dd.MM.yy"}, "policy-year-start"),
    ("date", {"format": "dd.MM.yyyy", "rules": {"yearStart": 1950}}, "policy-year-start"),
    ("date", {"format": "d MMMM yyyy"}, "policy-names"),
    ("date", {"format": "d MMM yyyy"}, "policy-names"),
    ("date", {"format": "EEE d MM yyyy", "rules": {"monthNames": MONTHS}}, "policy-names"),
    ("date", {"format": "d MMM yyyy", "rules": {"language": "klingon"}}, "policy-names"),
    ("date", {"format": "d MMM yyyy", "rules": {"monthNames": MONTHS[:11]}}, "policy-names"),
    ("date", {"format": "d MMM yyyy", "rules": {"monthNames": [*MONTHS[:11], "Jan"]}}, "policy-names"),
    ("date", {"format": "d MMM yyyy", "rules": {"monthNames": ["Jan", "Ｊａｎ", *MONTHS[2:]]}}, "policy-names"),
    ("time", {"format": "h:mm a", "rules": {"dayPeriods": ["AM"]}}, "policy-names"),
    ("date", {"format": "dd/MM/yyyy HH:mm"}, "policy-pattern"),
    ("date", {"format": "MM/yyyy"}, "policy-pattern"),
    ("date", {"format": "dd/MM/yyyy GGG"}, "policy-pattern"),
    ("datetime", {"format": "yyyy-MM-dd HH:mm", "rules": {"zone": "Mars/Olympus"}}, "policy-zone"),
    ("date", {"format": "yyyy-MM-dd", "rules": {"zone": "UTC"}}, "policy-conflict"),
    ("time", {"rules": {"zone": "UTC"}}, "policy-conflict"),
    ("time", {"rules": {"serial": "excel-1900"}}, "policy-conflict"),
    ("number", {"rules": {"serial": "excel-1900"}}, "policy-conflict"),
    ("number", {"rules": {"cellFormats": {"n": "#,##0"}}}, "policy-conflict"),
    ("date", {"format": "dd/MM/yyyy", "rules": {"cellFormats": {"n": "yyyy-MM-dd"}}}, "policy-conflict"),
    ("duration", {"format": "H:mm", "rules": {"cellFormats": {"d": "H:mm"}}}, "policy-conflict"),
    ("month", {"format": "yyyy"}, "policy-pattern"),
    ("year", {"format": "MM/yyyy"}, "policy-pattern"),
    ("quarter", {"format": "'Q'Q"}, "policy-pattern"),
    ("datetime", {"format": "dd/MM/yyyy"}, "policy-pattern"),
    ("duration", {"format": "M 'months'"}, "policy-pattern"),
    ("duration", {"format": "y"}, "policy-pattern"),
    ("date", {"format": "dd/MM/yyyy", "rules": {"alternateFormats": ["MM/dd/yyyy"]}}, "policy-two-readings"),
    ("date", {"format": "yyyy-MM-dd", "rules": {"alternateFormats": ["yyyy-dd-MM"]}}, "policy-two-readings"),
    (
        "date",
        {"format": "dd.MM.yy", "rules": {"alternateFormats": ["dd.MM.y"], "yearStart": 1950}},
        "policy-two-readings",
    ),
    ("number", {"rules": {"negative": ["CR"]}}, "policy-negative-form"),
]
# A pattern as it may be typed, for Excel or Python's `strptime`, and as it is saved
TYPED = [
    ("date", "dd/mm/yyyy", "dd/MM/yyyy"),
    ("date", "DD/MM/YYYY", "dd/MM/yyyy"),
    ("date", "yyyy-mm-dd", "yyyy-MM-dd"),
    ("date", "%d/%m/%Y", "dd/MM/yyyy"),
    ("date", "yyyy-MM-DD", "yyyy-MM-dd"),
    ("date", "yyy-MM-dd", "y-MM-dd"),
    ("date", "[$-409]d/m/yyyy;@", "d/M/yyyy"),
    ("datetime", "dd/mm/yyyy hh:mm", "dd/MM/yyyy HH:mm"),
    ("datetime", "yyyy-MM-ddTHH:mm:ssZ", "yyyy-MM-dd'T'HH:mm:ss"),
    ("datetime", "yyyy-MM-dd'T'HH:mm:ss'Z'", "yyyy-MM-dd'T'HH:mm:ss"),
    ("datetime", "M/d/yyyy h:mm:ss AM/PM", "M/d/yyyy h:mm:ss a"),
    ("time", "HH:MM:SS", "HH:mm:ss"),
    ("time", "hh:mm:ss.000", "HH:mm:ss.S"),
    ("time", "h:mm", "H:mm"),
    ("duration", "[h]:mm", "H:mm"),
    ("duration", "m' min'", "m' min'"),
    ("month", "mm/yyyy", "MM/yyyy"),
    ("quarter", "yyyy'Q'Q", "yyyy'Q'Q"),
    ("date", "d 'de' MMM 'de' y", "d 'de' MMM 'de' y"),
]
FITS = [
    ("number", {"base": "decimal", "format": {"decimalChar": ",", "groupChar": ".", "pattern": "#,##,##0"}}),
    ("number", {"rules": {"currency": ["£", "¬£"], "marks": ["#"], "negative": ["(x)", "x CR"], "percent": "%"}}),
    ("number", {"rules": {"exponent": True, "nonFinite": True}}),
    ("integer", {"format": {"groupChar": ","}}),
    ("date", {"format": "dd/MM/yyyy", "rules": {"alternateFormats": ["yyyy-MM-dd"]}}),
    ("date", {"format": "d 'de' MMM 'de' y", "rules": {"language": "pt"}}),
    ("date", {"format": "d MMM yyyy", "rules": {"monthNames": MONTHS}}),
    ("time", {"format": "h:mm a", "rules": {"dayPeriods": ["vorm", "nachm"]}}),
    ("date", {"format": "'yy' dd.MM.yyyy"}),
    ("month", {"format": "yyyy-MM"}),
    ("date", {"format": "d/M/yyyy", "rules": {"alternateFormats": ["dd/MM/yyyy"]}}),
    ("duration", {"format": "H:mm"}),
    ("time", {"format": "HH:mm"}),
    ("number", {"base": "number"}),
]


def data_source(**parts) -> dict:
    """The stored data source, upgraded to 2.0 as a dict, with `parts` added to it and to its first column."""
    model = json.loads(qd.DataSourceDefinition(source=DATA_SOURCE).get_json())
    if "profile" in parts:
        model["columns"][0]["profile"] = parts.pop("profile")
    return model | parts


def schema(policy: dict, dtype: str | None = None) -> dict:
    model = json.loads(qd.SchemaDefinition(source=SCHEMA).get_json())
    bases = {"decimal": "number"}
    model["fields"][0]["type"] = dtype or bases.get(policy.get("base"), policy.get("base"))
    model["fields"][0]["policy"] = policy
    return model


def round_trip(kind, model: dict) -> dict:
    return json.loads(kind(**{"source": model}).get_json())


class TestDataSourceSlots:
    def test_dialect_round_trips(self):
        model = data_source(dialect=DIALECT)
        assert round_trip(qd.DataSourceDefinition, model)["dialect"] == DIALECT

    def test_dialect_defaults_left_out(self):
        model = data_source(dialect={"encoding": "utf-8", "trim": False, "headerRowCount": 1})
        assert round_trip(qd.DataSourceDefinition, model)["dialect"] == {}

    def test_profile_round_trips(self):
        model = data_source(profile=PROFILE)
        assert round_trip(qd.DataSourceDefinition, model)["columns"][0]["profile"] == PROFILE

    def test_absent_by_default(self):
        # A 1.x data source reads by the dialect its 1.x settings give, and gains nothing else
        written = round_trip(qd.DataSourceDefinition, data_source())
        stored = json.loads(DATA_SOURCE.read_text(encoding="utf-8"))
        assert written["dialect"] == FormatParser().dialect_1x(stored)
        assert all("profile" not in c for c in written["columns"])

    @pytest.mark.parametrize("parts", [{"dialect": DIALECT}, {"profile": PROFILE}], ids=["dialect", "profile"])
    def test_1x_save_refused(self, parts):
        definition = qd.DataSourceDefinition(source=data_source(**parts))
        with pytest.raises(ValueError, match=rf"`{next(iter(parts))}`.*1\.x does not support it"):
            definition.get_json(format="1.x")

    @pytest.mark.parametrize("dialect", [{"encodingMethod": "guessed"}, {"skipRows": -1}, {"trim": "middle"}], ids=str)
    def test_dialect_refuses_what_it_does_not_know(self, dialect):
        with pytest.raises(ValueError):
            qd.DataSourceDefinition(source=data_source(dialect=dialect))


class TestFieldPolicy:
    @pytest.mark.parametrize("policy", POLICIES, ids=lambda p: p["base"])
    def test_round_trips(self, policy):
        assert round_trip(qd.SchemaDefinition, schema(policy))["fields"][0]["policy"] == policy

    def test_1x_save_refused(self):
        definition = qd.SchemaDefinition(source=schema(POLICIES[0]))
        with pytest.raises(ValueError, match=r"`policy`.*1\.x does not support it"):
            definition.get_json(format="1.x")

    @pytest.mark.parametrize("dtype, policy", FITS, ids=lambda p: p if isinstance(p, str) else "")
    def test_fits_its_field(self, dtype, policy):
        assert round_trip(qd.SchemaDefinition, schema(policy, dtype))["fields"][0]["policy"] == policy

    @pytest.mark.parametrize("dtype, typed, saved", TYPED, ids=str)
    def test_a_pattern_saves_as_the_standard_writes_it(self, dtype, typed, saved):
        rules = {"language": "pt"} if "MMM" in typed else None
        written = round_trip(
            qd.SchemaDefinition, schema({"format": typed} | ({"rules": rules} if rules else {}), dtype)
        )
        assert written["fields"][0]["policy"]["format"] == saved

    @pytest.mark.parametrize("dtype, policy, code", MISFITS, ids=lambda p: p if isinstance(p, str) else "")
    def test_refused_when_declared(self, dtype, policy, code):
        with pytest.raises(ValueError, match=rf"\[whyqd:{code}\]"):
            qd.SchemaDefinition(source=schema(policy, dtype))

    @pytest.mark.parametrize(
        "policy",
        [{"rule": 1}, {"format": {"decimal": ","}}, {"rules": {"yearstart": 1950}}, {"rules": {"yearStart": 50}}],
        ids=str,
    )
    def test_unknown_or_impossible_refused(self, policy):
        with pytest.raises(ValueError):
            qd.SchemaDefinition(source=schema(policy, "date"))


class TestActionPolicy:
    DATE = {"format": "dd/MM/yyyy"}

    @pytest.mark.parametrize(
        "script, policy",
        [
            ("UNITE > 'date' < '/'::['day', 'month', 'year']", DATE),
            ("NEW > 'date' < ['01/04/2024']", DATE),
            ("SEPARATE > ['a', 'b'] < ';'::['c']", {"a": DATE, "b": {"format": "Y|N"}}),
        ],
        ids=lambda p: p.split()[0] if isinstance(p, str) else "",
    )
    def test_on_an_action_building_text(self, script, policy):
        CRUDAction().fits(script=ActionScriptModel(script=script, policy=policy))

    @pytest.mark.parametrize(
        "script, policy",
        [
            ("RENAME > 'a' < ['b']", DATE),
            ("CALCULATE > 'a' < [+ 'b', + 'c']", DATE),
            ("SEPARATE > ['a', 'b'] < ';'::['c']", DATE),
            ("UNITE > 'date' < '/'::['a', 'b']", {"date": DATE}),
        ],
        ids=["rename", "calculate", "separate-one", "unite-many"],
    )
    def test_refused_elsewhere(self, script, policy):
        with pytest.raises(ValueError, match=r"\[whyqd:policy-on-action\]"):
            CRUDAction().fits(script=ActionScriptModel(script=script, policy=policy))


CROSSWALK = DIRECTORY / "test_crosswalk.crosswalk"
REFERENCE = {"source": "https://example.org/reliefs", "version": "2026-04"}
# The relief categories `test_crosswalk.crosswalk` assigns, as a published list its field cites
RELIEF_TERMS = [
    "small_business",
    "rural",
    "charity",
    "enterprise_zone",
    "vacancy",
    "hardship",
    "retail",
    "discretionary",
    "exempt",
    "transitional",
    "other",
]
RELIEFS = qd.TermListDefinition(
    source={
        "name": "reliefs",
        "iri": REFERENCE["source"],
        "release": REFERENCE["version"],
        "terms": [{"iri": f"{REFERENCE['source']}/{t}", "code": t.upper(), "label": t} for t in RELIEF_TERMS],
    }
)
PINNED = RELIEFS.reference().model_dump(mode="json", exclude_none=True)
# Two of `Current Relief Type`'s labels mapped onto the relief list, for an action citing a correspondence
RELIEF_LABELS = qd.CorrespondenceDefinition(
    source={
        "name": "relief labels",
        "iri": "https://example.org/correspondences/reliefs",
        "release": REFERENCE["version"],
        "object": PINNED,
        "mappings": [
            {"subjectLabel": "Retail Discount", "objectId": f"{REFERENCE['source']}/retail"},
            {"subjectLabel": "Mandatory", "objectId": f"{REFERENCE['source']}/charity"},
        ],
    }
)
CITED = RELIEF_LABELS.reference().model_dump(mode="json", exclude_none=True)
CITING = {"script": "CATEGORISE > 'occupation_state_reliefs' < 'Current Relief Type'", "correspondence": CITED}


@pytest.fixture
def held_reliefs(tmp_path, monkeypatch):
    """The relief list held, so a crosswalk citing it loads, and the correspondence onto it, so an action citing that
    loads too."""
    monkeypatch.setattr("whyqd.parsers.reference.settings.WHYQD_STORE", str(tmp_path))
    RELIEFS.store()
    RELIEF_LABELS.store()


REASON = {
    "justification": "semapv:MappingReview",
    "comment": "Codes per the 2026 relief schedule",
    "author": ["orcid:0000-0002-1825-0097"],
    "date": "2026-10-26",
    "confidence": 0.9,
    "seeAlso": ["https://example.org/schedule"],
    "reference": REFERENCE,
}
CATEGORISE = 5
RENAME = 1
LISTED = 7


def crosswalk(**parts) -> dict:
    """The stored crosswalk, upgraded to 2.0 as a dict, with `parts` set on its actions by index."""
    model = json.loads(qd.CrosswalkDefinition(crosswalk=CROSSWALK).get_json())
    for index, part in parts.get("actions", {}).items():
        model["actions"][index] |= part
    for key in ("termList", "termValue"):
        if key in parts:
            model["schemaDestination"]["fields"][LISTED][key] = parts[key]
    for key in ("code", "iri"):
        if key in parts:
            model["schemaDestination"]["fields"][5]["constraints"]["enum"][0][key] = parts[key]
    return model


def round_trip_crosswalk(model: dict) -> dict:
    return json.loads(qd.CrosswalkDefinition(crosswalk=model).get_json())


class TestReasonsAndReferences:
    def test_reason_round_trips(self):
        written = round_trip_crosswalk(crosswalk(actions={RENAME: {"reason": REASON}}))
        assert written["actions"][RENAME]["reason"] == REASON

    def test_reason_justified_by_hand_by_default(self):
        written = round_trip_crosswalk(crosswalk(actions={RENAME: {"reason": {"comment": "Same column"}}}))
        assert qd.CrosswalkDefinition(crosswalk=written).get.actions[RENAME].reason.justification == (
            "semapv:ManualMappingCuration"
        )

    def test_confidence_bounded(self):
        with pytest.raises(ValueError):
            qd.CrosswalkDefinition(crosswalk=crosswalk(actions={RENAME: {"reason": {"confidence": 1.5}}}))

    def test_correspondence_round_trips(self, held_reliefs):
        written = round_trip_crosswalk(crosswalk(actions={CATEGORISE: CITING}, termList=PINNED))
        assert written["actions"][CATEGORISE] | {"uuid": None} == CITING | {"uuid": None}

    def test_correspondence_beside_terms_refused(self, held_reliefs):
        with pytest.raises(ValueError, match="whyqd:correspondence-and-terms"):
            qd.CrosswalkDefinition(
                crosswalk=crosswalk(actions={CATEGORISE: {"correspondence": CITED}}, termList=PINNED)
            )

    def test_correspondence_only_categorises(self):
        with pytest.raises(ValueError, match="whyqd:correspondence-not-categorise"):
            qd.CrosswalkDefinition(crosswalk=crosswalk(actions={RENAME: {"correspondence": PINNED}}))

    def test_correspondence_needs_its_checksum(self):
        with pytest.raises(ValueError, match="whyqd:correspondence-unpinned"):
            qd.CrosswalkDefinition(crosswalk=crosswalk(actions={CATEGORISE: {"correspondence": REFERENCE}}))

    def test_reference_needs_its_version(self):
        with pytest.raises(ValueError):
            qd.CrosswalkDefinition(crosswalk=crosswalk(termList={"source": REFERENCE["source"]}))

    def test_term_list_round_trips_by_its_citation(self, held_reliefs):
        written = round_trip_crosswalk(crosswalk(termList=PINNED, termValue="code"))
        field = written["schemaDestination"]["fields"][LISTED]
        assert (field["termList"], field["termValue"]) == (PINNED, "code")
        assert "enum" not in field.get("constraints", {})

    def test_code_and_iri_round_trip(self):
        iri = "https://example.org/reliefs/EPR"
        written = round_trip_crosswalk(crosswalk(code="EPR", iri=iri))
        category = written["schemaDestination"]["fields"][5]["constraints"]["enum"][0]
        assert (category["code"], category["iri"]) == ("EPR", iri)

    def test_term_list_needs_its_checksum(self):
        with pytest.raises(ValueError, match="whyqd:term-list-unpinned"):
            qd.CrosswalkDefinition(crosswalk=crosswalk(termList=REFERENCE))

    def test_term_value_needs_a_term_list(self):
        with pytest.raises(ValueError, match="whyqd:term-value-no-list"):
            qd.CrosswalkDefinition(crosswalk=crosswalk(termValue="iri"))

    @pytest.mark.parametrize(
        "parts, key",
        [
            ({"actions": {RENAME: {"reason": REASON}}}, "reason"),
            # An action citing a correspondence needs its field to cite a list, either refused first
            ({"actions": {CATEGORISE: CITING}, "termList": PINNED}, "(?:correspondence|termList)"),
            ({"termList": PINNED}, "termList"),
            ({"code": "EPR"}, "code"),
            ({"iri": "https://example.org/reliefs/EPR"}, "iri"),
        ],
        ids=lambda p: p if isinstance(p, str) else "",
    )
    def test_1x_save_refused(self, parts, key, held_reliefs):
        definition = qd.CrosswalkDefinition(crosswalk=crosswalk(**parts))
        with pytest.raises(ValueError, match=rf"`{key}`.*1\.x does not support it"):
            definition.get_json(format="1.x")


class TestRelease:
    def test_round_trips(self):
        model = crosswalk()
        model["schemaDestination"]["release"] = "2026 relief categories"
        assert round_trip_crosswalk(model)["schemaDestination"]["release"] == "2026 relief categories"

    def test_not_in_the_content_checksum(self):
        # The stored crosswalk hides its UUIDs, so each load mints new ones: label a copy of one load
        model = crosswalk()
        labelled = json.loads(json.dumps(model))
        labelled["schemaDestination"]["release"] = "2026 relief categories"
        checksums = [round_trip_crosswalk(m)["schemaDestination"]["checksums"] for m in (model, labelled)]
        assert checksums[0] == checksums[1]

    def test_1x_save_refused(self):
        model = crosswalk()
        model["schemaDestination"]["release"] = "2026 relief categories"
        with pytest.raises(ValueError, match=r"`release`.*1\.x does not support it"):
            qd.CrosswalkDefinition(crosswalk=model).get_json(format="1.x")


TITLES = {"en": "Business rates", "cy": "Ardrethi busnes", "de-CH": "Geschäftssteuern"}
CATEGORY = 5


class TestText:
    @pytest.mark.parametrize("text", [TITLES, "Business rates"])
    def test_title_and_description_round_trip(self, text):
        model = json.loads(qd.SchemaDefinition(source=SCHEMA).get_json()) | {"title": text, "description": text}
        model["fields"][0] |= {"title": text, "description": text}
        written = round_trip(qd.SchemaDefinition, model)
        assert (written["title"], written["description"]) == (text, text)
        assert (written["fields"][0]["title"], written["fields"][0]["description"]) == (text, text)

    def test_a_category_titled_in_several_languages(self):
        model = crosswalk()
        category = model["schemaDestination"]["fields"][CATEGORY]["constraints"]["enum"][0]
        category["title"] = TITLES
        written = round_trip_crosswalk(model)["schemaDestination"]["fields"][CATEGORY]["constraints"]["enum"][0]
        assert (written["name"], written["title"]) == (category["name"], TITLES)

    @pytest.mark.parametrize(
        "tag",
        [
            "en",
            "EN-gb",
            "zh-Hant-TW",
            "es-419",
            "de-CH-1901",
            "sl-rozaj-biske",
            "en-US-x-twain",
            "x-local",
            "i-klingon",
        ],
    )
    def test_well_formed_tag_read(self, tag):
        assert TextParser().read({tag: "Rates"}) == {tag: "Rates"}

    @pytest.mark.parametrize("tag", ["", "e", "en_GB", "en-", "-en", "123", "en--GB", "x", "en-abcdefghi", "i-unknown"])
    def test_malformed_tag_read_refused(self, tag):
        with pytest.raises(ValueError, match=r"\[whyqd:language-tag\]"):
            TextParser().read({tag: "Rates"})

    @pytest.mark.parametrize("text", [{}, {"en_GB": "Rates"}, {"en-": "Rates"}, {"e": "Rates"}])
    def test_malformed_tag_refused(self, text):
        model = json.loads(qd.SchemaDefinition(source=SCHEMA).get_json()) | {"title": text}
        with pytest.raises(ValueError, match=r"\[whyqd:language-tag\]"):
            qd.SchemaDefinition(source=model)

    def test_1x_save_of_a_map_refused(self):
        model = json.loads(qd.SchemaDefinition(source=SCHEMA).get_json())
        model["fields"][0]["description"] = TITLES
        with pytest.raises(ValueError, match=r"`description`.*several languages.*1\.x does not support"):
            qd.SchemaDefinition(source=model).get_json(format="1.x")

    def test_1x_save_of_a_category_title_refused(self):
        model = crosswalk()
        model["schemaDestination"]["fields"][CATEGORY]["constraints"]["enum"][0]["title"] = "Present"
        with pytest.raises(
            ValueError, match=r"Category `True` of field `occupation_state`.*`title`.*1\.x does not support"
        ):
            qd.CrosswalkDefinition(crosswalk=model).get_json(format="1.x")

    def test_a_plain_string_saves_as_1x(self):
        assert "Test Schema" in qd.SchemaDefinition(source=SCHEMA).get_json(format="1.x")


def with_currency(currency: str, **typed) -> dict:
    """The stored schema with its first field typed as `typed` and stating `currency`."""
    model = json.loads(qd.SchemaDefinition(source=SCHEMA).get_json())
    model["fields"][0] |= {"type": "number"} | typed | {"currency": currency}
    return model


class TestCurrency:
    @pytest.mark.parametrize("typed", [{"type": "number"}, {"type": "integer"}, {"type": "list", "itemType": "number"}])
    def test_round_trips_on_amounts(self, typed):
        written = round_trip(qd.SchemaDefinition, with_currency("GBP", **typed))
        assert written["fields"][0]["currency"] == "GBP"

    @pytest.mark.parametrize("code", ["GPB", "gbp", "£", "POUND"])
    def test_unlisted_code_refused(self, code):
        with pytest.raises(ValueError, match=r"\[whyqd:currency-unknown\]"):
            qd.SchemaDefinition(source=with_currency(code))

    @pytest.mark.parametrize("typed", [{"type": "string"}, {"type": "date"}, {"type": "list", "itemType": "string"}])
    def test_a_field_of_no_amounts_refused(self, typed):
        with pytest.raises(ValueError, match=r"\[whyqd:currency-type\]"):
            qd.SchemaDefinition(source=with_currency("GBP", **typed))

    def test_1x_save_refused(self):
        with pytest.raises(ValueError, match=r"has a `currency`.*1\.x does not support"):
            qd.SchemaDefinition(source=with_currency("EUR")).get_json(format="1.x")


@pytest.fixture(scope="module")
def transform() -> qd.TransformDefinition:
    before = datetime.now(timezone.utc)
    definition = qd.TransformDefinition(crosswalk=CROSSWALK, data_source=DIRECTORY / "raw_E06000044_014_0.data")
    definition.process()
    definition.before = before
    return definition


class TestTransformRecord:
    def test_run_recorded(self, transform):
        model = transform.get
        # A machine's clock may step back by a second or more as it synchronises, so each is ordered within a margin
        margin = timedelta(seconds=30)
        assert transform.before - margin <= model.started <= model.ended + margin
        assert model.ended - margin <= datetime.now(timezone.utc)
        assert model.whyqd == qd.__version__

    def test_written_in_utc(self, transform):
        written = json.loads(transform.get_json())
        assert written["started"].endswith("Z") and written["ended"].endswith("Z")
        assert written["whyqd"] == qd.__version__

    def test_unrun_has_none(self):
        written = json.loads(qd.TransformDefinition(crosswalk=CROSSWALK).get_json())
        assert not {"started", "ended", "whyqd", "references"} & written.keys()

    def test_references_round_trip(self, transform):
        written = json.loads(transform.get_json()) | {"references": [PINNED]}
        assert json.loads(qd.TransformDefinition(transform=written).get_json())["references"] == [PINNED]

    def test_1x_save_refused(self, transform):
        with pytest.raises(ValueError, match=r"`started`.*1\.x does not support it"):
            transform.get_json(format="1.x")
