# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar, Optional
from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

from whyqd.config.patterns import PythonPatterns
from whyqd.models.citation import CitationModel
from whyqd.models.identifier import DefinitionName, Identifier
from whyqd.models.reason import ReasonModel
from whyqd.models.reference import ReferenceModel
from whyqd.models.report import FindingModel
from whyqd.models.text import Text
from whyqd.models.version import VersionModel


class MappingModel(BaseModel):
    """One mapping of a correspondence, as an [SSSOM](https://github.com/mapping-commons/sssom/blob/9287d104437ad702fa4e74b1ea2b42a879b877ae/src/docs/spec-model.md)
    mapping describes it, in whyqd's keys: its subject, a source's label or a term; how the two relate; its object, a
    term, a destination field by name, or `sssom:NoTermFound` where the subject deliberately maps to nothing; and why.

    A source's raw label is SSSOM's literal mapping, its subject a label with no identifier. A term is named by its IRI
    where it has one (`subjectId`, `objectId`), and by its code where its list is private (`subjectCode`, `objectCode`),
    since a code read as an identifier would be taken for a path by whoever reads the correspondence as linked data.
    **Each side is named once**, by one of the three, so a label never sits beside an identifier with a meaning only
    some readers give it; a term's labels are in the term list the correspondence references.
    """

    # SSSOM's value for a subject with no term in the object's list
    NO_TERM: ClassVar[str] = "sssom:NoTermFound"
    EXACT: ClassVar[str] = "skos:exactMatch"
    # The justification of a mapping a proposal makes, by matching text
    LEXICAL: ClassVar[str] = "semapv:LexicalMatching"
    # The keys naming each side, an IRI, a code, and a label, of which a mapping holds exactly one, so no reader can
    # take another for it
    SIDES: ClassVar[tuple[tuple[str, ...], ...]] = (
        ("subjectId", "subjectCode", "subjectLabel"),
        ("objectId", "objectCode", "objectLabel"),
    )
    # Each side's key for an IRI, and its key for a code where the term has none
    CODES: ClassVar[dict[str, str]] = {side[0]: side[1] for side in SIDES}

    subjectLabel: Optional[str] = Field(
        None, description="The subject's label, a source's own where it has no identifier."
    )
    subjectId: Optional[str] = Field(None, description="The subject's IRI.")
    subjectCode: Optional[str] = Field(None, description="The subject's code, where its list is private.")
    predicate: str = Field(
        EXACT, description="How the subject relates to the object, a SKOS mapping property or another."
    )
    objectId: Optional[str] = Field(
        None, description="The object's IRI, a destination field's among them, or `sssom:NoTermFound` if it has none."
    )
    objectCode: Optional[str] = Field(None, description="The object's code, where its list is private.")
    objectLabel: Optional[str] = Field(
        None, description="The object's label; a destination field's name, as its object, where its schema has no IRI."
    )
    matchString: Optional[str] = Field(None, description="The text a lexical match was made on, after preprocessing.")
    preprocessing: list[str] = Field(
        [], description="How the subject's text was normalised before a lexical match, by SEMAPV term, for a proposal."
    )
    reason: ReasonModel = Field(
        default_factory=ReasonModel, description="The reason for the mapping, by whom, and when."
    )
    model_config = ConfigDict(validate_assignment=True)

    @field_validator("subjectId", "objectId")
    @classmethod
    def absolute(cls, v: Optional[str], info: ValidationInfo) -> Optional[str]:
        if v is None or (info.field_name == "objectId" and v == cls.NO_TERM):
            return v
        if not PythonPatterns.ABSOLUTE_IRI.fullmatch(v):
            raise ValueError(
                (
                    f"`{v}` in `{info.field_name}` is not an absolute IRI, so it would be interpreted as a path. Write a "
                    f"private code as `{cls.CODES[info.field_name]}`. [whyqd:iri-not-absolute]"
                )
            )
        return v

    @property
    def subject(self) -> str | None:
        """What names the subject: its one IRI, code, or label."""
        return self.subjectId or self.subjectCode or self.subjectLabel

    @property
    def target(self) -> str | None:
        """What names the object: its one IRI, code, or label."""
        return self.objectId or self.objectCode or self.objectLabel


class CorrespondenceModel(BaseModel):
    """One version of a correspondence: a source's labels, or one list's terms, mapped onto a term list's terms or a
    destination schema's fields, as an [SSSOM](https://github.com/mapping-commons/sssom/blob/9287d104437ad702fa4e74b1ea2b42a879b877ae/src/docs/spec-model.md)
    mapping set describes it, in whyqd's keys.

    `subject` is absent where the subject is a source's own labels; `object` names the list, or the schema, mapped onto.
    `release` is the correspondence's version, which an action's `correspondence` names beside the checksum of the copy
    it relies on. A licence, which SSSOM requires of a set, is held in `citation`.
    """

    # A wrangler's bookkeeping, left out of the checksum a reference pins, so two copies of one correspondence carry one
    BOOKKEEPING: ClassVar[tuple[str, ...]] = ("uuid", "name", "version")

    uuid: Identifier = Field(description="Automatically generated unique identity for the correspondence.")
    name: DefinitionName = Field(
        ...,
        description="Machine-readable term to address this correspondence: trimmed, lower case, its spaces underscores.",
    )
    iri: Optional[str] = Field(None, description="The correspondence's IRI, if it is published; absent if private.")
    title: Optional[Text] = Field(None, description="A human-readable name for the correspondence.")
    description: Optional[Text] = Field(None, description="What the correspondence maps, and for what.")
    release: str = Field(
        ..., description="The correspondence's version, which a reference specifies, such as `2026-04`."
    )
    subject: Optional[ReferenceModel] = Field(
        None, description="The term list whose terms are mapped; absent where the subjects are a source's own terms."
    )
    object: ReferenceModel = Field(
        ..., description="The term list, or destination schema, to which the subjects are mapped."
    )
    mappings: list[MappingModel] = Field(..., description="The mappings, and no others.")
    citation: Optional[CitationModel] = Field(None, description="Optional full citation for the correspondence.")
    version: list[VersionModel] = Field(default=[], description="Version and update history for the definition.")
    model_config = ConfigDict(validate_assignment=True)

    @model_validator(mode="after")
    def mappings_identified(self) -> CorrespondenceModel:
        unnamed = [
            place
            for place, m in enumerate(self.mappings)
            if any(sum(getattr(m, key) is not None for key in side) != 1 for side in MappingModel.SIDES)
        ]
        if unnamed:
            raise ValueError(
                (
                    f"Correspondence `{self.name}` has mappings {FindingModel.listed([str(p) for p in unnamed])}, by "
                    "place from 0, without exactly one subject and one object. Specify each once, by a label, an IRI, or "
                    "a code. [whyqd:correspondence-unidentified]"
                )
            )
        return self
