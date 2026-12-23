# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections.abc import Iterable
from typing import TYPE_CHECKING

from whyqd.config.patterns import PythonPatterns
from whyqd.dtypes import FindingKind, MappingUnderived, SourceTermFinding, TermMatch, TermUnproposed
from whyqd.models import (
    ActionScriptModel,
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
from whyqd.parsers.reference import ReferenceParser
from whyqd.parsers.format import FormatParser

if TYPE_CHECKING:
    from whyqd.core.crosswalk import CrosswalkDefinition
    from whyqd.core.schema import SchemaDefinition


class CorrespondenceParser(ReferenceParser):
    """Find the correspondence an action references, by the checksum it pins, as `ReferenceParser` finds any referenced
    definition; and derive one from a crosswalk's own actions.

    Examples:
      ```python
      from whyqd.parsers.correspondence import CorrespondenceParser

      correspondences = CorrespondenceParser()
      reference = correspondences.reference(model=features, source="correspondences/features.correspondence")
      correspondences.store(model=features, directory="store")
      correspondences.find(reference=reference, directory="store")  # the stored copy
      ```
    """

    KIND = CorrespondenceModel
    SUFFIX = "correspondence"
    NOUN = "Correspondence"

    def derive(
        self, *, crosswalk: CrosswalkDefinition, release: str, field: str | None = None
    ) -> tuple[CorrespondenceModel, list[FindingModel]]:
        """A correspondence from a crosswalk's actions, with each action it leaves out as a fact: given a destination
        `field` referencing a term list, each source term its `CATEGORISE` actions assign to one of the list's terms, and
        each column whose name is one; without one, each source column an action maps to one destination field, as a
        `RENAME` does, or a `CATEGORISE` by its source terms. Each mapping has its action's reason, a wrangler's
        curation where it has none.

        Raises:
          ValueError: If `field` is not a destination field referencing a term list.
        """
        destination = crosswalk.schema_destination
        if field is not None:
            target = destination.fields.get(name=field)
            if target is None or target.termList is None:
                raise ValueError(
                    (
                        f"`{field}` is not a destination field of crosswalk `{crosswalk.get.name}` that references a term "
                        "list, so it has no destination terms to map. Specify one that does. [whyqd:correspondence-unlisted]"
                    )
                )
            referenced = target.termList
        else:
            referenced = self.schema(crosswalk=crosswalk)
        mappings, left = {}, []
        for place, written, script in crosswalk.crud.placed():
            parsed = crosswalk.crud.parse(script=script)
            reason = written.reason or ReasonModel()
            found, why, advice = self.mapped(crosswalk=crosswalk, parsed=parsed, field=field)
            for subject, target in found:
                key = (subject, target)
                mapping = self.mapping(subject=subject, target=target, field=field, schema=destination, reason=reason)
                mappings.setdefault(key, mapping)
            if why:
                left.append(
                    FindingModel(
                        code="correspondence-left-out",
                        kind=FindingKind.FACT,
                        message=(
                            f"Action {place} of crosswalk `{crosswalk.get.name}` {why}, so the correspondence leaves it "
                            f"out.{advice}"
                        ),
                        action=place,
                    )
                )
        name = f"{crosswalk.get.name} {field or 'columns'}"
        model = CorrespondenceModel(name=name, release=release, object=referenced, mappings=list(mappings.values()))
        return model, left

    def actions(
        self, *, crosswalk: CrosswalkDefinition, model: CorrespondenceModel, reference: ReferenceModel
    ) -> tuple[list[ActionScriptModel], list[FindingModel]]:
        """A `RENAME` for each reviewed mapping of a column correspondence from a column of the crosswalk's source to a
        destination field, in the source schema's column order, each with its mapping's reason and the `reference`;
        and a finding for each kind of mapping left out. A mapping from a column the source lacks, or to
        `sssom:NoTermFound`, is left out without one.

        Raises:
          ValueError: If the correspondence's object does not name the crosswalk's destination schema, by its IRI or its
            name, or a mapping's object is not one of its fields.
        """
        destination = crosswalk.schema_destination
        # By name, not checksum, since each load of a schema saved without its UUIDs creates new ones
        if model.object.source != (destination.get.iri or destination.get.name):
            raise ValueError(
                (
                    f"Correspondence `{model.name}` maps to `{model.object.source}`, not to this crosswalk's destination "
                    f"schema `{destination.get.name}`. Specify a column correspondence for `{destination.get.name}`. "
                    "[whyqd:correspondence-schema]"
                )
            )
        fields = {}
        for field in destination.fields.get_all():
            fields[field.name] = field
            if iri := destination.field_iri(name=field.name):
                fields[iri] = field
        source_fields = {field.name: field for field in crosswalk.schema_source.fields.get_all()}
        columns = list(source_fields)
        crud = crosswalk.crud
        read, written = crud.reads(), {}
        for place, script in enumerate(crud.get_all()):
            for term in crud.flatten(crud.parse(script=script).destination):
                if isinstance(term, FieldModel):
                    written.setdefault(term.name, place)
        unreviewed, reviewed = [], []
        for mapping in model.mappings:
            if mapping.subjectLabel not in source_fields or mapping.target == MappingModel.NO_TERM:
                continue
            if mapping.reason.justification == MappingModel.LEXICAL:
                unreviewed.append(mapping.subjectLabel)
                continue
            field = fields.get(mapping.target)
            if field is None:
                raise ValueError(
                    (
                        f"Correspondence `{model.name}` maps `{mapping.subjectLabel}` to `{mapping.target}`, which is not "
                        f"in the destination schema. Map it to one of its fields. [whyqd:field-unknown]"
                    )
                )
            reviewed.append((mapping, field.name))
        fields_of, columns_of = {}, {}
        for mapping, name in reviewed:
            fields_of.setdefault(mapping.subjectLabel, []).append(name)
            columns_of.setdefault(name, []).append(mapping.subjectLabel)
        findings = []

        def found(why: MappingUnderived, kind: FindingKind, message: str, field: str | None = None) -> None:
            findings.append(FindingModel(code=why.value, kind=kind, message=message, field=field))

        if unreviewed:
            names = FindingModel.listed([f"`{name}`" for name in dict.fromkeys(unreviewed)])
            found(
                MappingUnderived.UNREVIEWED,
                FindingKind.WARNING,
                (
                    f"Correspondence `{model.name}` has {len(unreviewed)} mapping{'s' if len(unreviewed) != 1 else ''} "
                    f"still justified by `{MappingModel.LEXICAL}`: {names}. No action is derived from them until you "
                    "review each and change its justification."
                ),
            )
        for column, names in fields_of.items():
            if len(set(names)) > 1:
                listed = FindingModel.listed([f"`{name}`" for name in dict.fromkeys(names)])
                found(
                    MappingUnderived.SEVERAL,
                    FindingKind.WARNING,
                    (
                        f"Correspondence `{model.name}` maps `{column}` to {listed}, so no action is derived for it. "
                        "Remove all but one mapping."
                    ),
                )
        for name, mapped in columns_of.items():
            if len(set(mapped)) > 1:
                listed = FindingModel.listed([f"`{column}`" for column in dict.fromkeys(mapped)])
                found(
                    MappingUnderived.SEVERAL,
                    FindingKind.WARNING,
                    (
                        f"Correspondence `{model.name}` maps {listed} {'both' if len(set(mapped)) == 2 else 'all'} to "
                        f"`{name}`, so no action is derived for them. Remove all but one mapping."
                    ),
                    field=name,
                )
        q, parser = crud.parser.QUOTE, crud.parser
        actions = []
        for mapping, name in sorted(reviewed, key=lambda pair: columns.index(pair[0].subjectLabel)):
            column = mapping.subjectLabel
            if len(set(fields_of[column])) > 1 or len(set(columns_of[name])) > 1:
                continue
            target = destination.fields.get(name=name)
            if target.termList is not None or (target.constraints and target.constraints.category):
                found(
                    MappingUnderived.CATEGORISED,
                    FindingKind.FACT,
                    (
                        f"Correspondence `{model.name}` maps `{column}` to `{name}`, which has categories, so no `RENAME` "
                        "is derived. Assign its terms with `CATEGORISE`."
                    ),
                    field=name,
                )
                continue
            if column in read or name in written:
                held = (
                    f"{read[column]} already reads `{column}`, so no action is derived for it"
                    if column in read
                    else f"{written[name]} already writes `{name}`, so no action is derived for `{column}`"
                )
                found(MappingUnderived.IN_USE, FindingKind.FACT, f"Action {held}.", field=name)
                continue
            script = (
                f"RENAME {parser.DESTINATION} {q}{name}{q} {parser.SOURCE} {parser.OPEN}{q}{column}{q}{parser.CLOSE}"
            )
            reason = mapping.reason.model_copy(update={"reference": reference})
            actions.append(ActionScriptModel(script=script, reason=reason))
        return actions, findings

    def diagnose(
        self, *, model: CorrespondenceModel, source_terms: Iterable[bool | str]
    ) -> dict[SourceTermFinding, dict[str, list[str]]]:
        """A source's terms read against a correspondence's subjects, as written, each finding's source terms in the
        order they come, each with the objects it is mapped to: none, where unmapped; `sssom:NoTermFound` alone, where
        it has no term; and more than one, where several."""
        objects = {}
        for mapping in model.mappings:
            objects.setdefault(mapping.subject, []).append(mapping.target)
        found = {finding: {} for finding in SourceTermFinding}
        for source_term in dict.fromkeys(str(source_term) for source_term in source_terms):
            targets = list(dict.fromkeys(objects.get(source_term, [])))
            if not targets:
                found[SourceTermFinding.UNMAPPED][source_term] = targets
            elif targets == [MappingModel.NO_TERM]:
                found[SourceTermFinding.NO_TERM_FOUND][source_term] = targets
            elif len(targets) > 1:
                found[SourceTermFinding.SEVERAL][source_term] = targets
        return found

    def propose(
        self,
        *,
        model: CorrespondenceModel,
        reference: ReferenceModel,
        source_terms: Iterable[bool | str],
        release: str,
        match: TermMatch,
    ) -> tuple[CorrespondenceModel, dict[TermUnproposed, list[str]]]:
        """A proposal: a source's terms matched against a correspondence's subjects, each at the first level of
        normalisation, up to `match`, at which any subject matches it, and given that subject's predicate and object;
        with the source terms given none, by why. A mapping references the correspondence by `reference` in its
        reason."""
        levels = list(TermMatch)[: list(TermMatch).index(match) + 1]
        subjects = {level: {} for level in levels}
        for mapping in model.mappings:
            if mapping.subjectLabel is None:
                continue
            for level in levels:
                subjects[level].setdefault(self.normal(text=mapping.subjectLabel, match=level), []).append(mapping)
        mappings, left = [], {why: [] for why in TermUnproposed}
        for source_term in dict.fromkeys(str(source_term) for source_term in source_terms):
            for level in levels:
                text = self.normal(text=source_term, match=level)
                if found := subjects[level].get(text, []):
                    break
            objects = {(m.predicate, m.objectId, m.objectCode, m.objectLabel): m for m in found}
            if not objects:
                left[TermUnproposed.UNMATCHED].append(source_term)
            elif len(objects) > 1:
                left[TermUnproposed.MIXED].append(source_term)
            else:
                matched = next(iter(objects.values()))
                mappings.append(
                    MappingModel(
                        subjectLabel=source_term,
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

    def normal(self, *, text: str, match: TermMatch) -> str:
        """A source term's text at a level of normalisation, as `TermMatch` describes each."""
        if match is TermMatch.EXACT:
            return text
        text = RulesModel.normalised(text).casefold()
        if match is TermMatch.CASE:
            return text
        return " ".join(PythonPatterns.WORD.findall(text))

    def mapped(
        self,
        *,
        crosswalk: CrosswalkDefinition,
        parsed: SchemaScriptModel | MorphScriptModel | CategoryScriptModel,
        field: str | None,
    ) -> tuple[list[tuple[str, str]], str | None, str]:
        """An action's mappings as subject and object pairs; where it maps nothing derive can read, why; and what to do
        instead, if anything. For a `field`, its source terms to the term it assigns, or, where it assigns by presence,
        its source column's name to the term; without one, its source column to its destination field. An action that
        assigns by absence maps nothing, as a correspondence records what a name means, not what an empty cell implies.
        """
        if isinstance(parsed, CategoryScriptModel):
            if parsed.category is None or (field is not None and parsed.destination.name != field):
                return [], None, ""
            column, label = parsed.source.name, parsed.category.name
            if parsed.presence is not None:
                if not parsed.presence:
                    why = f"assigns `{label}` where `{column}` has no value, which a correspondence cannot record"
                    return [], why, ""
                if field is None:
                    advice = f" Derive with field `{parsed.destination.name}` to map the column to its term."
                    return [], f"assigns `{label}` where `{column}` has a value", advice
                return [(column, parsed.category.iri or parsed.category.code)], None, ""
            if field is None:
                return [(column, parsed.destination.name)], None, ""
            term = parsed.category.iri or parsed.category.code
            return [(str(source_term.name), term) for source_term in parsed.assigned or []], None, ""
        if field is not None:
            return [], None, ""
        action = crosswalk.crud.parser.get_action_class(actn=parsed.action)
        sources = [term for term in crosswalk.crud.flatten(parsed.source) if isinstance(term, FieldModel)]
        destinations = parsed.destination if isinstance(parsed.destination, list) else [parsed.destination]
        if not sources or not any(destinations):
            return [], None, ""
        if action.maps_directly and len(sources) == 1 and len(destinations) == 1:
            return [(sources[0].name, destinations[0].name)], None, ""
        names = FindingModel.listed([f"`{s.name}`" for s in sources])
        return [], f"`{parsed.action.name}` reads {names} together, instead of one column for one field", ""

    def mapping(
        self, *, subject: str, target: str, field: str | None, schema: SchemaDefinition, reason: ReasonModel
    ) -> MappingModel:
        """A derived mapping: a source's term or column as a literal subject; a list's term by its IRI, or its code
        where its list is private; a destination field by its IRI where its schema has one, else by its name."""
        if field is None:
            if iri := schema.field_iri(name=target):
                return MappingModel(subjectLabel=subject, objectId=iri, reason=reason)
            return MappingModel(subjectLabel=subject, objectLabel=target, reason=reason)
        if PythonPatterns.ABSOLUTE_IRI.fullmatch(target):
            return MappingModel(subjectLabel=subject, objectId=target, reason=reason)
        return MappingModel(subjectLabel=subject, objectCode=target, reason=reason)

    def schema(self, *, crosswalk: CrosswalkDefinition) -> ReferenceModel:
        """A reference to a crosswalk's destination schema, by its IRI where it has one, else its name, with its release
        and the checksum its saved crosswalk gives it; the checksum's value stands as its version where it has no
        release."""
        written = self.definitions.formats.write(model=crosswalk.get)
        checksum = ChecksumModel(**written[FormatParser.SCHEMAS[1]]["checksums"][0])
        schema = crosswalk.schema_destination.get
        return ReferenceModel(
            source=schema.iri or schema.name, version=schema.release or checksum.checksumValue, checksum=checksum
        )
