# SPDX-License-Identifier: BSD-3-Clause
"""A transform's provenance as PROV-O: built from its record, written beside it, and read by a JSON-LD processor as
PROV-O's own examples have it (https://www.w3.org/TR/prov-o/#description-qualified-terms), with nothing fetched."""

import json
import warnings

import pytest

import whyqd as qd
from whyqd.config.settings import settings
from whyqd.models import TransformModel, UsedExtensionModel
from whyqd.parsers.provenance import ProvenanceParser
from tests.test_term_list_fields import FORMATS, by_label, crosswalk, data_source, imported

rdflib = pytest.importorskip("rdflib")

PREFIXES = """
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX spdx: <http://spdx.org/rdf/terms#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX wq: <https://w3id.org/whyqd/ns#>
"""

# What a run's provenance says, each a pattern that must match
KEY = {
    "activity typed": "?t a prov:Activity ; prov:startedAtTime ?s ; prov:endedAtTime ?e .",
    "source used, an entity": "?t a prov:Activity ; prov:used ?src . ?src a prov:Entity ; dcterms:identifier ?u .",
    "source checksum typed": "?t prov:used ?src . ?src spdx:checksum ?c . ?c a spdx:Checksum ; spdx:checksumValue ?v .",
    "references used, entities": (
        "?t a prov:Activity ; prov:used ?r . ?r a prov:Entity ; dcterms:source ?x ; owl:versionInfo ?vr ."
    ),
    "reference checksum typed": "?t prov:used ?r . ?r dcterms:source ?x ; spdx:checksum ?c . ?c a spdx:Checksum .",
    "output generated, an entity": "?t prov:generated ?o . ?o a prov:Entity .",
    "output derived from source": "?t prov:generated ?o ; prov:used ?src . ?o prov:wasDerivedFrom ?src .",
    "software agent": "?t prov:wasAssociatedWith ?w . ?w a prov:SoftwareAgent ; owl:versionInfo ?v .",
    "qualified association with plan": (
        "?t prov:qualifiedAssociation ?a . ?a a prov:Association ; prov:agent ?w ; prov:hadPlan ?p . "
        "?w a prov:SoftwareAgent . ?p a prov:Plan ."
    ),
    "no plan on the activity": "FILTER NOT EXISTS { ?t prov:startedAtTime ?s ; prov:hadPlan ?p }",
}


def read(document: dict):
    return rdflib.Graph().parse(data=json.dumps(document), format="json-ld")


def holds(graph, pattern: str) -> bool:
    return bool(graph.query(f"{PREFIXES} ASK {{ {pattern} }}").askAnswer)


@pytest.fixture(scope="module")
def saved(tmp_path_factory) -> tuple[qd.TransformDefinition, dict]:
    """A transform run on the term lists' example, saved as CSV with its provenance, and that provenance as read back."""
    lists = {"so": imported("so-2026-08-07.owl"), "formats": imported("edam-live.owl", roots=FORMATS)}
    transform = qd.TransformDefinition(
        crosswalk=crosswalk(lists, by_label("label", "track_feature", "feature")), data_source=data_source()
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        transform.process()
    directory = tmp_path_factory.mktemp("provenance")
    transform.save(directory=directory, mimetype="csv", provenance=True)
    path = directory / f"{transform.filename()}{ProvenanceParser.SUFFIX}"
    return transform, json.loads(path.read_text(encoding=settings.FILE_ENCODING))


class TestDocument:
    @pytest.mark.parametrize("row", list(KEY))
    def test_as_prov_o_has_it(self, saved, row):
        assert holds(read(saved[1]), KEY[row])

    def test_written_as_built(self, saved):
        transform, written = saved
        assert written == transform.provenance()

    def test_whyqd_named_by_its_release(self, saved):
        g = read(saved[1])
        agent = rdflib.URIRef(settings.RELEASE_PAGE.format(version=qd.__version__))
        assert (agent, rdflib.RDF.type, rdflib.PROV.SoftwareAgent) in g

    def test_the_activity_named_by_its_uuid(self, saved):
        transform, written = saved
        activity = rdflib.URIRef(f"{ProvenanceParser.URN}{transform.model.uuid}")
        assert (activity, rdflib.RDF.type, rdflib.PROV.Activity) in read(written)

    def test_the_record_unchanged(self, saved):
        transform, _ = saved
        assert "@type" not in transform.get_json()


class TestParts:
    def test_an_unrun_transform_its_plan_alone(self, saved):
        transform, _ = saved
        model = TransformModel(name="unrun", crosswalk=transform.model.crosswalk)
        g = read(ProvenanceParser().document(model=model))
        assert holds(g, "?t a prov:Activity ; prov:qualifiedAssociation ?a . ?a prov:hadPlan ?p . ?p a prov:Plan .")
        assert not holds(g, "?t prov:used ?x")
        assert not holds(g, "?a prov:agent ?w")

    def test_an_extension_another_agent(self, saved):
        transform, _ = saved
        extension = UsedExtensionModel(
            name="ext_postcode", kind="action", distribution="whyqd-address", version="==1.2.3", data="model 2026-11"
        )
        model = transform.model.model_copy(update={"extensions": [extension]})
        g = read(ProvenanceParser().document(model=model))
        agents = set(g.subjects(rdflib.RDF.type, rdflib.PROV.SoftwareAgent))
        assert len(agents) == 2
        assert holds(g, '?a prov:agent ?e . ?e wq:data "model 2026-11" ; owl:versionInfo "==1.2.3" .')
