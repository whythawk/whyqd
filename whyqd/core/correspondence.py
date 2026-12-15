# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar, TYPE_CHECKING

from whyqd.core.base import BaseDefinition
from whyqd.dtypes import FindingKind, LabelGap, LabelMatch, LabelUnproposed
from whyqd.models import ChecksumModel, CorrespondenceModel, FindingModel, MappingModel, ReferenceModel
from whyqd.parsers.correspondence import CorrespondenceParser

if TYPE_CHECKING:
    from whyqd.core.crosswalk import CrosswalkDefinition


class CorrespondenceDefinition(BaseDefinition):
    """One version of a correspondence: a source's labels, or one list's terms, mapped onto a term list's terms or a
    destination schema's fields, each mapping with its reason, in the shape of an SSSOM mapping set.

    A `CATEGORISE` action cites a correspondence by its `correspondence`: where it is published or kept, its release,
    and the checksum of the copy relied on. whyqd reads that copy from those given to it, then from those it holds, and
    fetches one only when asked; a held copy whose checksum differs from the citation is an error.

    Parameters:
      source: A path to a saved correspondence, or a dictionary conforming to the CorrespondenceModel.

    Examples:
      ```python
      import whyqd as qd

      features = qd.CorrespondenceDefinition(source="lab-features-2026-12.correspondence")
      features.hold(directory="held")
      action["correspondence"] = features.cite(source="correspondences/lab-features.correspondence")
      ```
    """

    # Each gap's kind of finding, and what its message says, its labels and cells filled in
    GAPS: ClassVar[dict[LabelGap, tuple[FindingKind, str]]] = {
        LabelGap.UNCOVERED: (
            FindingKind.WARNING,
            "maps no subject for {names}{held}. Map each, to `sssom:NoTermFound` where it has no term.",
        ),
        LabelGap.UNMAPPED: (FindingKind.FACT, "maps {names}{held} to `sssom:NoTermFound`, as unmapped on purpose."),
        LabelGap.SEVERAL: (
            FindingKind.ERROR,
            "maps {names}{held} each to several objects, which no run can apply. Keep one object for each.",
        ),
    }
    # Each kind of label a proposal gives no mapping, and what its message says, its labels and cells filled in
    UNPROPOSED: ClassVar[dict[LabelUnproposed, tuple[FindingKind, str]]] = {
        LabelUnproposed.UNMATCHED: (
            FindingKind.FACT,
            "has no subject matching {names}{held}, so none is proposed. Map each by hand.",
        ),
        LabelUnproposed.MIXED: (
            FindingKind.WARNING,
            "has subjects matching {names}{held} mapped to different objects, so none is proposed. Map each by hand.",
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
        """Add mappings, each a label to a term, or to `sssom:NoTermFound` where it has none, as a crosswalk's
        `uncovered` asks; the correspondence checked again whole. Its checksum changes with its mappings, so an action
        citing it is cited again: give it a new `release` here or with `set`.

        A label meaningless for the list, or with no term in it, maps to `sssom:NoTermFound`, its `reason.comment`
        saying why, so a considered "nothing" stays apart from one never looked at; a lossy match maps to the nearer
        term with a broader `predicate`, such as `skos:broadMatch`, and a `confidence` where it helps. No mapping stands
        for every label not otherwise named, as such a rule would let a new label pass unseen.

        Parameters:
          mappings: The mappings to add, each a `MappingModel` or a dictionary conforming to one.
          release: The correspondence's new version; its own kept where none is given.

        Raises:
          ValueError: If a mapping has no subject or no object.

        Examples:
          ```python
          left = crosswalk.uncovered(data_source=DATASOURCE)[3]  # {"operon": 4}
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

        Given a destination `field` citing a term list, each source label the crosswalk's `CATEGORISE` actions assign to
        one of the list's terms; without one, each source column an action maps to one destination field, as `RENAME`
        does, or a `CATEGORISE` from its source column, the destination schema the object. Each mapping keeps its
        action's reason. An action reading several columns together maps no one column, and is left out.

        Parameters:
          crosswalk: The crosswalk, its schemas read.
          release: The correspondence's version, which a citation names.
          field: A destination field citing a term list, for its terms; its columns where none.

        Raises:
          ValueError: If `field` is not a destination field citing a term list.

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

    def gaps(self, *, labels: dict[bool | str, int] | Iterable[bool | str]) -> list[FindingModel]:
        """Where a source's labels fall short of this correspondence, one finding a kind of gap, its labels listed:
        a label it does not cover, a warning, since a run citing it would fail; one it maps to `sssom:NoTermFound`, a
        fact, unmapped on purpose; and one mapped to several objects, an error, since no run can apply it.

        Parameters:
          labels: A source's labels, with their counts as `FieldsCRUD.labels` gives them, or without.

        Examples:
          ```python
          labels = schema.fields.labels(name="Feature type", terms=df)
          for finding in features.gaps(labels=labels):
              print(finding.code, finding.message)
          ```
        """
        return self.findings(
            name=self.model.name,
            found=self.correspondences.gaps(model=self.model, labels=labels),
            says=self.GAPS,
            labels=labels,
        )

    def propose_model(
        self,
        *,
        correspondence: CorrespondenceDefinition,
        labels: dict[bool | str, int] | Iterable[bool | str],
        release: str,
        match: LabelMatch | str = LabelMatch.EXACT,
        source: str | None = None,
    ) -> list[FindingModel]:
        """Propose mappings for a source's labels, or a schema's column names, from a correspondence given: each label
        matched against its subject labels, as written, then case-folded, then by its words alone, punctuation and
        blanks parting them, up to the level `match` declares, the first level at which any subject matches deciding. A matched label takes
        that subject's predicate and object, `sssom:NoTermFound` among them, as a `semapv:LexicalMatching` mapping with
        the text it matched on and the steps that text needed; a label whose matching subjects are mapped to different
        objects is given none.

        A proposal is evidence, never applied. Each mapping cites the correspondence given in `reason.reference`, which
        an action categorising by a mapping taken from it cites too; a mapping taken is the wrangler's curation, its
        `reason.justification` changed to say so.

        Parameters:
          correspondence: The correspondence to propose from, whose object the proposal maps onto.
          labels: A source's labels, with their counts as `FieldsCRUD.labels` gives them, or without; or column names.
          release: The proposal's version.
          match: How far a label may be normalised to match, a `LabelMatch` or its value: `exact`, the default,
            `case`, or `punctuation`.
          source: Where the correspondence given is kept, where it is private, for its citation.

        Raises:
          ValueError: If the correspondence given has no IRI and no `source` is given.

        Returns:
          For each kind of label given no mapping, a finding listing them: one matching no subject, a fact; one whose
          subjects disagree, a warning.

        Examples:
          ```python
          import whyqd as qd

          features = qd.CorrespondenceDefinition(source="lab-features-2026-12.correspondence")
          labels = schema.fields.labels(name="Feature type", terms=df)
          proposal = qd.CorrespondenceDefinition()
          left = proposal.propose_model(
              correspondence=features, labels=labels, release="2027-01", match="punctuation",
              source="correspondences/lab-features.correspondence",
          )
          columns = proposal.propose_model(
              correspondence=columns_before, labels=[field.name for field in schema.fields.get_all()], release="2027-01"
          )
          ```
        """
        given = correspondence.get
        reference = self.correspondences.cite(model=given, source=source)
        self.model, left = self.correspondences.propose(
            model=given, reference=reference, labels=labels, release=release, match=LabelMatch(match)
        )
        return self.findings(name=given.name, found=left, says=self.UNPROPOSED, labels=labels)

    def findings(
        self,
        *,
        name: str,
        found: dict[LabelGap | LabelUnproposed, Iterable[str]],
        says: dict[LabelGap | LabelUnproposed, tuple[FindingKind, str]],
        labels: dict[bool | str, int] | Iterable[bool | str],
    ) -> list[FindingModel]:
        """One finding for each kind of label found, its labels listed and, where `labels` has counts, their cells."""
        counts = labels if isinstance(labels, dict) else {}
        listed = []
        for why, named in found.items():
            if not named:
                continue
            kind, message = says[why]
            names = FindingModel.listed([f"`{label}`" for label in named])
            cells = sum(n for label, n in counts.items() if str(label) in named) if counts else None
            held = f", in {cells} cells" if cells else ""
            message = f"Correspondence `{name}` {message.format(names=names, held=held)}"
            listed.append(FindingModel(code=why.value, kind=kind, message=message, count=cells))
        return listed

    @property
    def checksum(self) -> ChecksumModel:
        """The checksum of what the correspondence says, which a citation pins."""
        return self.correspondences.checksum(model=self.model)

    def cite(self, *, source: str | None = None) -> ReferenceModel:
        """A citation of the correspondence, for an action's `correspondence`.

        Parameters:
          source: Where a private correspondence is kept; a published one is cited by its IRI.

        Raises:
          ValueError: If it has no IRI and no `source` is given.
        """
        return self.correspondences.cite(model=self.model, source=source)

    def hold(self, *, directory: Path | str | None = None) -> Path:
        """Save a copy among the held copies, under its checksum, so a citation of it is found there.

        Parameters:
          directory: The folder of held copies, where it is not `settings.WHYQD_HELD`.

        Raises:
          ValueError: If no folder is given and `settings.WHYQD_HELD` names none.

        Returns:
          The held copy's path.
        """
        return self.correspondences.hold(model=self.model, directory=directory)
