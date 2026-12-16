# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar, TYPE_CHECKING

from whyqd.core.base import BaseDefinition
from whyqd.dtypes import FindingKind, SourceTermFinding, TermMatch, TermUnproposed
from whyqd.models import ChecksumModel, CorrespondenceModel, FindingModel, MappingModel, ReferenceModel
from whyqd.parsers.correspondence import CorrespondenceParser

if TYPE_CHECKING:
    from whyqd.core.crosswalk import CrosswalkDefinition


class CorrespondenceDefinition(BaseDefinition):
    """One version of a correspondence: a source's terms, or one list's terms, mapped onto a term list's terms or a
    destination schema's fields, each mapping with its reason, in the shape of an SSSOM mapping set.

    A `CATEGORISE` action references a correspondence by its `correspondence`: where it is published or kept, its
    release, and the checksum of the copy relied on. whyqd reads that copy from those given to it, then from those it
    holds, and fetches one only when asked; a stored copy whose checksum differs from the reference is an error.

    Parameters:
      source: A path to a saved correspondence, or a dictionary conforming to the CorrespondenceModel.

    Examples:
      ```python
      import whyqd as qd

      features = qd.CorrespondenceDefinition(source="lab-features-2026-12.correspondence")
      features.store(directory="store")
      action["correspondence"] = features.reference(source="correspondences/lab-features.correspondence")
      ```
    """

    # Each finding's kind, and what its message says, its source terms and cells filled in
    FINDINGS: ClassVar[dict[SourceTermFinding, tuple[FindingKind, str]]] = {
        SourceTermFinding.UNMAPPED: (
            FindingKind.WARNING,
            "does not map {names}{held}. Map each term, to `sssom:NoTermFound` if it has no destination term.",
        ),
        SourceTermFinding.NO_TERM_FOUND: (
            FindingKind.FACT,
            "maps {names}{held} to `sssom:NoTermFound`, so each deliberately has no destination term.",
        ),
        SourceTermFinding.SEVERAL: (
            FindingKind.ERROR,
            (
                "maps {names}{held} each to several destination terms, so no transform can use it. Remove all but "
                "one mapping for each."
            ),
        ),
    }
    # Each kind of source term a proposal gives no mapping, and what its message says, its source terms and cells filled in
    UNPROPOSED: ClassVar[dict[TermUnproposed, tuple[FindingKind, str]]] = {
        TermUnproposed.UNMATCHED: (
            FindingKind.FACT,
            "has no mapping that matches {names}{held}, so none is proposed. Map each term yourself.",
        ),
        TermUnproposed.MIXED: (
            FindingKind.WARNING,
            (
                "has mappings that match {names}{held} to different destination terms, so none is proposed. Map each "
                "term yourself."
            ),
        ),
    }

    def __init__(self, *, source: Path | str | CorrespondenceModel | dict | None = None) -> None:
        super().__init__(model_name=CorrespondenceParser.SUFFIX)
        self.correspondences = CorrespondenceParser()
        if source is not None:
            self.set(correspondence=source)

    @property
    def get(self) -> CorrespondenceModel | None:
        """The correspondence's model, or `None` before one is set."""
        return self.model

    def set(self, *, correspondence: Path | str | CorrespondenceModel | dict) -> None:
        """Set the correspondence.

        Parameters:
          correspondence: A dictionary, or path to a saved correspondence, conforming to the CorrespondenceModel.
        """
        self.model = self.definitions.build(kind=CorrespondenceModel, source=correspondence)

    def add(self, *, mappings: Iterable[MappingModel | dict], release: str | None = None) -> None:
        """Add mappings, each a source term to a term, or to `sssom:NoTermFound` where it has none, as a crosswalk's
        `unmapped` asks; the correspondence checked again whole. Its checksum changes with its mappings, so an action
        referencing it is referenced again: give it a new `release` here or with `set`.

        A source term meaningless for the list, or with no term in it, maps to `sssom:NoTermFound`, its `reason.comment`
        saying why, so a considered "nothing" stays apart from one never looked at; a lossy match maps to the nearer
        term with a broader `predicate`, such as `skos:broadMatch`, and a `confidence` where it helps. No mapping stands
        for every source term not otherwise named, as such a rule would let a new source term pass unseen.

        Parameters:
          mappings: The mappings to add, each a `MappingModel` or a dictionary conforming to one.
          release: The correspondence's new version; its own kept where none is given.

        Raises:
          ValueError: If a mapping has no subject or no object.

        Examples:
          ```python
          left = crosswalk.unmapped(data_source=DATASOURCE)[3]  # {"operon": 4}
          unmapped = {"objectId": "sssom:NoTermFound", "reason": {"comment": "no term for an operon in this list"}}
          features.add(mappings=[{"subjectLabel": label} | unmapped for label in left], release="2027-01")
          ```
        """
        added = [m if isinstance(m, MappingModel) else MappingModel(**m) for m in mappings]
        written = self.model.model_dump() | {"mappings": [*self.model.mappings, *added]}
        self.model = CorrespondenceModel(**(written | ({"release": release} if release else {})))

    def derive_model(
        self, *, crosswalk: CrosswalkDefinition, release: str, field: str | None = None
    ) -> list[FindingModel]:
        """Derive a correspondence from a crosswalk's own actions, so a stored crosswalk seeds one.

        Given a destination `field` referencing a term list, each source term the crosswalk's `CATEGORISE` actions
        assign to one of the list's terms; without one, each source column an action maps to one destination field, as
        `RENAME` does, or a `CATEGORISE` from its source column, the destination schema the object. Each mapping keeps
        its action's reason. An action reading several columns together maps no one column, and is left out.

        Parameters:
          crosswalk: The crosswalk, its schemas read.
          release: The correspondence's version, which a reference names.
          field: A destination field referencing a term list, for its terms; its columns where none.

        Raises:
          ValueError: If `field` is not a destination field referencing a term list.

        Returns:
          Each action left out, as a fact naming its place and why.

        Examples:
          ```python
          import whyqd as qd

          features = qd.CorrespondenceDefinition()
          left = features.derive_model(crosswalk=crosswalk, release="2026-12", field="track_feature")
          columns = qd.CorrespondenceDefinition()
          columns.derive_model(crosswalk=crosswalk, release="2026-12")
          ```
        """
        self.model, left = self.correspondences.derive(crosswalk=crosswalk, release=release, field=field)
        return left

    def diagnose(self, *, source_terms: dict[bool | str, int] | Iterable[bool | str]) -> list[FindingModel]:
        """Where a source's terms fall short of this correspondence, one finding for each way, its source terms listed:
        a source term it does not map, a warning, since a run referencing it would fail; one it maps to
        `sssom:NoTermFound`, a fact, with no term on purpose; and one mapped to several objects, an error, since no run
        can apply it.

        Parameters:
          source_terms: A source's terms, with their counts as `FieldsCRUD.source_terms` gives them, or without.

        Examples:
          ```python
          source_terms = schema.fields.source_terms(name="Feature type", terms=df)
          for finding in features.diagnose(source_terms=source_terms):
              print(finding.code, finding.message)
          ```
        """
        return self.findings(
            name=self.model.name,
            found=self.correspondences.diagnose(model=self.model, source_terms=source_terms),
            says=self.FINDINGS,
            source_terms=source_terms,
        )

    def propose_model(
        self,
        *,
        correspondence: CorrespondenceDefinition,
        source_terms: dict[bool | str, int] | Iterable[bool | str],
        release: str,
        match: TermMatch | str = TermMatch.EXACT,
        source: str | None = None,
    ) -> list[FindingModel]:
        """Propose mappings for a source's terms, or a schema's column names, from a correspondence given: each source
        term matched against its subjects, as written, then case-folded, then by its words alone, punctuation and
        blanks parting them, up to the level `match` declares, the first level at which any subject matches deciding. A
        matched source term takes that subject's predicate and object, `sssom:NoTermFound` among them, as a
        `semapv:LexicalMatching` mapping with the text it matched on and the steps that text needed; a source term whose
        matching subjects are mapped to different objects is given none.

        A proposal is evidence, never applied. Each mapping references the correspondence given in `reason.reference`,
        which an action categorising by a mapping taken from it references too; a mapping taken is the wrangler's
        curation, its `reason.justification` changed to say so.

        Parameters:
          correspondence: The correspondence to propose from, whose object the proposal maps onto.
          source_terms: A source's terms, with their counts as `FieldsCRUD.source_terms` gives them, or without; or
            column names.
          release: The proposal's version.
          match: How far a source term may be normalised to match, a `TermMatch` or its value: `exact`, the default,
            `case`, or `punctuation`.
          source: Where the correspondence given is kept, where it is private, for its reference.

        Raises:
          ValueError: If the correspondence given has no IRI and no `source` is given.

        Returns:
          For each kind of source term given no mapping, a finding listing them: one matching no subject, a fact; one
          whose subjects disagree, a warning.

        Examples:
          ```python
          import whyqd as qd

          features = qd.CorrespondenceDefinition(source="lab-features-2026-12.correspondence")
          source_terms = schema.fields.source_terms(name="Feature type", terms=df)
          proposal = qd.CorrespondenceDefinition()
          left = proposal.propose_model(
              correspondence=features, source_terms=source_terms, release="2027-01", match="punctuation",
              source="correspondences/lab-features.correspondence",
          )
          columns = proposal.propose_model(
              correspondence=columns_before, source_terms=[field.name for field in schema.fields.get_all()],
          release="2027-01" )
          ```
        """
        given = correspondence.get
        reference = self.correspondences.reference(model=given, source=source)
        self.model, left = self.correspondences.propose(
            model=given, reference=reference, source_terms=source_terms, release=release, match=TermMatch(match)
        )
        return self.findings(name=given.name, found=left, says=self.UNPROPOSED, source_terms=source_terms)

    def findings(
        self,
        *,
        name: str,
        found: dict[SourceTermFinding | TermUnproposed, Iterable[str]],
        says: dict[SourceTermFinding | TermUnproposed, tuple[FindingKind, str]],
        source_terms: dict[bool | str, int] | Iterable[bool | str],
    ) -> list[FindingModel]:
        """One finding for each kind of source term found, its source terms listed and, where `source_terms` has counts,
        their cells."""
        counts = source_terms if isinstance(source_terms, dict) else {}
        listed = []
        for why, named in found.items():
            if not named:
                continue
            kind, message = says[why]
            names = FindingModel.listed([f"`{source_term}`" for source_term in named])
            cells = sum(n for source_term, n in counts.items() if str(source_term) in named) if counts else None
            held = f", in {cells} cells" if cells else ""
            message = f"Correspondence `{name}` {message.format(names=names, held=held)}"
            listed.append(FindingModel(code=why.value, kind=kind, message=message, count=cells))
        return listed

    @property
    def checksum(self) -> ChecksumModel:
        """The checksum of what the correspondence says, which a reference pins."""
        return self.correspondences.checksum(model=self.model)

    def reference(self, *, source: str | None = None) -> ReferenceModel:
        """A reference to the correspondence, for an action's `correspondence`.

        Parameters:
          source: Where a private correspondence is kept; a published one is referenced by its IRI.

        Raises:
          ValueError: If it has no IRI and no `source` is given.
        """
        return self.correspondences.reference(model=self.model, source=source)

    def store(self, *, directory: Path | str | None = None) -> Path:
        """Save a copy among the stored copies, under its checksum, so a reference to it is found there.

        Parameters:
          directory: The folder of stored copies, where it is not `settings.WHYQD_STORE`.

        Raises:
          ValueError: If no folder is given and `settings.WHYQD_STORE` names none.

        Returns:
          The stored copy's path.
        """
        return self.correspondences.store(model=self.model, directory=directory)
