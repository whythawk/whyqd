# SPDX-License-Identifier: BSD-3-Clause
"""The vocabulary and the context, generated from `whyqd/config/vocabulary.json`: current, complete, and read by a
JSON-LD processor as their answer key says, from the context held in the package and never fetched."""

import json
import warnings
from pathlib import Path

import pytest

import whyqd as qd
from whyqd.config.settings import settings
from whyqd.parsers.format import FormatParser
from whyqd.parsers.vocabulary import VocabularyParser
from tests.test_term_list_fields import FORMATS, by_label, crosswalk, data_source, imported

rdflib = pytest.importorskip("rdflib")
from rdflib.compare import isomorphic  # noqa: E402 (rdflib is the `rdf` extra's)

VOCABULARY = VocabularyParser()
CONTEXT = VOCABULARY.context()["@context"]
FILES = FormatParser.JSON_SCHEMAS / settings.FORMAT_CURRENT
KEY = json.loads((Path(__file__).resolve().parent / "data" / "vocabulary" / "key.json").read_text(encoding="utf-8"))
KINDS = [kind for kind in KEY if not kind.startswith("_")]
# Any key the context leaves out becomes a predicate under this, so a dropped key is seen
UNMAPPED = "urn:unmapped:"
PREFIXES = {k: v for k, v in CONTEXT.items() if isinstance(v, str) and v.endswith(("#", "/"))}
PREFIXES[VocabularyParser.WRITTEN] = PREFIXES[VocabularyParser.PREFIX]


@pytest.fixture(scope="module")
def examples() -> dict[str, dict]:
    """One definition of each kind, from the term lists' example, as whyqd saves it."""
    lists = {"so": imported("so-2026-08-07.owl"), "formats": imported("edam-live.owl", roots=FORMATS)}
    built = crosswalk(lists, by_label("label", "track_feature", "feature"))
    transform = qd.TransformDefinition(crosswalk=built, data_source=data_source())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        transform.process()
    correspondence = qd.CorrespondenceDefinition()
    correspondence.derive_model(crosswalk=built, release="2026-12", field="track_feature")
    source = qd.DataSourceDefinition()
    source.derive_model(source=Path(__file__).resolve().parent / "data" / "term-lists" / "source.csv", mimetype="csv")
    kinds = {
        "schema": built.schema_destination,
        "datasource": source,
        "crosswalk": built,
        "transform": transform,
        "termlist": lists["so"],
        "correspondence": correspondence,
    }
    return {kind: json.loads(definition.get_json()) for kind, definition in kinds.items()}


def graph(document: dict):
    """The document's graph by whyqd's context, held in the package in place of the one the document names, so nothing
    is fetched, any key it leaves out landing under `UNMAPPED`."""
    document = {k: v for k, v in document.items() if k != FormatParser.CONTEXT}
    return rdflib.Graph().parse(
        data=json.dumps({"@context": [CONTEXT, {"@vocab": UNMAPPED}]} | document), format="json-ld"
    )


def resolve(curie: str) -> str:
    prefix, _, local = curie.partition(":")
    return PREFIXES[prefix] + local if prefix in PREFIXES else curie


def holds(g, predicate: str, obj: str) -> bool:
    found = list(g.objects(None, rdflib.URIRef(resolve(predicate))))
    if obj == "*":
        return bool(found)
    if obj.startswith("*"):
        return any(getattr(o, "datatype", None) == rdflib.URIRef(resolve(obj[1:])) for o in found)
    if obj.startswith("<"):
        return rdflib.URIRef(resolve(obj[1:-1])) in found
    return any(isinstance(o, rdflib.Literal) and str(o) == obj for o in found)


def keys(value, found: set) -> set:
    """Every key a context defines, at any depth."""
    for key, term in value.items():
        found.add(key)
        if isinstance(term, dict) and isinstance(term.get("@context"), dict):
            keys(term["@context"], found)
    return found


#  Models whose keys the context maps whole: the reading rules by the `rules` scope's `@vocab`, and a column's profile
#  as a JSON literal, `@json`, which has no terms
WHOLE = {"RulesModel", "ProfileModel"}


def properties(value, found: set) -> set:
    """Every property name a JSON Schema declares, at any depth, but those of the models mapped whole."""
    if isinstance(value, dict):
        found |= set(value.get("properties", {}))
        for name, part in value.items():
            if name not in WHOLE:
                properties(part, found)
    elif isinstance(value, list):
        for part in value:
            properties(part, found)
    return found


