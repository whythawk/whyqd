# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import json
from pathlib import Path
from typing import ClassVar

import whyqd.models
from whyqd.config.patterns import PythonPatterns
from whyqd.config.settings import settings
from whyqd.dtypes import FieldType
from whyqd.models import RulesModel
from whyqd.parsers.catalogue import CatalogueParser
from whyqd.parsers.format import FormatParser


class VocabularyParser:
    """What each key of a definition means, as linked data: the [JSON-LD](https://www.w3.org/TR/json-ld11/) context a
    definition names, and the whyqd vocabulary, for what no standard describes, as Turtle and JSON-LD.

    All three are generated from one table, `whyqd/config/vocabulary.json`: each key with the term it means, and, where
    a key means something else under another (a field's `name` is CSV on the Web's, a definition's whyqd's), the terms
    that change there, as JSON-LD 1.1's property-scoped contexts write them. A whyqd term's description is its model
    field's own, named in the table, so a meaning is written once; the actions are a SKOS concept scheme, from the
    action catalogue. whyqd reads its own keys and holds no JSON-LD processor: these files are for other readers.

    Examples:
      ```python
      from whyqd.parsers.vocabulary import VocabularyParser

      vocabulary = VocabularyParser()
      vocabulary.context()  # {"@context": {"@version": 1.1, "wq": "https://w3id.org/whyqd/ns#", ...}}
      vocabulary.save()  # after a change to the table or the models
      ```
    """

    TABLE: ClassVar[Path] = Path(__file__).resolve().parents[1] / "config" / "vocabulary.json"
    # The context's prefix for whyqd's terms, since a transform's key `whyqd` is a term in the same context
    PREFIX: ClassVar[str] = "wq"
    # The vocabulary's own prefix, where no key of a definition can meet it
    WRITTEN: ClassVar[str] = "whyqd"
    SCOPE: ClassVar[str] = "#"
    SCHEME: ClassVar[str] = "actionScheme"
    # The table's scope naming each type a field's `type` may hold
    TYPED: ClassVar[str] = "typed"
    PAGE: ClassVar[str] = "index.md"
    # The rule under a three-column table's heading on the page, its terms' and its actions'
    THREE_COLUMNS: ClassVar[str] = "|---|---|---|"
    TURTLE_FILE: ClassVar[str] = "vocabulary.ttl"
    JSONLD_FILE: ClassVar[str] = "vocabulary.jsonld"
    FILES: ClassVar[tuple[str, ...]] = (FormatParser.CONTEXT_FILE, TURTLE_FILE, JSONLD_FILE)
    # What a statement's object is: an IRI, or a literal's text
    IRI: ClassVar[str] = "iri"
    LITERAL: ClassVar[str] = "literal"
    STANDARD: ClassVar[dict[str, str]] = {
        "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
        "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
        "owl": "http://www.w3.org/2002/07/owl#",
        "skos": "http://www.w3.org/2004/02/skos/core#",
    }
    read: ClassVar[dict | None] = None

    def table(self) -> dict:
        """The table, read once."""
        if VocabularyParser.read is None:
            VocabularyParser.read = json.loads(self.TABLE.read_text(encoding=settings.FILE_ENCODING))
        return VocabularyParser.read

    @property
    def namespace(self) -> str:
        """The vocabulary's IRI, its terms' each that and `#` and the term."""
        return self.context()["@context"][self.PREFIX].removesuffix(self.SCOPE)

    def context(self) -> dict:
        """The JSON-LD context a definition names, its shared scopes written out where the table names them."""
        table = self.table()
        return {"@context": {"@version": 1.1} | table["prefixes"] | self.resolved(table["context"])}

    def scope(self, name: str) -> dict:
        """One of the table's shared scopes, by name."""
        return self.table()["scopes"][name]

    def resolved(self, value):
        if isinstance(value, dict):
            return {
                k: self.resolved(
                    self.scope(v.removeprefix(self.SCOPE)) if k == "@context" and isinstance(v, str) else v
                )
                for k, v in value.items()
            }
        return value

    def terms(self) -> dict[str, tuple[str, str]]:
        """Every whyqd term, by its name, with what it is (`rdf:Property` or `rdfs:Datatype`) and its description."""
        own = f"{self.PREFIX}:"
        context = self.context()["@context"]
        found = set()
        self.collect(value=context, found=found)
        types = {v.removeprefix(own) for v in self.scope(self.TYPED).values() if v.startswith(own)}
        comments = self.table()["comments"]
        terms = {}
        for name in sorted(found):
            if name in types:
                terms[name] = ("rdfs:Datatype", FieldType(name).describe)
            else:
                terms[name] = ("rdf:Property", self.described(comments[f"{own}{name}"]))
        mapped = context["rules"]["@context"]
        for key, field in RulesModel.model_fields.items():
            name = field.alias or key
            if name not in mapped:
                terms[name] = ("rdf:Property", field.description)
        return terms

    def collect(self, *, value: dict, found: set[str]) -> None:
        """Each whyqd term a context names, at any depth."""
        own = f"{self.PREFIX}:"
        for term in value.values():
            named = term.get("@id") if isinstance(term, dict) else term
            if isinstance(named, str) and named.startswith(own):
                found.add(named.removeprefix(own))
            if isinstance(term, dict) and isinstance(term.get("@context"), dict):
                self.collect(value=term["@context"], found=found)

    def described(self, source: str) -> str:
        """A term's description: a model field's, named `Model.field`, or the table's own sentence."""
        model, _, name = source.partition(".")
        if " " in source or not name:
            return source
        fields = getattr(whyqd.models, model).model_fields
        return next(f.description for key, f in fields.items() if name in (key, f.alias))

    def statements(self) -> list[tuple[str, str, tuple[str, str]]]:
        """The vocabulary as statements: a subject, a predicate, and an object, either an IRI or a literal."""
        version = settings.FORMAT_CURRENT
        ontology = f"<{self.namespace}>"
        said = [
            (ontology, "rdf:type", (self.IRI, "owl:Ontology")),
            (ontology, "rdfs:label", (self.LITERAL, self.WRITTEN)),
            (ontology, "rdfs:comment", (self.LITERAL, "Terms for whyqd's definitions where no standard has one.")),
            (ontology, "owl:versionInfo", (self.LITERAL, version)),
            (ontology, "owl:versionIRI", (self.IRI, f"<{self.namespace}/{version}>")),
        ]
        for name, (kind, comment) in self.terms().items():
            term = f"{self.WRITTEN}:{name}"
            label = PythonPatterns.CAMEL_BREAK.sub(" ", name).lower()
            said += [
                (term, "rdf:type", (self.IRI, kind)),
                (term, "rdfs:label", (self.LITERAL, label)),
                (term, "rdfs:comment", (self.LITERAL, comment)),
                (term, "rdfs:isDefinedBy", (self.IRI, ontology)),
            ]
        scheme = f"{self.WRITTEN}:{self.SCHEME}"
        said += [
            (scheme, "rdf:type", (self.IRI, "skos:ConceptScheme")),
            (scheme, "rdfs:label", (self.LITERAL, "whyqd's actions")),
            (scheme, "rdfs:isDefinedBy", (self.IRI, ontology)),
        ]
        for entry in CatalogueParser().build().actions:
            action = f"{self.WRITTEN}:{entry.name}"
            said += [
                (action, "rdf:type", (self.IRI, "skos:Concept")),
                (action, "skos:notation", (self.LITERAL, entry.name)),
                (action, "skos:prefLabel", (self.LITERAL, entry.title)),
                (action, "skos:definition", (self.LITERAL, entry.description)),
                (action, "skos:inScheme", (self.IRI, scheme)),
                (scheme, "skos:hasTopConcept", (self.IRI, action)),
            ]
        return said

    def prefixes(self) -> dict[str, str]:
        return {self.WRITTEN: f"{self.namespace}{self.SCOPE}"} | self.STANDARD

    def turtle(self) -> str:
        """The vocabulary as [Turtle](https://www.w3.org/TR/turtle/), one subject at a time."""
        lines = [f"@prefix {prefix}: <{iri}> ." for prefix, iri in self.prefixes().items()]
        subjects = {}
        for subject, predicate, obj in self.statements():
            subjects.setdefault(subject, []).append((predicate, obj))
        for subject, said in subjects.items():
            parts = [f"{p} {o if kind == self.IRI else json.dumps(o, ensure_ascii=False)}" for p, (kind, o) in said]
            lines += ["", f"{subject}\n    " + " ;\n    ".join(parts) + " ."]
        return "\n".join(lines) + "\n"

    def jsonld(self) -> dict:
        """The vocabulary as JSON-LD, each subject a node."""
        nodes = {}
        for subject, predicate, (kind, obj) in self.statements():
            node = nodes.setdefault(subject, {"@id": subject.strip("<>")})
            if predicate == "rdf:type":
                node.setdefault("@type", []).append(obj)
                continue
            value = {"@id": obj.strip("<>")} if kind == self.IRI else obj
            node.setdefault(predicate, []).append(value)
        return {"@context": self.prefixes(), "@graph": list(nodes.values())}

    def written(self) -> dict[str, str]:
        """Each file's text, by its name, as `save` writes it."""
        return {
            FormatParser.CONTEXT_FILE: json.dumps(self.context(), indent=2, ensure_ascii=False) + "\n",
            self.TURTLE_FILE: self.turtle(),
            self.JSONLD_FILE: json.dumps(self.jsonld(), indent=2, ensure_ascii=False) + "\n",
        }

    def save(self) -> None:
        """Write the context and the vocabulary for the current format, after a change to the table or the models."""
        directory = FormatParser.JSON_SCHEMAS / settings.FORMAT_CURRENT
        for name, text in self.written().items():
            (directory / name).write_text(text, encoding=settings.FILE_ENCODING)

    def served(self, *, directory: Path) -> dict[Path, str]:
        """Each file the documentation serves, by its path under `directory`, at the path its IRI names: the vocabulary
        and its page under `ns/`, again under `ns/<version>/` for the version's IRI, the current format's context
        under `formats/<version>/`, and every format's JSON Schemas beside it, 1.x's among them, each as the package
        holds it."""
        version = settings.FORMAT_CURRENT
        held = FormatParser.JSON_SCHEMAS / version
        vocabulary = directory / self.namespace.rpartition("/")[2]
        formats = directory / FormatParser.JSON_SCHEMA_ROOT.rpartition("/")[2]
        files = {vocabulary / self.PAGE: self.page()}
        for name in (self.TURTLE_FILE, self.JSONLD_FILE):
            text = (held / name).read_text(encoding=settings.FILE_ENCODING)
            files |= {vocabulary / name: text, vocabulary / version / name: text}
        files[formats / version / FormatParser.CONTEXT_FILE] = (held / FormatParser.CONTEXT_FILE).read_text(
            encoding=settings.FILE_ENCODING
        )
        for each in settings.FORMAT_VERSIONS:
            for kind in FormatParser().kinds(version=each):
                name = f"{kind}.json"
                files[formats / each / name] = (FormatParser.JSON_SCHEMAS / each / name).read_text(
                    encoding=settings.FILE_ENCODING
                )
        return files

    def serve(self, *, directory: Path | str) -> list[Path]:
        """Write the files the documentation serves into `directory`, the documentation's own, after `save`.

        Returns:
          The files written.
        """
        files = self.served(directory=Path(directory))
        for path, text in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding=settings.FILE_ENCODING)
        return list(files)

    def page(self) -> str:
        """The vocabulary's page: what it is, its files, and each term and action, each anchored by its name, as its
        IRI's fragment names it."""
        version = settings.FORMAT_CURRENT
        formats = f"../{FormatParser.JSON_SCHEMA_ROOT.rpartition('/')[2]}"
        lines = [
            "# The whyqd vocabulary",
            "",
            f"Terms for whyqd's definitions where no standard has one, at `{self.namespace}{self.SCOPE}`, version "
            f"{version}. Every other key of a definition uses a standard's term, as the JSON-LD context specifies. This "
            "page is generated from whyqd's code, as are the files it links.",
            "",
            "## Files",
            "",
            "| File | Contains |",
            "|---|---|",
            f"| [`{self.TURTLE_FILE}`]({self.TURTLE_FILE}) | The vocabulary, as Turtle |",
            f"| [`{self.JSONLD_FILE}`]({self.JSONLD_FILE}) | The vocabulary, as JSON-LD |",
            f"| [`{FormatParser.CONTEXT_FILE}`]({formats}/{version}/{FormatParser.CONTEXT_FILE}) | The JSON-LD context "
            f"a definition in format {version} names, mapping each of its keys to a term |",
            *(
                f"| [`{each}/{kind}.json`]({formats}/{each}/{kind}.json) | The JSON Schema of a `{kind}` definition, as "
                f"format {each} saves it |"
                for each in reversed(settings.FORMAT_VERSIONS)
                for kind in FormatParser().kinds(version=each)
            ),
            "",
            "## Terms",
            "",
            "| Term | Is | Meaning |",
            self.THREE_COLUMNS,
        ]
        for name, (kind, comment) in self.terms().items():
            meaning = comment.replace("|", "\\|")
            lines.append(f'| <a id="{name}"></a>`{self.WRITTEN}:{name}` | {kind.partition(":")[2]} | {meaning} |')
        lines += ["", "## Actions", "", "| Action | Name | What it does |", self.THREE_COLUMNS]
        for entry in CatalogueParser().build().actions:
            lines.append(
                f'| <a id="{entry.name}"></a>`{self.WRITTEN}:{entry.name}` | {entry.title} | {entry.description} |'
            )
        return "\n".join(lines) + "\n"
