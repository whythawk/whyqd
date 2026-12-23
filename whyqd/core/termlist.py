# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pathlib import Path

from whyqd.core.base import BaseDefinition
from whyqd.models import ChecksumModel, FindingModel, ReferenceModel, TermListModel
from whyqd.parsers.termlist import TermListParser
from whyqd.sources.ontology import OntologyParser


class TermListDefinition(BaseDefinition):
    """Define a term list: one version of a list of terms, published or private, for a field's categories.

    A field references a term list in its `termList`, by its address, its version, and a checksum. whyqd looks for that
    version in the term lists you specify, then among your stored copies, and downloads one only if you ask it to. A
    stored copy that has changed is an error.

    Parameters:
      source: A saved term list's path, a dictionary conforming to the [TermListModel][whyqd.models.TermListModel], or
        the model.

    Examples:
      ```python
      import whyqd as qd

      reliefs = qd.TermListDefinition(
          source={
              "name": "reliefs",
              "release": "2026-04",
              "terms": [
                  {"code": "EPR", "label": "Empty property relief"},
                  {"code": "SBR", "label": "Small business rate relief"},
              ],
          }
      )
      ```
    """

    def __init__(self, *, source: Path | str | TermListModel | dict | None = None) -> None:
        super().__init__(model_name=TermListParser.SUFFIX)
        self.lists = TermListParser()
        if source is not None:
            self.set(term_list=source)

    @property
    def get(self) -> TermListModel | None:
        """The term list's model, or `None` if you have not derived or set one."""
        return self.model

    def set(self, *, term_list: Path | str | TermListModel | dict) -> None:
        """Create the term list, or import a saved one. It replaces any there already.

        Parameters:
          term_list: A saved term list's path, a dictionary conforming to the
            [TermListModel][whyqd.models.TermListModel], or the model.
        """
        self.model = self.definitions.build(kind=TermListModel, source=term_list)

    def derive_model(
        self,
        *,
        source: Path | str,
        mimetype: str | None = None,
        release: str | None = None,
        roots: list[str] | None = None,
        iri: str | None = None,
        name: str | None = None,
        language: str = OntologyParser.LANGUAGE,
        notation: str | None = None,
    ) -> None:
        """Derive a term list from a publisher's file, an OWL ontology or a SKOS concept scheme.

        This needs the `rdf` extra.

        Parameters:
          source: The file's path, or its address on the web.
          mimetype: The file's media type, if its name does not end in a known suffix: `application/rdf+xml`,
            `text/turtle`, `application/ld+json`, or `application/n-triples`.
          release: The term list's version, if the file does not state one.
          roots: The IRIs of terms, to derive only those terms and the ones below them. By default, the whole list. A
            retired term is included if what replaces it is.
          iri: The IRI of the ontology or concept scheme, if the file contains several.
          name: The term list's name. By default, its title, or the last part of its IRI.
          language: The language of the term labels, such as `fr`. If a term has no label in that language, its label
            without a language is used.
          notation: The code system to use, if the publisher gives each term a code in several. Specify its IRI, or the
            IRI's last part, such as `ISO_3166_1_ALPHA_3`.

        Raises:
          ImportError: If the `rdf` extra is not installed.
          ValueError: If the file contains no term list, or has no version and you do not specify one; if a root is not
            one of its terms; or if its codes are in several systems and you do not specify one.

        Examples:
          Using [EDAM](https://edamontology.org), an ontology of bioinformatics:

          ```python
          edam = qd.TermListDefinition()
          edam.derive_model(source="edam-1.25.owl", name="edam")
          print(edam.get.iri, edam.get.release)
          ```

          ```text
          http://edamontology.org 1.25-20200618T0915Z
          ```
        """
        self.model = OntologyParser().read(
            source=source,
            mimetype=mimetype,
            release=release,
            roots=roots,
            iri=iri,
            name=name,
            language=language,
            notation=notation,
        )

    @property
    def checksum(self) -> ChecksumModel:
        """The checksum of the term list's content, by which a reference identifies this version.

        It covers everything but the term list's name, UUID, and version history.
        """
        return self.lists.checksum(model=self._defined())

    def reference(self, *, source: str | None = None) -> ReferenceModel:
        """Return a reference to this version of the term list, for a field's `termList`.

        Parameters:
          source: Where the term list is saved, if it is private. A published one is referenced by its IRI.

        Returns:
          The reference's model.

        Raises:
          ValueError: If the term list has no IRI, and you do not specify `source`.

        Examples:
          ```python
          reference = reliefs.reference(source="reliefs.termlist")
          relief = {"name": "relief", "type": "string", "termList": reference}
          schema = qd.SchemaDefinition(
              source={"name": "rates", "fields": [relief]}, term_lists=[reliefs]
          )
          categories = schema.fields.get_constraints(name="relief").category
          print([category.name for category in categories])
          ```

          ```text
          ['Empty property relief', 'Small business rate relief']
          ```
        """
        return self.lists.reference(model=self._defined(), source=source)

    def store(self, *, directory: Path | str | None = None) -> Path:
        """Store a copy, named by its checksum, so that whyqd can find it from a reference.

        Parameters:
          directory: The folder for stored copies. By default, the one set as `WHYQD_STORE`, which is where whyqd looks
            for them.

        Returns:
          The copy's path.

        Raises:
          ValueError: If you do not specify a folder, and `WHYQD_STORE` is not set.
        """
        return self.lists.store(model=self._defined(), directory=directory)

    def changes(self, *, to: TermListDefinition | TermListModel) -> list[FindingModel]:
        """Compare this version of the term list with another, and report each term that differs.

        A term may be added, removed, or retired, or have a new term label. whyqd matches terms by IRI, or by code in a
        private list, so a term with a new label is still the same term.

        Parameters:
          to: The other version.

        Returns:
          A finding for each change, each a fact. For a retired term, it includes what replaces it, or what to consider
          instead.

        Examples:
          ```python
          later = qd.TermListDefinition(
              source={
                  "name": "reliefs",
                  "release": "2026-10",
                  "terms": [
                      {"code": "EPR", "label": "Empty premises relief"},
                      {"code": "CHR", "label": "Charity relief"},
                  ],
              }
          )
          for finding in reliefs.changes(to=later):
              print(finding.code)
          ```

          ```text
          term-relabelled
          term-removed
          term-added
          ```
        """
        return self.lists.changes(was=self._defined(), now=to._defined() if isinstance(to, TermListDefinition) else to)
