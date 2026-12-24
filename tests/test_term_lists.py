# SPDX-License-Identifier: BSD-3-Clause
import functools
import http.server
import threading

import pytest

import whyqd as qd
from whyqd.models import TermListModel
from whyqd.parsers.termlist import TermListParser
from whyqd.sources.location import LocationParser

EDAM = "http://edamontology.org/"
FORMATS = {
    "name": "EDAM formats",
    "iri": "http://edamontology.org",
    "title": "EDAM's data formats",
    "release": "1.25-20260626T1230Z",
    "terms": [
        {"iri": f"{EDAM}format_1975", "code": "format_1975", "label": "GFF3"},
        {"iri": f"{EDAM}format_2306", "code": "format_2306", "label": "GTF"},
        {
            "iri": f"{EDAM}format_3700",
            "code": "format_3700",
            "label": "Tabix index file format",
            "deprecated": True,
            "replacedBy": [f"{EDAM}format_3616"],
        },
    ],
}
PRIVATE = {
    "name": "Relief types",
    "release": "2026-04",
    "terms": [
        {"code": "EPR", "label": "Empty property relief"},
        {"code": "SBR", "label": "Small business rate relief"},
    ],
}


@pytest.fixture
def server(tmp_path):
    """A local server of `tmp_path / "served"`, so fetching is tested without the network."""
    served = tmp_path / "served"
    served.mkdir()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(served))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield served, f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


class TestChecksum:
    def test_bookkeeping_names_the_models_fields(self):
        assert set(TermListModel.BOOKKEEPING) <= set(TermListModel.model_fields)

    def test_one_list_one_checksum_however_named(self):
        renamed = qd.TermListDefinition(source=FORMATS | {"name": "formats from edam"})
        assert renamed.checksum == qd.TermListDefinition(source=FORMATS).checksum
        assert renamed.get.uuid != qd.TermListDefinition(source=FORMATS).get.uuid

    def test_a_changed_term_changes_it(self):
        relabelled = FORMATS | {"terms": [FORMATS["terms"][0] | {"label": "GFF version 3"}, *FORMATS["terms"][1:]]}
        assert qd.TermListDefinition(source=relabelled).checksum != qd.TermListDefinition(source=FORMATS).checksum


class TestCite:
    def test_published_by_its_iri(self):
        formats = qd.TermListDefinition(source=FORMATS)
        reference = formats.reference()
        assert (reference.source, reference.version) == (FORMATS["iri"], FORMATS["release"])
        assert reference.checksum == formats.checksum

    def test_private_needs_its_source(self):
        private = qd.TermListDefinition(source=PRIVATE)
        with pytest.raises(ValueError, match="whyqd:reference-source"):
            private.reference()
        assert private.reference(source="lists/reliefs.termlist").source == "lists/reliefs.termlist"


@pytest.mark.parametrize(
    "use",
    [
        lambda empty: empty.checksum,
        lambda empty: empty.reference(source="empty.termlist"),
        lambda empty: empty.store(directory="store"),
        lambda empty: empty.changes(to=qd.TermListDefinition(source=FORMATS)),
        lambda empty: qd.TermListDefinition(source=FORMATS).changes(to=empty),
    ],
    ids=["checksum", "reference", "store", "changes from", "changes to"],
)
def test_an_empty_term_list_is_an_error_with_a_code(use):
    with pytest.raises(ValueError, match=r"\[whyqd:definition-empty\]"):
        use(qd.TermListDefinition())


class TestHeld:
    def test_held_under_its_checksum_and_found(self, tmp_path):
        formats = qd.TermListDefinition(source=FORMATS)
        path = formats.store(directory=tmp_path)
        assert path.name == f"{formats.checksum.checksumValue}.termlist"
        found = TermListParser().find(reference=formats.reference(), directory=tmp_path)
        assert found.terms == formats.get.terms

    def test_held_in_the_settings_folder(self, tmp_path, monkeypatch):
        monkeypatch.setattr("whyqd.parsers.reference.settings.WHYQD_STORE", str(tmp_path))
        formats = qd.TermListDefinition(source=FORMATS)
        formats.store()
        assert TermListParser().find(reference=formats.reference()).release == FORMATS["release"]

    def test_no_folder_refused(self, monkeypatch):
        monkeypatch.setattr("whyqd.parsers.reference.settings.WHYQD_STORE", "")
        with pytest.raises(ValueError, match="whyqd:reference-folder"):
            qd.TermListDefinition(source=FORMATS).store()

    def test_given_found_first(self, tmp_path):
        formats = qd.TermListDefinition(source=FORMATS)
        assert (
            TermListParser().find(reference=formats.reference(), given=[formats.get], directory=tmp_path) is formats.get
        )

    def test_held_copy_edited_refused(self, tmp_path):
        formats = qd.TermListDefinition(source=FORMATS)
        path = formats.store(directory=tmp_path)
        path.write_text(path.read_text(encoding="utf-8").replace("GTF", "GTF2"), encoding="utf-8")
        with pytest.raises(ValueError, match="whyqd:reference-changed"):
            TermListParser().find(reference=formats.reference(), directory=tmp_path)

    def test_given_of_another_content_refused(self, tmp_path):
        reference = qd.TermListDefinition(source=FORMATS).reference()
        other = TermListModel(**FORMATS | {"terms": FORMATS["terms"][:2]})
        with pytest.raises(ValueError, match="whyqd:reference-changed"):
            TermListParser().find(reference=reference, given=[other], directory=tmp_path)

    def test_missing_refused_without_fetching(self, tmp_path, monkeypatch):
        def never(**_):
            raise AssertionError("fetched unasked")

        monkeypatch.setattr(LocationParser, "download", lambda self, **kwargs: never(**kwargs))
        with pytest.raises(ValueError, match="whyqd:reference-missing"):
            TermListParser().find(reference=qd.TermListDefinition(source=FORMATS).reference(), directory=tmp_path)


class TestFetched:
    def test_fetched_when_asked_and_held(self, tmp_path, server):
        served, url = server
        formats = qd.TermListDefinition(source=FORMATS)
        formats.save(directory=served, filename="formats.termlist")
        reference = formats.reference().model_copy(update={"source": f"{url}/formats.termlist"})
        held = tmp_path / "held"
        found = TermListParser().find(reference=reference, directory=held, fetch=True)
        assert found.terms == formats.get.terms
        assert (held / f"{formats.checksum.checksumValue}.termlist").exists()

    def test_fetched_of_another_content_refused(self, tmp_path, server):
        served, url = server
        qd.TermListDefinition(source=FORMATS | {"terms": FORMATS["terms"][:2]}).save(
            directory=served, filename="formats.termlist"
        )
        reference = (
            qd.TermListDefinition(source=FORMATS).reference().model_copy(update={"source": f"{url}/formats.termlist"})
        )
        with pytest.raises(ValueError, match="whyqd:reference-changed"):
            TermListParser().find(reference=reference, directory=tmp_path, fetch=True)


class TestSaved:
    def test_round_trips(self, tmp_path):
        formats = qd.TermListDefinition(source=FORMATS)
        formats.save(directory=tmp_path)
        again = qd.TermListDefinition(source=tmp_path / "edam_formats.termlist")
        assert again.checksum == formats.checksum
        assert again.get.terms[2].replacedBy == [f"{EDAM}format_3616"]

    def test_private_codes_unique(self):
        with pytest.raises(ValueError, match="whyqd:term-list-repeated"):
            qd.TermListDefinition(source=PRIVATE | {"terms": PRIVATE["terms"] + [PRIVATE["terms"][0]]})
