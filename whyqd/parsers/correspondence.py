# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Iterable
from typing import TYPE_CHECKING

from whyqd.dtypes import FindingKind, LabelGap
from whyqd.models import (
    ActionScriptModel,
    CategoryStepModel,
    ChecksumModel,
    CorrespondenceModel,
    FieldModel,
    FindingModel,
    MappingModel,
    MorphStepModel,
    ReasonModel,
    ReferenceModel,
    SchemaStepModel,
)
from whyqd.parsers.cited import CitedParser
from whyqd.parsers.format import FormatParser

if TYPE_CHECKING:
    from whyqd.core.crosswalk import CrosswalkDefinition


class CorrespondenceParser(CitedParser):
    """Find the correspondence a step cites, by the checksum it pins, as `CitedParser` finds any cited definition; and
    derive one from a crosswalk's own steps.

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
        """A correspondence from a crosswalk's steps, with each step it leaves out as a fact: given a destination
        `field` citing a term list, each source label its `CATEGORISE` steps assign to one of the list's terms; without
        one, each source column a step maps to one destination field, as a `RENAME` does, or a `CATEGORISE` from its
        source column. Each mapping keeps its step's reason, a wrangler's curation where it has none.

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
        for place, script in enumerate(crosswalk.crud.get_all()):
            step = crosswalk.crud.parse(script=script)
            reason = script.reason if isinstance(script, ActionScriptModel) and script.reason else ReasonModel()
            found, why = self.mapped(crosswalk=crosswalk, step=step, field=field)
            for subject, target in found:
                key = (subject, target)
                mappings.setdefault(key, self.mapping(subject=subject, target=target, field=field, reason=reason))
            if why:
                left.append(
                    FindingModel(
                        code="correspondence-left-out",
                        kind=FindingKind.FACT,
                        message=f"Step {place} of crosswalk `{crosswalk.get.name}` {why}, so derive leaves it out.",
                        step=place,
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

    def mapped(
        self,
        *,
        crosswalk: CrosswalkDefinition,
        step: SchemaStepModel | MorphStepModel | CategoryStepModel,
        field: str | None,
    ) -> tuple[list[tuple[str, str]], str | None]:
        """A step's mappings as subject and object pairs, and, where it maps nothing derive can read, why: for a
        `field`, its source labels to the term it assigns; without one, its source column to its destination field."""
        if isinstance(step, CategoryStepModel):
            if step.category is None or (field is not None and step.destination.name != field):
                return [], None
            if field is None:
                return [(step.source.name, step.destination.name)], None
            assigned = step.assigned or []
            if len(assigned) == 1 and isinstance(assigned[0].name, bool):
                return [], "assigns by whether a value is present, not by a label"
            term = step.category.iri or step.category.code
            return [(str(label.name), term) for label in assigned], None
        if field is not None:
            return [], None
        action = crosswalk.crud.parser.get_action_class(actn=step.action)
        sources = [term for term in crosswalk.crud.flatten(step.source) if isinstance(term, FieldModel)]
        destinations = step.destination if isinstance(step.destination, list) else [step.destination]
        if not sources or not any(destinations):
            return [], None
        if action.maps_directly and len(sources) == 1 and len(destinations) == 1:
            return [(sources[0].name, destinations[0].name)], None
        names = FindingModel.listed([f"`{s.name}`" for s in sources])
        return [], f"`{step.action.name}` reads {names} together, not one column into one field"

    def mapping(self, *, subject: str, target: str, field: str | None, reason: ReasonModel) -> MappingModel:
        """A derived mapping: a source's label or column as a literal subject; a list's term by its identifier, or a
        destination field by its name."""
        if field is None:
            return MappingModel(subjectLabel=subject, objectLabel=target, reason=reason)
        return MappingModel(subjectLabel=subject, objectId=target, reason=reason)

    def schema(self, *, crosswalk: CrosswalkDefinition) -> ReferenceModel:
        """A citation of a crosswalk's destination schema, by its name and release, and the checksum its saved
        crosswalk gives it; the checksum's value stands as its version where it has no release."""
        written = self.definitions.formats.write(model=crosswalk.get)
        checksum = ChecksumModel(**written[FormatParser.SCHEMAS[1]]["checksums"][0])
        schema = crosswalk.schema_destination.get
        return ReferenceModel(source=schema.name, version=schema.release or checksum.checksumValue, checksum=checksum)
