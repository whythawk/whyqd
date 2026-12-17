# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pathlib import Path

from whyqd.core.base import BaseDefinition
from whyqd.models import ChecksumModel, FindingModel, ReferenceModel, TermListModel
from whyqd.parsers.termlist import TermListParser
from whyqd.sources.ontology import OntologyParser


class TermListDefinition(BaseDefinition):
    """One version of a list of terms a field's categories are drawn from, published or private.

    A field references a list by its `termList`: where the list is published or kept, its release, and the checksum of
    the copy relied on. whyqd reads that copy from the lists given to it, then from those it holds, and fetches one only
    when asked; a stored copy whose checksum differs from the reference is an error.

    Parameters:
      source: A path to a saved term list, or a dictionary conforming to the TermListModel.

    Examples:
      ```python
      import whyqd as qd

      formats = qd.TermListDefinition(source="edam-formats-1.25.termlist")
      formats.store(directory="term-lists")
      field["termList"] = formats.reference()
      ```
    """

    def __init__(self, *, source: Path | str | TermListModel | dict | None = None) -> None:
        super().__init__(model_name=TermListParser.SUFFIX)
        self.lists = TermListParser()
        if source is not None:
            self.set(term_list=source)

    @property
    def get(self) -> TermListModel | None:
        """The term list's model, or `None` before one is set."""
        return self.model

    def set(self, *, term_list: Path | str | TermListModel | dict) -> None:
        """Set the term list.

        Parameters:
          term_list: A dictionary, or path to a saved term list, conforming to the TermListModel.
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
        """Import the term list a publisher's file holds, an OWL ontology or a SKOS concept scheme, with the `rdf` extra.

        Parameters:
          source: The file's path, or a URI, downloaded first.
          mimetype: The file's media type, where its suffix does not say it: `application/rdf+xml`, `text/turtle`,
            `application/ld+json`, or `application/n-triples`.
          release: The list's version, where the file states none.
          roots: The terms, by IRI, whose branches to cut the list to, such as a format field's formats; the whole
            list where none. A retired term stays where its replacement, or a term to consider, is in the cut.
          iri: The ontology or concept scheme to read, where the file holds several.
          name: The list's machine-readable name; its title, or its IRI's last part, where none.
          language: The language of the labels to read, by its tag, `en` by default; a label with no tag is read where
            none is in it.
          notation: The system of the terms' codes, if the publisher gives each a code in several: its IRI, or the
            IRI's last part, such as `ISO_3166_1_ALPHA_3`.

        Raises:
          ImportError: If the `rdf` extra is not installed.
          ValueError: If the file cannot be read as a list, states no version where none is declared, or another, a
            root is not one of its terms, or its terms have codes in several systems and none is specified.

        Examples:
          ```python
          import whyqd as qd

          formats = qd.TermListDefinition()
          formats.derive_model(source="EDAM_1.25.owl", roots=["http://edamontology.org/format_1915"])
          formats.save()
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
        """The checksum of what the list says, which a reference pins."""
        return self.lists.checksum(model=self.model)

    def reference(self, *, source: str | None = None) -> ReferenceModel:
        """A reference to the list, for a field's `termList`.

        Parameters:
          source: Where a private list is kept; a published list is referenced by its IRI.

        Raises:
          ValueError: If the list has no IRI and no `source` is given.
        """
        return self.lists.reference(model=self.model, source=source)

    def store(self, *, directory: Path | str | None = None) -> Path:
        """Save a copy among the stored copies, under its checksum, so a reference to it is found there.

        Parameters:
          directory: The folder of stored copies, where it is not `settings.WHYQD_STORE`.

        Raises:
          ValueError: If no folder is given and `settings.WHYQD_STORE` names none.

        Returns:
          The stored copy's path.
        """
        return self.lists.store(model=self.model, directory=directory)

    def changes(self, *, to: TermListDefinition | TermListModel) -> list[FindingModel]:
        """Each term that differs in another version of this list, each a fact: retired, with what replaces it or what
        to consider; removed; relabelled; or added. A term is matched across versions by its IRI, or its code in a
        private list, so a relabel is a change to one term, never a removal and an addition.

        Parameters:
          to: The other version.

        Examples:
          ```python
          import whyqd as qd

          was = qd.TermListDefinition(source="edam-1.25.termlist")
          for finding in was.changes(to=qd.TermListDefinition(source="edam-1.26.termlist")):
              print(finding.code, finding.message)
          ```
        """
        return self.lists.changes(was=self.model, now=to.get if isinstance(to, TermListDefinition) else to)
