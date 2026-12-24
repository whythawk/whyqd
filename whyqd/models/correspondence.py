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
    """One mapping of a correspondence: a subject, the object it is mapped to, how they relate, and the reason.

    The subject is a source term, a column's name, or a term of a term list. The object is a term of a term list, or a
    destination field. If you have decided that a subject maps to nothing, its `objectId` is `sssom:NoTermFound`.

    **Specify the subject once, and the object once**, each by one of its three keys:

    - Its IRI, as `subjectId` or `objectId`.
    - Its code, as `subjectCode` or `objectCode`, if its term list is private.
    - Its label, as `subjectLabel` or `objectLabel`, for a source term, a column's name, or a field without an IRI.

    A mapping has the structure of one in
    [SSSOM](https://github.com/mapping-commons/sssom/blob/9287d104437ad702fa4e74b1ea2b42a879b877ae/src/docs/spec-model.md),
    with whyqd's names for its keys.
    """

    # SSSOM's value for a subject with no term in the object's list
    NO_TERM: ClassVar[str] = "sssom:NoTermFound"
    EXACT: ClassVar[str] = "skos:exactMatch"
    # The justification of a mapping a proposal makes, by matching text
    LEXICAL: ClassVar[str] = "semapv:LexicalMatching"
    # The justification of a proposed mapping once a wrangler has reviewed it
    REVIEWED: ClassVar[str] = "semapv:MappingReview"
    # The keys naming each side, an IRI, a code, and a label, of which a mapping holds exactly one, so no reader can
    # take another for it
    SIDES: ClassVar[tuple[tuple[str, ...], ...]] = (
        ("subjectId", "subjectCode", "subjectLabel"),
        ("objectId", "objectCode", "objectLabel"),
    )
    # Each side's key for an IRI, and its key for a code where the term has none
    CODES: ClassVar[dict[str, str]] = {side[0]: side[1] for side in SIDES}

    subjectLabel: Optional[str] = Field(None, description="The subject's label: a source term, or a column's name.")
    subjectId: Optional[str] = Field(None, description="The subject's IRI.")
    subjectCode: Optional[str] = Field(None, description="The subject's code, if its term list is private.")
    predicate: str = Field(
        EXACT, description="How the subject relates to the object, a SKOS mapping property or another."
    )
    objectId: Optional[str] = Field(
        None,
        description="The IRI of the object, a term or a field; or `sssom:NoTermFound` if the subject maps to none.",
    )
    objectCode: Optional[str] = Field(None, description="The object's code, if its term list is private.")
    objectLabel: Optional[str] = Field(
        None, description="The object's label, or a destination field's name if its schema has no IRI."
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
        """Raise an error for an IRI that is not absolute."""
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
        """The subject's IRI, code, or label, whichever the mapping specifies."""
        return self.subjectId or self.subjectCode or self.subjectLabel

    @property
    def target(self) -> str | None:
        """The object's IRI, code, or label, whichever the mapping specifies."""
        return self.objectId or self.objectCode or self.objectLabel


class CorrespondenceModel(BaseModel):
    """A mapping of source terms, or of column names, onto a term list or a schema, at one version.

    It has the structure of a mapping set in
    [SSSOM](https://github.com/mapping-commons/sssom/blob/9287d104437ad702fa4e74b1ea2b42a879b877ae/src/docs/spec-model.md),
    with whyqd's names for its keys. SSSOM requires a licence, which is the `licence` of the `citation`.

    An action's `correspondence` references it by its `release` and its checksum.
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
        None,
        description="The term list whose terms are mapped; absent if the subjects are source terms or column names.",
    )
    object: ReferenceModel = Field(
        ..., description="The term list, or destination schema, to which the subjects are mapped."
    )
    mappings: list[MappingModel] = Field(..., description="The mappings, and no others.")
    citation: Optional[CitationModel] = Field(None, description="The correspondence's citation.")
    version: list[VersionModel] = Field(default=[], description="Version and update history for the correspondence.")
    model_config = ConfigDict(validate_assignment=True)

    @model_validator(mode="after")
    def mappings_identified(self) -> CorrespondenceModel:
        """Raise an error for a mapping without exactly one subject and one object."""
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