class TestGenerated:
    @pytest.mark.parametrize("name", VocabularyParser.FILES)
    def test_current_in_step_with_the_table(self, name):
        assert (FILES / name).read_text(encoding="utf-8") == VOCABULARY.written()[name], (
            "The table or the models changed: regenerate with `VocabularyParser().save()` and review the difference."
        )

    @pytest.mark.parametrize("kind", list(FormatParser.KINDS))
    def test_every_key_of_a_definition_mapped(self, kind):
        declared = {k for k in properties(FormatParser().json_schema(kind=kind), set()) if not k.startswith("@")}
        assert declared - keys(CONTEXT, set()) == set()

    def test_turtle_and_json_ld_one_graph(self):
        turtle = rdflib.Graph().parse(data=VOCABULARY.turtle(), format="turtle")
        jsonld = rdflib.Graph().parse(data=json.dumps(VOCABULARY.jsonld()), format="json-ld")
        assert len(turtle) > 0 and isomorphic(turtle, jsonld)

    def test_every_term_used_defined_and_every_defined_used(self):
        turtle = rdflib.Graph().parse(data=VOCABULARY.turtle(), format="turtle")
        kinds = {rdflib.RDF.Property, rdflib.RDFS.Datatype}
        defined = {
            str(s).removeprefix(PREFIXES["wq"])
            for s, _, o in turtle.triples((None, rdflib.RDF.type, None))
            if o in kinds
        }
        assert defined == set(VOCABULARY.terms())

    def test_every_action_a_concept(self):
        turtle = rdflib.Graph().parse(data=VOCABULARY.turtle(), format="turtle")
        concepts = {str(s).removeprefix(PREFIXES["wq"]) for s in turtle.subjects(rdflib.RDF.type, rdflib.SKOS.Concept)}
        assert concepts == {entry.name for entry in qd.CrosswalkDefinition.catalogue().actions}

    def test_named_beside_the_json_schemas(self):
        named = FormatParser().context_iri(version=settings.FORMAT_CURRENT)
        assert named == f"{FormatParser.JSON_SCHEMA_ROOT}/{settings.FORMAT_CURRENT}/{FormatParser.CONTEXT_FILE}"
        assert (FILES / FormatParser.CONTEXT_FILE).exists()


DOCS = Path(__file__).resolve().parents[1] / "docs"
SERVED = VOCABULARY.served(directory=DOCS)


class TestServed:
    @pytest.mark.parametrize("path", list(SERVED), ids=[str(p.relative_to(DOCS)) for p in SERVED])
    def test_each_as_the_package_holds_it(self, path):
        assert path.read_text(encoding="utf-8") == SERVED[path], (
            f"`{path.relative_to(DOCS)}` differs from what the package serves. Write them again: "
            "`VocabularyParser().serve(directory='docs')`, after `save()`."
        )

    def test_at_the_paths_their_iris_name(self):
        named = {str(p.relative_to(DOCS)) for p in SERVED}
        version = settings.FORMAT_CURRENT
        assert f"ns/{VocabularyParser.TURTLE_FILE}" in named and f"ns/{version}/{VocabularyParser.JSONLD_FILE}" in named
        root = FormatParser.JSON_SCHEMA_ROOT.rpartition("/")[0] + "/"
        identified = {
            FormatParser().json_schema(kind=kind, format=each)["$id"].removeprefix(root)
            for each in settings.FORMAT_VERSIONS
            for kind in FormatParser().kinds(version=each)
        }
        assert identified - named == set()

    def test_the_page_anchors_every_term_and_action(self):
        page = VOCABULARY.page()
        names = [*VOCABULARY.terms(), *(entry.name for entry in qd.CrosswalkDefinition.catalogue().actions)]
        assert [name for name in names if f'<a id="{name}"></a>' not in page] == []

    def test_the_page_in_the_navigation(self):
        assert f"ns/{VocabularyParser.PAGE}" in (DOCS.parent / "zensical.toml").read_text(encoding="utf-8")


class TestRead:
    @pytest.mark.parametrize("kind", KINDS)
    def test_every_key_mapped(self, examples, kind):
        g = graph(examples[kind])
        assert {str(p) for p in g.predicates() if str(p).startswith(UNMAPPED)} == set()

    @pytest.mark.parametrize("kind", KINDS)
    def test_as_the_key_says(self, examples, kind):
        g = graph(examples[kind])
        assert [statement for statement in KEY[kind] if not holds(g, *statement)] == []

    def test_a_field_named_by_csvw_and_the_schema_by_whyqd(self, examples):
        g = graph(examples["schema"])
        named = {str(o) for o in g.objects(None, rdflib.URIRef(resolve("whyqd:name")))}
        assert named == {"annotation_tracks"}

    def test_a_transform_claims_no_prov_term_its_keys_cannot_meet(self, examples):
        # `prov:hadPlan` belongs on a qualified association, and `prov:wasAttributedTo` names an agent, not a name
        saved = examples["transform"] | {"version": [{"name": "A wrangler", "description": "Saved."}]}
        g = graph(saved)
        assert not any(g.triples((None, rdflib.PROV.hadPlan, None)))
        assert not any(g.triples((None, rdflib.PROV.wasAttributedTo, None)))
        assert holds(g, "whyqd:editor", "A wrangler")
