# SPDX-License-Identifier: BSD-3-Clause
import json
import sys
from pathlib import Path

import pytest

import whyqd as qd
from whyqd.sources.fingerprint import FingerprintParser

DIRECTORY = Path(__file__).resolve().parent / "data" / "term-lists"
KEY = json.loads((DIRECTORY / "key.json").read_text(encoding="utf-8"))
EDAM = "http://edamontology.org/"
OBO = "http://purl.obolibrary.org/obo/"
SCHEME = """
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix ex: <https://example.org/reliefs/> .
ex:scheme a skos:ConceptScheme {version} .
ex:EPR a skos:Concept ; skos:inScheme ex:scheme ; skos:notation "EPR" ;
  skos:prefLabel "Empty property relief"@en , "Exonération des locaux vides"@fr .
ex:SBR a skos:Concept ; skos:inScheme ex:scheme ; skos:notation "SBR" ; skos:prefLabel "Small business rate relief"@en {sbr} .
"""


def imported(name: str, **kwargs) -> qd.TermListDefinition:
    term_list = qd.TermListDefinition()
    term_list.derive_model(source=DIRECTORY / name, **kwargs)
    return term_list


def scheme(tmp_path: Path, version: str = '; owl:versionInfo "2026-04"', sbr: str = "") -> Path:
    path = tmp_path / "reliefs.ttl"
    path.write_text(SCHEME.format(version=version, sbr=sbr), encoding="utf-8")
    return path


def by_iri(term_list: qd.TermListDefinition) -> dict:
    return {t.iri: t for t in term_list.get.terms}


class TestOntology:
    @pytest.mark.parametrize(
        "name, release",
        [
            ("edam-1.24.owl", "1.24"),
            ("edam-live.owl", "1.25-20260626T1230Z"),
            ("so-2026-08-07.owl", f"{OBO}so/2026-08-07/so.owl"),
        ],
    )
    def test_release_as_stated(self, name, release):
        assert imported(name).get.release == release

    @pytest.mark.parametrize("name", ["edam-1.24.owl", "edam-1.25.owl", "edam-live.owl"])
    def test_every_key_term_read(self, name):
        terms = by_iri(imported(name))
        wanted = {iri for field in KEY["terms"].values() for iri in field.values() if iri.startswith(EDAM)}
        assert wanted <= set(terms)

    def test_relabel_read_under_one_iri(self):
        term = f"{EDAM}operation_0323"
        assert by_iri(imported("edam-1.24.owl"))[term].label == "Phylogenetic tree construction"
        assert by_iri(imported("edam-1.25.owl"))[term].label == "Phylogenetic inference"

    def test_retired_with_replacement_and_options(self):
        terms = by_iri(imported("edam-live.owl"))
        assert terms[f"{EDAM}format_3700"].deprecated
        assert terms[f"{EDAM}format_3700"].replacedBy == [f"{EDAM}format_3616"]
        assert terms[f"{EDAM}topic_3263"].consider == [f"{EDAM}topic_4044", f"{EDAM}topic_4045"]
        assert not terms[f"{EDAM}format_1975"].deprecated

    def test_so_codes_definitions_and_forwarding(self):
        terms = by_iri(imported("so-2026-08-07.owl"))
        gene = terms[f"{OBO}SO_0000704"]
        assert (gene.code, gene.label) == ("SO:0000704", "gene")
        assert gene.description.startswith("A region (or regions)")
        assert terms[f"{OBO}SO_0001203"].replacedBy == [f"{OBO}SO_0000167"]
        retired = terms[f"{OBO}SO_1000033"]
        assert (retired.label, retired.deprecated, retired.replacedBy) == (None, True, [f"{OBO}SO_0000159"])

    def test_origin_proved_by_its_bytes(self):
        origin = imported("edam-1.24.owl").get.origin
        assert origin.mime == "application/rdf+xml"
        assert origin.checksums[0].content == "bytes"
        assert origin.checksums[0].checksumValue == FingerprintParser().byte_hash(source=DIRECTORY / "edam-1.24.owl")

    def test_one_file_one_checksum(self):
        assert imported("edam-live.owl").checksum == imported("edam-live.owl").checksum


