# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import posixpath
import re
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar
from urllib.parse import urlsplit

from whyqd.config.settings import settings
from whyqd.dtypes import ChecksumContent
from whyqd.models import ChecksumModel, FindingModel, OriginModel, TermListModel, TermModel
from whyqd.sources.fingerprint import FingerprintParser
from whyqd.sources.location import LocationParser

if TYPE_CHECKING:
    from rdflib import Graph, URIRef


class OntologyParser:
    """Read a publisher's list of terms, an OWL ontology or a SKOS concept scheme, into a term list, through
    [rdflib](https://rdflib.readthedocs.io/), which the `rdf` extra installs.

    Each named class of an ontology, or each concept of a scheme, is a term: its IRI, its code (`skos:notation`, or
    oboInOwl's `id`), its label in the language asked for, else one with none, its definition, and, where its publisher
    has retired it (`owl:deprecated`), the terms replacing it or to consider instead. A retired term keeps its place
    even without a label, as a forwarding address. The list's version is read from the file (`owl:versionInfo`, DOAP's
    `Version`, then `owl:versionIRI`) or declared, and an error if neither says one.

    A publisher may give one term a code in each of several systems, such as a country's in ISO 3166 and the UN's, each
    typed by its system ([SKOS Primer, section 4.6](https://www.w3.org/TR/skos-primer/#secnotations)). It is an error
    until the wrangler specifies which of them is the term's code, by `notation`.

    A list may be cut to the branches under named roots, by `rdfs:subClassOf` or `skos:broader`. Publishers move a
    retired term out of its branch, so a cut keeps one whose replacement, or a term to consider, is in it.

    Terms are written in the order of their IRIs, so one file read twice gives one list, and one checksum.

    Examples:
      ```python
      from whyqd.sources.ontology import OntologyParser

      formats = OntologyParser().read(source="EDAM_1.25.owl", roots=["http://edamontology.org/format_1915"])
      ```
    """

    MIMES: ClassVar[dict[str, str]] = {
        "application/rdf+xml": "xml",
        "text/turtle": "turtle",
        "application/ld+json": "json-ld",
        "application/n-triples": "nt",
    }
    SUFFIXES: ClassVar[dict[str, str]] = {
        ".owl": "application/rdf+xml",
        ".rdf": "application/rdf+xml",
        ".xml": "application/rdf+xml",
        ".ttl": "text/turtle",
        ".jsonld": "application/ld+json",
        ".nt": "application/n-triples",
    }
    # The vocabularies' own IRIs, each predicate read in this order
    OWL: ClassVar[str] = "http://www.w3.org/2002/07/owl#"
    RDFS: ClassVar[str] = "http://www.w3.org/2000/01/rdf-schema#"
    SKOS: ClassVar[str] = "http://www.w3.org/2004/02/skos/core#"
    DCTERMS: ClassVar[str] = "http://purl.org/dc/terms/"
    DC: ClassVar[str] = "http://purl.org/dc/elements/1.1/"
    OBO: ClassVar[str] = "http://purl.obolibrary.org/obo/"
    OBO_IN_OWL: ClassVar[str] = "http://www.geneontology.org/formats/oboInOwl#"
    VERSION: ClassVar[tuple[str, ...]] = (
        f"{OWL}versionInfo",
        "http://usefulinc.com/ns/doap#Version",
        f"{OWL}versionIRI",
    )
    TITLE: ClassVar[tuple[str, ...]] = (f"{DCTERMS}title", f"{DC}title", f"{SKOS}prefLabel", f"{RDFS}label")
    DESCRIPTION: ClassVar[tuple[str, ...]] = (
        f"{DCTERMS}description",
        f"{DC}description",
        f"{SKOS}definition",
        f"{RDFS}comment",
    )
    LABEL: ClassVar[tuple[str, ...]] = (f"{SKOS}prefLabel", f"{RDFS}label")
    CODE: ClassVar[tuple[str, ...]] = (f"{SKOS}notation", f"{OBO_IN_OWL}id")
    # IAO's "definition" and "term replaced by", which OBO ontologies use
    DEFINITION: ClassVar[tuple[str, ...]] = (f"{SKOS}definition", f"{OBO}IAO_0000115", f"{OBO_IN_OWL}hasDefinition")
    REPLACED_BY: ClassVar[tuple[str, ...]] = (f"{OBO}IAO_0100001", f"{OBO_IN_OWL}replacedBy", f"{DCTERMS}isReplacedBy")
    CONSIDER: ClassVar[tuple[str, ...]] = (f"{OBO_IN_OWL}consider",)
    LANGUAGE: ClassVar[str] = "en"

    def __init__(self) -> None:
        self.location = LocationParser()
        self.fingerprint = FingerprintParser()

    def rdflib(self):
        try:
            import rdflib
        except ImportError as e:
            raise ImportError("Deriving a term list needs the extra: pip install whyqd[rdf] [whyqd:rdf-extra]") from e
        return rdflib

    def read(
        self,
        *,
        source: str | Path,
        mimetype: str | None = None,
        release: str | None = None,
        roots: list[str] | None = None,
        iri: str | None = None,
        name: str | None = None,
        language: str = LANGUAGE,
        notation: str | None = None,
    ) -> TermListModel:
        """The term list a publisher's file holds.

        Parameters:
          source: The file's path, or a URI, downloaded first.
          mimetype: The file's media type, where its suffix does not say it.
          release: The list's version, where the file states none.
          roots: The terms, by IRI, whose branches to cut the list to; the whole list where none.
          iri: The ontology or concept scheme to read, where the file holds several.
          name: The list's machine-readable name; its title, or its IRI's last part, where none.
          language: The language of the labels to read, by its tag; a label with none is read where none is in it.
          notation: The system of the terms' codes, where they have codes in several: its IRI, or the IRI's last part.

        Raises:
          ImportError: If the `rdf` extra is not installed.
          ValueError: If the file's format is unknown or unreadable, it holds no list or several, it states no version
            and none is declared or another, a root is not one of its terms, a live term has no label, or a term's code
            is one of several.
        """
        rdflib = self.rdflib()
        path = self.location.locate(source=source)
        mime = mimetype or self.SUFFIXES.get(path.suffix.lower())
        if mime not in self.MIMES:
            known = FindingModel.listed([f"`{m}`" for m in self.MIMES], limit=None)
            raise ValueError(
                (
                    f"whyqd cannot derive a term list from `{path.name}`, by its media type or its ending. Specify its "
                    f"media type: {known}. [whyqd:term-list-format]"
                )
            )
        graph = rdflib.Graph()
        try:
            graph.parse(str(path), format=self.MIMES[mime])
        except Exception as e:
            raise ValueError(
                (
                    f"`{path.name}` is not valid `{mime}`: {e}. Check its format, or specify its media type. "
                    "[whyqd:term-list-unreadable]"
                )
            ) from e
        is_skos = (None, rdflib.RDF.type, rdflib.URIRef(f"{self.SKOS}Concept")) in graph
        scheme = self.scheme(graph=graph, is_skos=is_skos, iri=iri, filename=path.name)
        concepts = self.concepts(graph=graph, is_skos=is_skos, scheme=scheme)
        codes, system = self.codes(graph=graph, concepts=concepts, notation=notation, filename=path.name)
        terms = self.terms(graph=graph, concepts=concepts, codes=codes, language=language)
        if roots:
            terms = self.cut(graph=graph, is_skos=is_skos, terms=terms, roots=roots, filename=path.name)
        title = self.first(graph=graph, subject=scheme, predicates=self.TITLE, language=language)
        checksum = ChecksumModel(
            algorithm=settings.CHECKSUM_ALGORITHM,
            checksumValue=self.fingerprint.byte_hash(source=path),
            content=ChecksumContent.BYTES,
        )
        return TermListModel(
            name=name or title or posixpath.basename(urlsplit(str(scheme)).path) or str(scheme),
            iri=str(scheme),
            title=title,
            description=self.first(graph=graph, subject=scheme, predicates=self.DESCRIPTION, language=language),
            release=self.release(graph=graph, scheme=scheme, declared=release, filename=path.name),
            origin=OriginModel(location=str(source), mime=mime, checksums=[checksum]),
            roots=list(roots or []),
            notation=system,
            terms=[terms[key] for key in sorted(terms)],
        )

    def scheme(self, *, graph: Graph, is_skos: bool, iri: str | None, filename: str) -> URIRef:
        """The ontology or concept scheme the file states, or the one named."""
        from rdflib import RDF, URIRef

        kind = URIRef(f"{self.SKOS}ConceptScheme" if is_skos else f"{self.OWL}Ontology")
        found = sorted(str(s) for s in graph.subjects(RDF.type, kind) if isinstance(s, URIRef))
        if iri:
            return URIRef(iri)
        if len(found) != 1:
            kinds = "concept schemes" if is_skos else "ontologies"
            states = (
                f"{len(found)} {kinds}, {FindingModel.listed([f'`{f}`' for f in found])}" if found else f"no {kinds}"
            )
            raise ValueError(
                (
                    f"`{filename}` contains {states}, so which term list to derive is not clear. Specify it by `iri`. "
                    "[whyqd:term-list-scheme]"
                )
            )
        return URIRef(found[0])

    def release(self, *, graph: Graph, scheme: URIRef, declared: str | None, filename: str) -> str:
        """The list's version, as the file states it, else as declared."""
        stated = self.first(graph=graph, subject=scheme, predicates=self.VERSION, language=None)
        if stated and declared and stated != declared:
            raise ValueError(
                (
                    f"`{filename}` states version `{stated}`, but `{declared}` is specified. Specify none, or the one the "
                    "file states. [whyqd:term-list-version]"
                )
            )
        if not (stated or declared):
            raise ValueError(
                (
                    f"`{filename}` states no version of its list, so a reference could not specify one. Specify its "
                    "`release`. [whyqd:term-list-version]"
                )
            )
        return stated or declared

    def concepts(self, *, graph: Graph, is_skos: bool, scheme: URIRef) -> set[URIRef]:
        """What the list's terms are: each named class not of OWL's own, or each concept in the scheme."""
        from rdflib import RDF, URIRef

        if not is_skos:
            return {
                s
                for s in graph.subjects(RDF.type, URIRef(f"{self.OWL}Class"))
                if isinstance(s, URIRef) and not str(s).startswith(self.OWL)
            }
        concepts = {s for s in graph.subjects(RDF.type, URIRef(f"{self.SKOS}Concept")) if isinstance(s, URIRef)}
        placed = {URIRef(f"{self.SKOS}inScheme"), URIRef(f"{self.SKOS}topConceptOf")}
        if any((None, p, None) in graph for p in placed):
            concepts = {c for c in concepts if any((c, p, scheme) in graph for p in placed)}
        return concepts

    def terms(
        self, *, graph: Graph, concepts: set[URIRef], codes: dict[URIRef, str], language: str
    ) -> dict[str, TermModel]:
        """Each term of the list, by its IRI."""
        from rdflib import Literal, URIRef

        terms = {}
        for concept in concepts:
            terms[str(concept)] = TermModel(
                iri=str(concept),
                code=codes.get(concept),
                label=self.first(graph=graph, subject=concept, predicates=self.LABEL, language=language),
                description=self.first(graph=graph, subject=concept, predicates=self.DEFINITION, language=language),
                deprecated=(concept, URIRef(f"{self.OWL}deprecated"), Literal(True)) in graph,
                replacedBy=self.all(graph=graph, subject=concept, predicates=self.REPLACED_BY),
                consider=self.all(graph=graph, subject=concept, predicates=self.CONSIDER),
            )
        return terms

    def codes(
        self, *, graph: Graph, concepts: set[URIRef], notation: str | None, filename: str
    ) -> tuple[dict[URIRef, str], str | None]:
        """Each term's code, in the one system its codes have or the one named, and that system's IRI, or `None` if the
        publisher specifies none. A code typed by no system is text, so its system is `string`. An error lists first the
        systems that the most terms have a code in."""
        from rdflib import XSD, Literal, URIRef

        found: dict[URIRef, dict[str, set[str]]] = {}
        for concept in concepts:
            for predicate in self.CODE:
                for value in graph.objects(concept, URIRef(predicate)):
                    system = str((value.datatype if isinstance(value, Literal) else None) or XSD.string)
                    found.setdefault(concept, {}).setdefault(system, set()).add(str(value))
                if concept in found:
                    break
        used = Counter(system for systems in found.values() for system in systems)
        parts = {system: re.split(r"[#/]", system)[-1] for system in used}
        chosen = {s for s in used if notation is None or notation in (s, parts[s])}
        if len(chosen) != 1 and (used or notation is not None):
            systems = sorted(used, key=lambda s: (-used[s], s))
            listed = FindingModel.listed([f"`{parts[s]}`" for s in systems], limit=settings.REPORT_TERMS)
            none = f", and none is `{notation}`" if notation is not None else ""
            raise ValueError(
                (
                    f"The terms of `{filename}` have codes in {len(used)} systems{none}: {listed}. Specify the one to use "
                    "by `notation`. [whyqd:term-list-codes]"
                )
            )
        codes = {concept: [c for s in chosen for c in systems.get(s, ())] for concept, systems in found.items()}
        if several := sorted(str(concept) for concept, values in codes.items() if len(values) > 1):
            listed = FindingModel.listed([f"`{iri}`" for iri in several], limit=settings.REPORT_TERMS)
            system = FindingModel.listed([f"`{parts[s]}`" for s in sorted(chosen)])
            raise ValueError(
                (
                    f"`{filename}` has terms with several codes in one system, {system}, so none identifies them: "
                    f"{listed}. Specify another system by `notation`. [whyqd:term-list-codes]"
                )
            )
        system = None if used.keys() <= {str(XSD.string)} else next(iter(chosen))
        return {concept: values[0] for concept, values in codes.items() if values}, system

    def cut(
        self, *, graph: Graph, is_skos: bool, terms: dict[str, TermModel], roots: list[str], filename: str
    ) -> dict[str, TermModel]:
        """The terms under the roots, and each retired term whose replacement, or a term to consider, is among them."""
        from rdflib import RDFS, URIRef

        if missing := [root for root in roots if (None, None, URIRef(root)) not in graph and root not in terms]:
            raise ValueError(
                (
                    f"`{filename}` has no {FindingModel.listed([f'`{m}`' for m in missing])} from which to derive a "
                    "branch. Specify roots among its classes or concepts. [whyqd:term-list-root]"
                )
            )
        broader = URIRef(f"{self.SKOS}broader") if is_skos else RDFS.subClassOf
        kept = {str(s) for root in roots for s in graph.transitive_subjects(broader, URIRef(root)) if str(s) in terms}
        while forwarded := {
            iri
            for iri, term in terms.items()
            if iri not in kept and term.deprecated and kept.intersection(term.replacedBy + term.consider)
        }:
            kept |= forwarded
        return {iri: terms[iri] for iri in kept}

    def first(self, *, graph: Graph, subject: URIRef, predicates: tuple[str, ...], language: str | None) -> str | None:
        """The first value the predicates give, in their order: a literal in `language`, else one with none."""
        from rdflib import Literal, URIRef

        for predicate in predicates:
            values = list(graph.objects(subject, URIRef(predicate)))
            if language is not None:
                tagged = [v for v in values if isinstance(v, Literal) and v.language == language]
                values = tagged or [v for v in values if not (isinstance(v, Literal) and v.language)]
            if values:
                return str(sorted(values)[0])
        return None

    def all(self, *, graph: Graph, subject: URIRef, predicates: tuple[str, ...]) -> list[str]:
        """Every value the predicates give, as text, in order."""
        from rdflib import URIRef

        return sorted({str(v) for predicate in predicates for v in graph.objects(subject, URIRef(predicate))})
