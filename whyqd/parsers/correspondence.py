# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Iterable
from typing import TYPE_CHECKING

from whyqd.config.patterns import PythonPatterns
from whyqd.dtypes import FindingKind, LabelGap, LabelMatch, LabelUnproposed
from whyqd.models import (
    CategoryScriptModel,
    ChecksumModel,
    CorrespondenceModel,
    FieldModel,
    FindingModel,
    MappingModel,
    MorphScriptModel,
    ReasonModel,
    ReferenceModel,
    RulesModel,
    SchemaScriptModel,
)
from whyqd.parsers.cited import CitedParser
from whyqd.parsers.format import FormatParser

if TYPE_CHECKING:
    from whyqd.core.crosswalk import CrosswalkDefinition
    from whyqd.core.schema import SchemaDefinition


class CorrespondenceParser(CitedParser):
    """Find the correspondence an action cites, by the checksum it pins, as `CitedParser` finds any cited definition;
    and derive one from a crosswalk's own actions.

    Examples:
      ```python
      from whyqd.parsers.correspondence import CorrespondenceParser

      correspondences = CorrespondenceParser()
      reference = correspondences.cite(model=features, source="correspondences/features.correspondence")
      correspondences.hold(model=features, directory="held")
      correspondences.find(reference=reference, directory="held")  # the held copy
      ```
    """

    KIND = CorrespondenceModel
    SUFFIX = "correspondence"
    NOUN = "Correspondence"

    def derive(
        self, *, crosswalk: CrosswalkDefinition, release: str, field: str | None = None
    ) -> tuple[CorrespondenceModel, list[FindingModel]]:
        """A correspondence from a crosswalk's actions, with each action it leaves out as a fact: given a destination
        `field` citing a term list, each source label its `CATEGORISE` actions assign to one of the list's terms;
        without one, each source column an action maps to one destination field, as a `RENAME` does, or a `CATEGORISE`
        from its source column. Each mapping keeps its action's reason, a wrangler's curation where it has none.

        Raises:
          ValueError: If `field` is not a destination field citing a term list.
        """
        destination = crosswalk.schema_destination
        if field is not None:
            target = destination.fields.get(name=field)
            if target is None or target.termList is None:
                raise ValueError(
                    f"`{field}` is not a destination field of crosswalk `{crosswalk.get.name}` citing a term list, so "
                    "its mappings name no list's terms. Name one that does. [whyqd:correspondence-unlisted]"
                )
            cited = target.termList
        else:
            cited = self.schema(crosswalk=crosswalk)
        mappings, left = {}, []
        for place, written, script in crosswalk.crud.placed():
            parsed = crosswalk.crud.parse(script=script)
            reason = written.reason or ReasonModel()
            found, why = self.mapped(crosswalk=crosswalk, parsed=parsed, field=field)
            for subject, target in found:
                key = (subject, target)
                mapping = self.mapping(subject=subject, target=target, field=field, schema=destination, reason=reason)
                mappings.setdefault(key, mapping)
            if why:
                left.append(
                    FindingModel(
                        code="correspondence-left-out",
                        kind=FindingKind.FACT,
                        message=f"Action {place} of crosswalk `{crosswalk.get.name}` {why}, so derive leaves it out.",
                        action=place,
                    )
                )
        name = f"{crosswalk.get.name} {field or 'columns'}"
        model = CorrespondenceModel(name=name, release=release, object=cited, mappings=list(mappings.values()))
        return model, left

    def gaps(self, *, model: CorrespondenceModel, labels: Iterable[bool | str]) -> dict[LabelGap, dict[str, list[str]]]:
        """A source's labels read against a correspondence's subjects, as written, each gap's labels in the order they
        come, each with the objects it is mapped to: none, where uncovered; `sssom:NoTermFound` alone, where unmapped;
        and more than one, where several."""
        objects = {}
        for mapping in model.mappings:
            objects.setdefault(mapping.subject, []).append(mapping.target)
        found = {gap: {} for gap in LabelGap}
        for label in dict.fromkeys(str(label) for label in labels):
            targets = list(dict.fromkeys(objects.get(label, [])))
            if not targets:
                found[LabelGap.UNCOVERED][label] = targets
            elif targets == [MappingModel.NO_TERM]:
                found[LabelGap.UNMAPPED][label] = targets
            elif len(targets) > 1:
                found[LabelGap.SEVERAL][label] = targets
        return found

    def propose(
        self,
        *,
        model: CorrespondenceModel,
        reference: ReferenceModel,
        labels: Iterable[bool | str],
        release: str,
        match: LabelMatch,
    ) -> tuple[CorrespondenceModel, dict[LabelUnproposed, list[str]]]:
        """A proposal: a source's labels matched against a correspondence's subject labels, each at the first level of
        normalisation, up to `match`, at which any subject matches it, and given that subject's predicate and object;
        with the labels given none, by why. A mapping cites the correspondence by `reference` in its reason."""
        levels = list(LabelMatch)[: list(LabelMatch).index(match) + 1]
        subjects = {level: {} for level in levels}
        for mapping in model.mappings:
            if mapping.subjectLabel is None:
                continue
            for level in levels:
                subjects[level].setdefault(self.normal(text=mapping.subjectLabel, match=level), []).append(mapping)
        mappings, left = [], {why: [] for why in LabelUnproposed}
        for label in dict.fromkeys(str(label) for label in labels):
            for level in levels:
                text = self.normal(text=label, match=level)
                if found := subjects[level].get(text, []):
                    break
            objects = {(m.predicate, m.objectId, m.objectCode, m.objectLabel): m for m in found}
            if not objects:
                left[LabelUnproposed.UNMATCHED].append(label)
            elif len(objects) > 1:
                left[LabelUnproposed.MIXED].append(label)
            else:
                matched = next(iter(objects.values()))
                mappings.append(
                    MappingModel(
                        subjectLabel=label,
                        predicate=matched.predicate,
                        objectId=matched.objectId,
                        objectCode=matched.objectCode,
                        objectLabel=matched.objectLabel,
                        matchString=text,
                        preprocessing=level.preprocessing,
                        reason=ReasonModel(justification=MappingModel.LEXICAL, reference=reference),
                    )
                )
        proposal = CorrespondenceModel(
            name=f"{model.name} proposed", release=release, object=model.object, mappings=mappings
        )
        return proposal, left

    def normal(self, *, text: str, match: LabelMatch) -> str:
        """A label's text at a level of normalisation, as `LabelMatch` describes each."""
        if match is LabelMatch.EXACT:
            return text
        text = RulesModel.normalised(text).casefold()
        if match is LabelMatch.CASE:
            return text
        return " ".join(PythonPatterns.WORD.findall(text))

    def mapped(
        self,
        *,
        crosswalk: CrosswalkDefinition,
        parsed: SchemaScriptModel | MorphScriptModel | CategoryScriptModel,
        field: str | None,
    ) -> tuple[list[tuple[str, str]], str | None]:
        """An action's mappings as subject and object pairs, and, where it maps nothing derive can read, why: for a
        `field`, its source labels to the term it assigns; without one, its source column to its destination field."""
        if isinstance(parsed, CategoryScriptModel):
            if parsed.category is None or (field is not None and parsed.destination.name != field):
                return [], None
            if field is None:
                return [(parsed.source.name, parsed.destination.name)], None
            assigned = parsed.assigned or []
            if len(assigned) == 1 and isinstance(assigned[0].name, bool):
                return [], "assigns by whether a value is present, not by a label"
            term = parsed.category.iri or parsed.category.code
            return [(str(label.name), term) for label in assigned], None
        if field is not None:
            return [], None
        action = crosswalk.crud.parser.get_action_class(actn=parsed.action)
        sources = [term for term in crosswalk.crud.flatten(parsed.source) if isinstance(term, FieldModel)]
        destinations = parsed.destination if isinstance(parsed.destination, list) else [parsed.destination]
        if not sources or not any(destinations):
            return [], None
        if action.maps_directly and len(sources) == 1 and len(destinations) == 1:
            return [(sources[0].name, destinations[0].name)], None
        names = FindingModel.listed([f"`{s.name}`" for s in sources])
        return [], f"`{parsed.action.name}` reads {names} together, not one column into one field"

    def mapping(
        self, *, subject: str, target: str, field: str | None, schema: SchemaDefinition, reason: ReasonModel
    ) -> MappingModel:
        """A derived mapping: a source's label or column as a literal subject; a list's term by its IRI, or its code
        where its list is private; a destination field by its IRI where its schema has one, else by its name."""
        if field is None:
            if iri := schema.field_iri(name=target):
                return MappingModel(subjectLabel=subject, objectId=iri, reason=reason)
            return MappingModel(subjectLabel=subject, objectLabel=target, reason=reason)
        if PythonPatterns.ABSOLUTE_IRI.fullmatch(target):
            return MappingModel(subjectLabel=subject, objectId=target, reason=reason)
        return MappingModel(subjectLabel=subject, objectCode=target, reason=reason)

    def schema(self, *, crosswalk: CrosswalkDefinition) -> ReferenceModel:
        """A citation of a crosswalk's destination schema, by its IRI where it has one, else its name, with its release
        and the checksum its saved crosswalk gives it; the checksum's value stands as its version where it has no
        release."""
        written = self.definitions.formats.write(model=crosswalk.get)
        checksum = ChecksumModel(**written[FormatParser.SCHEMAS[1]]["checksums"][0])
        schema = crosswalk.schema_destination.get
        return ReferenceModel(
            source=schema.iri or schema.name, version=schema.release or checksum.checksumValue, checksum=checksum
        )