class TestCut:
    def test_branch_keeps_its_retired_term_by_its_replacement(self):
        cut = imported("edam-live.owl", roots=[f"{EDAM}format_2333"])
        assert set(by_iri(cut)) == {f"{EDAM}format_3616", f"{EDAM}format_3700"}
        assert cut.get.roots == [f"{EDAM}format_2333"]

    def test_branch_keeps_its_retired_term_by_a_term_to_consider(self):
        cut = imported("edam-live.owl", roots=[f"{EDAM}topic_3071"])
        assert set(by_iri(cut)) == {f"{EDAM}topic_4044", f"{EDAM}topic_3263"}

    def test_before_retiring_in_the_branch(self):
        assert f"{EDAM}format_3700" in by_iri(imported("edam-1.24.owl", roots=[f"{EDAM}format_2333"]))

    def test_unknown_root_refused(self):
        with pytest.raises(ValueError, match="whyqd:term-list-root"):
            imported("edam-live.owl", roots=[f"{EDAM}format_9999"])


class TestScheme:
    def test_skos_in_english_by_default(self, tmp_path):
        term_list = qd.TermListDefinition()
        term_list.derive_model(source=scheme(tmp_path))
        assert term_list.get.release == "2026-04"
        assert {t.code: t.label for t in term_list.get.terms} == {
            "EPR": "Empty property relief",
            "SBR": "Small business rate relief",
        }

    def test_a_language_a_term_lacks_is_not_guessed(self, tmp_path):
        with pytest.raises(ValueError, match="whyqd:term-unlabelled"):
            qd.TermListDefinition().derive_model(source=scheme(tmp_path), language="fr")

    def test_skos_by_tag_else_untagged(self, tmp_path):
        term_list = qd.TermListDefinition()
        term_list.derive_model(source=scheme(tmp_path, sbr='; skos:prefLabel "SBR"'), language="fr")
        assert {t.code: t.label for t in term_list.get.terms} == {"EPR": "Exonération des locaux vides", "SBR": "SBR"}

    def test_version_declared_where_unstated(self, tmp_path):
        path = scheme(tmp_path, version="")
        with pytest.raises(ValueError, match="whyqd:term-list-version"):
            qd.TermListDefinition().derive_model(source=path)
        term_list = qd.TermListDefinition()
        term_list.derive_model(source=path, release="2026-04")
        assert term_list.get.release == "2026-04"

    def test_version_declared_otherwise_refused(self, tmp_path):
        with pytest.raises(ValueError, match="whyqd:term-list-version"):
            qd.TermListDefinition().derive_model(source=scheme(tmp_path), release="2025-04")

    def test_live_term_unlabelled_refused(self, tmp_path):
        path = scheme(tmp_path)
        path.write_text(path.read_text(encoding="utf-8").replace('skos:prefLabel "Small business rate relief"@en', ""))
        with pytest.raises(ValueError, match="whyqd:term-unlabelled"):
            qd.TermListDefinition().derive_model(source=path)

    def test_several_schemes_need_one_named(self, tmp_path):
        path = scheme(tmp_path)
        path.write_text(path.read_text(encoding="utf-8") + "ex:other a skos:ConceptScheme .\n", encoding="utf-8")
        with pytest.raises(ValueError, match="whyqd:term-list-scheme"):
            qd.TermListDefinition().derive_model(source=path)
        term_list = qd.TermListDefinition()
        term_list.derive_model(source=path, iri="https://example.org/reliefs/scheme")
        assert len(term_list.get.terms) == 2


