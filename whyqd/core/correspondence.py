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
    """Define a correspondence: a mapping of source terms, or of column names, that you can save and use again.

    It maps source terms onto a term list, or column names onto a schema, with a reason for each, and follows
    [SSSOM](https://mapping-commons.github.io/sssom/), the standard for sharing mappings. In SSSOM, what you map is the
    **subject**, what you map it to is the **object**, and the **predicate** is how they are related:

    | Key | Describes | In SSSOM |
    |---|---|---|
    | `subjectLabel` | The source term, as its publisher wrote it | `subject_label` |
    | `predicate` | How they are related: `skos:exactMatch`, the default, or another, such as `skos:broadMatch` | `predicate_id` |
    | `objectId`, or `objectCode` | The destination term, by its IRI, or by its code if the term list is private | `object_id` |
    | `reason.justification` | Who or what decided: you, the default, or a tool | `mapping_justification` |
    | `reason.comment` | Why, in your own words | `comment` |
    | `reason.author`, `reason.date` | Who decided, and when | `author_label`, `mapping_date` |
    | `reason.confidence` | How certain you are, from 0 to 1 | `confidence` |

    A `CATEGORISE` action references a correspondence by its address, its version, and a checksum. whyqd looks for that
    version in the correspondences you specify, then among your stored copies, and downloads one only if you ask it to.
    A stored copy that has changed is an error.

    Parameters:
      source: A saved correspondence's path, a dictionary conforming to the
        [CorrespondenceModel][whyqd.models.CorrespondenceModel], or the model.

    Examples:
      Map the terms one council uses onto a term list:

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
      council = qd.CorrespondenceDefinition(
          source={
              "name": "council_reliefs",
              "release": "2026-04",
              "object": reliefs.reference(source="reliefs.termlist"),
              "mappings": [
                  {"subjectLabel": "empty", "objectCode": "EPR"},
                  {"subjectLabel": "none", "objectId": "sssom:NoTermFound"},
              ],
          }
      )
      ```

      Each of those is an exact match, or has no match. When a mapping is less certain, record why:

      ```python
      mapping = {
          "subjectLabel": "small shop",
          "predicate": "skos:broadMatch",
          "objectCode": "SBR",
          "reason": {
              "justification": "semapv:ManualMappingCuration",
              "comment": "The council has a relief for shops alone. The list has none.",
              "author": ["A. N. Author"],
              "date": "2026-04-01",
              "confidence": 0.8,
          },
      }
      ```

      It reads as a sentence: *small shop* has a broader match in *Small business rate relief*, because the council has
      a relief for shops alone, and the list has none.
    """

    # Each finding's kind and its message, with the source terms and the number of cells to fill in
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
            FindingKind.WARNING,
            (
                "maps {names}{held} each to several destination terms, which only a list field can contain. Remove all "
                "but one mapping for each, unless the field is a list."
            ),
        ),
    }
    # The same, for each reason that no mapping is proposed for a source term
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
        """The correspondence's model, or `None` if you have not derived or set one."""
        return self.model

    def set(self, *, correspondence: Path | str | CorrespondenceModel | dict) -> None:
        """Create the correspondence, or import a saved one. It replaces any there already.

        Parameters:
          correspondence: A saved correspondence's path, a dictionary conforming to the
            [CorrespondenceModel][whyqd.models.CorrespondenceModel], or the model.
        """
        self.model = self.definitions.build(kind=CorrespondenceModel, source=correspondence)

    def add(self, *, mappings: Iterable[MappingModel | dict], release: str | None = None) -> None:
        """Add mappings, such as those for the unmapped terms that `CrosswalkDefinition.unmapped` returns.

        This changes the correspondence's checksum, so specify a new `release`, and then reference the new version in
        any action that uses it.

        - If a source term has no equivalent in the term list, map it to `sssom:NoTermFound`, and put your reason in
          `reason.comment`. That distinguishes a term you decided has none from one you have not looked at.
        - If the nearest term is only an approximate match, specify a broader `predicate`, such as `skos:broadMatch`.
        - If a source term's mapping was proposed by `propose_model`, and you have not reviewed it, yours replaces it.
          Otherwise, yours is added to any the source term has.

        You cannot map every remaining term at once, as a new source term would then be mapped without your noticing.

        Parameters:
          mappings: The mappings, each a dictionary conforming to the [MappingModel][whyqd.models.MappingModel], or the
            model.
          release: The correspondence's new version. By default, its version does not change.

        Raises:
          ValueError: If a mapping is invalid, such as one without a source term.

        Examples:
          Using the `mapping` at the top of this page:

          ```python
          council.add(mappings=[mapping], release="2026-05")
          added = council.get.mappings[-1]
          print(council.get.release, added.subject, added.predicate, added.target)
          ```

          ```text
          2026-05 small shop skos:broadMatch SBR
          ```
        """
        added = []
        for mapping in mappings:
            if not isinstance(mapping, MappingModel):
                self.definitions.keys.check(kind=MappingModel, source=mapping)
                mapping = MappingModel(**mapping)
            added.append(mapping)
        decided = {m.subject for m in added}
        kept = [
            m
            for m in self._defined().mappings
            if m.subject not in decided or m.reason.justification != MappingModel.LEXICAL
        ]
        written = self.model.model_dump() | {"mappings": [*kept, *added]}
        self.model = CorrespondenceModel(**(written | ({"release": release} if release else {})))

    def review(self, *, release: str, source_terms: Iterable[str] | None = None) -> None:
        """Record that you have reviewed proposed mappings, and accept them.

        A proposal, from `propose_model`, justifies each mapping as `semapv:LexicalMatching`, so that no action is derived
        from it until a person has decided. This changes each to `semapv:MappingReview`. Correct or remove a wrong one
        first, by `add` or by editing the correspondence.

        Parameters:
          release: The correspondence's new version, as its checksum changes.
          source_terms: The subjects, source terms or column names, whose proposed mappings you accept. By default, every
            proposed mapping.

        Raises:
          ValueError: If a source term has no proposed mapping.

        Examples:
          Review a proposal for a new source's terms, from the correspondence at the top of this page:

          ```python
          proposal = qd.CorrespondenceDefinition()
          proposal.propose_model(
              correspondence=council, source_terms=["Empty"], release="2026-05", match="case", source="council.correspondence"
          )
          proposal.review(release="2026-05", source_terms=["Empty"])
          print([(mapping.subject, mapping.reason.justification) for mapping in proposal.get.mappings])
          ```

          ```text
          [('Empty', 'semapv:MappingReview')]
          ```
        """
        model = self._defined()
        proposed = {m.subject for m in model.mappings if m.reason.justification == MappingModel.LEXICAL}
        named = proposed if source_terms is None else set(source_terms)
        if missing := [term for term in dict.fromkeys(source_terms or []) if term not in proposed]:
            listed = FindingModel.listed([f"`{term}`" for term in missing])
            raise ValueError(
                (
                    f"Correspondence `{model.name}` has no proposed mapping of {listed} to review. `correspondence show` "
                    "lists its mappings. [whyqd:mapping-not-proposed]"
                )
            )
        reviewed = [
            m.model_copy(update={"reason": m.reason.model_copy(update={"justification": MappingModel.REVIEWED})})
            if m.subject in named and m.reason.justification == MappingModel.LEXICAL
            else m
            for m in model.mappings
        ]
        self.model = CorrespondenceModel(**(model.model_dump() | {"mappings": reviewed, "release": release}))

    def derive_model(
        self, *, crosswalk: CrosswalkDefinition, release: str, field: str | None = None
    ) -> list[FindingModel]:
        """Derive a correspondence from a crosswalk's actions, to use the mappings again in another crosswalk.

        Each mapping has the reason of the action it is from.

        Parameters:
          crosswalk: The crosswalk, with its schemas.
          release: The correspondence's version.
          field: A destination field that references a term list, to derive the source terms that `CATEGORISE` assigns
            in it, and the name of each column it assigns a term to wherever the column has a value. By default, derive
            the column names instead, from each action that maps one column to one field, such as `RENAME`.

        Returns:
          A finding for each action left out, with the reason, such as one that uses several columns together.

        Raises:
          ValueError: If `field` is not a destination field that references a term list.

        Examples:
          ```python
          crosswalk = qd.CrosswalkDefinition(
              schema_source={"name": "a", "fields": [{"name": "Relief", "type": "string"}]},
              schema_destination={"name": "b", "fields": [{"name": "relief", "type": "string"}]},
          )
          crosswalk.actions.add(term="RENAME > 'relief' < ['Relief']")
          columns = qd.CorrespondenceDefinition()
          columns.derive_model(crosswalk=crosswalk, release="2026-04")
          print([(mapping.subject, mapping.target) for mapping in columns.get.mappings])
          ```

          ```text
          [('Relief', 'relief')]
          ```
        """
        self.model, left = self.correspondences.derive(crosswalk=crosswalk, release=release, field=field)
        return left

    def diagnose(self, *, source_terms: dict[bool | str, int] | Iterable[bool | str]) -> list[FindingModel]:
        """Report which of a column's source terms this correspondence does not map to one term.

        There is one finding of each kind, which lists its source terms:

        - A **warning** lists those mapped to several terms, which only a list field can contain, each in its own item.
        - A **warning** lists the unmapped terms. A transform that uses the correspondence would fail.
        - A **fact** lists those mapped to `sssom:NoTermFound`, which deliberately have no destination term.

        Parameters:
          source_terms: The source terms, as a list, or with the number of cells that contain each, as
            `schema.fields.source_terms` returns them.

        Returns:
          The findings. The list is empty if every source term is mapped to one term.

        Examples:
          ```python
          for finding in council.diagnose(source_terms={"empty": 4, "small shop": 2}):
              print(finding.kind, finding.code, finding.count)
          ```

          ```text
          warning term-unmapped 2
          ```
        """
        return self.findings(
            name=self._defined().name,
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
        """Propose a correspondence for new source terms, or column names, from one you already have.

        whyqd matches each source term by its text, first exactly, and then, if you specify it in `match`, by ignoring
        case or punctuation. A source term that matches several mappings with different destination terms is left for you
        to decide.

        This is only a proposal. Review each mapping, and change the `reason.justification` of those you accept, to
        record that the decision is yours.

        Parameters:
          correspondence: The correspondence to match against.
          source_terms: The source terms, as a list, or with the number of cells that contain each, as
            `schema.fields.source_terms` returns them. Or a list of column names.
          release: The proposed correspondence's version.
          match: How closely the text must match: `exact`; `case`, to ignore capitals; or `punctuation`, to ignore
            capitals and treat any punctuation as a space.
          source: Where `correspondence` is saved, if it is private. Each proposed mapping references it.

        Returns:
          A finding that lists the source terms that match nothing, and another that lists those with several different
          matches. The list is empty if there are none.

        Raises:
          ValueError: If `correspondence` has no IRI, and you do not specify `source`.

        Examples:
          ```python
          proposal = qd.CorrespondenceDefinition()
          findings = proposal.propose_model(
              correspondence=council,
              source_terms=["Empty", "small shop"],
              release="2026-04",
              match="case",
              source="council_reliefs.correspondence",
          )
          print([(mapping.subject, mapping.target) for mapping in proposal.get.mappings])
          print([finding.code for finding in findings])
          ```

          ```text
          [('Empty', 'EPR')]
          ['term-unmatched']
          ```
        """
        given = correspondence._defined()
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
        """Return a finding for each kind of source term, which lists them and, if known, the number of cells."""
        counts = source_terms if isinstance(source_terms, dict) else {}
        listed = []
        for why, named in found.items():
            if not named:
                continue
            kind, message = says[why]
            names = FindingModel.listed([f"`{source_term}`" for source_term in named])
            cells = sum(n for source_term, n in counts.items() if str(source_term) in named) if counts else None
            held = f", in {cells} cell{'s' if cells != 1 else ''}" if cells else ""
            message = f"Correspondence `{name}` {message.format(names=names, held=held)}"
            listed.append(FindingModel(code=why.value, kind=kind, message=message, count=cells))
        return listed

    @property
    def checksum(self) -> ChecksumModel:
        """The checksum of the correspondence's content, by which a reference identifies this version.

        It covers everything but the correspondence's name, UUID, and version history.
        """
        return self.correspondences.checksum(model=self._defined())

    def reference(self, *, source: str | None = None) -> ReferenceModel:
        """Return a reference to this version of the correspondence, for an action's `correspondence`.

        Parameters:
          source: Where the correspondence is saved, if it is private. A published one is referenced by its IRI.

        Returns:
          The reference's model.

        Raises:
          ValueError: If the correspondence has no IRI, and you do not specify `source`.

        Examples:
          ```python
          reference = council.reference(source="council_reliefs.correspondence")
          action = {"script": "CATEGORISE > 'relief' < 'Relief'", "correspondence": reference}
          print(reference.source, reference.version)
          ```

          ```text
          council_reliefs.correspondence 2026-04
          ```
        """
        return self.correspondences.reference(model=self._defined(), source=source)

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
        return self.correspondences.store(model=self._defined(), directory=directory)