class TestNotation:
    """Codes of several systems, each typed by its own, as the EU's country list has them."""

    @pytest.fixture
    def countries(self, tmp_path):
        def written(france: str = '"FRA"^^code:ISO_3166_1_ALPHA_3 , "60"^^code:EP') -> Path:
            path = tmp_path / "countries.ttl"
            path.write_text(
                "@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n"
                "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
                "@prefix code: <https://example.org/codes#> .\n"
                "@prefix ex: <https://example.org/country/> .\n"
                'ex:scheme a skos:ConceptScheme ; owl:versionInfo "2026" .\n'
                'ex:TUR a skos:Concept ; skos:inScheme ex:scheme ; skos:prefLabel "Türkiye"@en ;\n'
                '  skos:notation "TUR"^^code:ISO_3166_1_ALPHA_3 , "179"^^code:EP , "TR" .\n'
                'ex:FRA a skos:Concept ; skos:inScheme ex:scheme ; skos:prefLabel "France"@en ;\n'
                f"  skos:notation {france} .\n"
                'ex:ANT a skos:Concept ; skos:inScheme ex:scheme ; skos:prefLabel "Netherlands Antilles"@en ;\n'
                '  skos:notation "264"^^code:EP .\n',
                encoding="utf-8",
            )
            return path

        return written

    @staticmethod
    def codes(path: Path, **kwargs) -> dict:
        term_list = qd.TermListDefinition()
        term_list.derive_model(source=path, **kwargs)
        return {t.label: t.code for t in term_list.get.terms}

    def test_several_systems_need_one_named(self, countries):
        with pytest.raises(ValueError, match=r"3 systems.*`EP`, `ISO_3166_1_ALPHA_3`.*\[whyqd:term-list-codes\]"):
            self.codes(countries())

    def test_several_systems_need_one_named_though_no_term_has_two(self, tmp_path):
        path = scheme(tmp_path)
        path.write_text(path.read_text(encoding="utf-8").replace('"EPR" ;', '"EPR"^^ex:code ;'), encoding="utf-8")
        with pytest.raises(ValueError, match=r"2 systems.*\[whyqd:term-list-codes\]"):
            self.codes(path)

    @pytest.mark.parametrize("notation", ["ISO_3166_1_ALPHA_3", "https://example.org/codes#ISO_3166_1_ALPHA_3"])
    def test_the_system_named(self, countries, notation):
        assert self.codes(countries(), notation=notation) == {
            "Türkiye": "TUR",
            "France": "FRA",
            "Netherlands Antilles": None,
        }

    def test_a_code_of_no_system_is_text(self, countries):
        assert self.codes(countries(), notation="string")["Türkiye"] == "TR"

    def test_a_system_it_does_not_have(self, countries):
        with pytest.raises(ValueError, match=r"`ISO`.*`EP`.*\[whyqd:term-list-codes\]"):
            self.codes(countries(), notation="ISO")

    def test_two_codes_of_one_system_for_one_term(self, countries):
        with pytest.raises(ValueError, match=r"`EP`.*/FRA`.*\[whyqd:term-list-codes\]"):
            self.codes(countries('"60"^^code:EP , "61"^^code:EP'), notation="EP")

    def test_one_system_needs_no_naming(self, tmp_path):
        assert set(self.codes(scheme(tmp_path)).values()) == {"EPR", "SBR"}

    @pytest.mark.parametrize(
        "notation, system",
        [
            ("ISO_3166_1_ALPHA_3", "https://example.org/codes#ISO_3166_1_ALPHA_3"),
            ("string", "http://www.w3.org/2001/XMLSchema#string"),
        ],
    )
    def test_the_system_is_saved(self, countries, notation, system):
        term_list = qd.TermListDefinition()
        term_list.derive_model(source=countries(), notation=notation)
        assert json.loads(term_list.get_json())["notation"] == system

    def test_one_typed_system_is_saved_unasked(self, tmp_path):
        path = scheme(tmp_path)
        typed = (
            path.read_text(encoding="utf-8")
            .replace('"EPR" ;', '"EPR"^^ex:code ;')
            .replace('"SBR" ;', '"SBR"^^ex:code ;')
        )
        path.write_text(typed, encoding="utf-8")
        term_list = qd.TermListDefinition()
        term_list.derive_model(source=path)
        assert term_list.get.notation == "https://example.org/reliefs/code"

    def test_codes_of_no_system_save_none(self, tmp_path):
        term_list = qd.TermListDefinition()
        term_list.derive_model(source=scheme(tmp_path))
        assert "notation" not in json.loads(term_list.get_json())


class TestRefused:
    def test_unknown_format(self, tmp_path):
        path = tmp_path / "reliefs.csv"
        path.write_text("code,label\n", encoding="utf-8")
        with pytest.raises(ValueError, match="whyqd:term-list-format"):
            qd.TermListDefinition().derive_model(source=path)

    def test_unreadable(self, tmp_path):
        path = tmp_path / "broken.ttl"
        path.write_text("this is not turtle <", encoding="utf-8")
        with pytest.raises(ValueError, match="whyqd:term-list-unreadable"):
            qd.TermListDefinition().derive_model(source=path)

    def test_without_the_extra(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "rdflib", None)
        with pytest.raises(ImportError, match="whyqd:rdf-extra"):
            imported("edam-1.24.owl")
