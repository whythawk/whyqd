# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

from whyqd.models.checksum import ChecksumModel
from whyqd.models.citation import CitationModel
from whyqd.models.identifier import DefinitionName, Identifier
from whyqd.models.reference import ReferenceModel
from whyqd.models.report import FindingModel
from whyqd.models.term import TermModel
from whyqd.models.text import Text
from whyqd.models.version import VersionModel


class OriginModel(BaseModel):
    """The publisher's file a term list was imported from: where it was read, its format, and its checksums, so the
    import can be repeated and its source validated."""

    location: str = Field(..., description="The file's IRI or path, as it was read.")
    mime: str = Field(..., description="The file's media type, such as `application/rdf+xml` or `text/turtle`.")
    checksums: list[ChecksumModel] = Field([], description="Checksums of the file's bytes.")
    model_config = ConfigDict(validate_assignment=True)


class TermListModel(BaseModel):
    """One version of a list of terms a field's categories are drawn from, published or private, as a
    [SKOS](https://www.w3.org/TR/skos-reference/) concept scheme describes it. Its terms are exactly those it names:
    whyqd reads a list as closed.

    A published list has an IRI, and so has each of its terms; a private list may have neither, its terms then
    identified by their codes. `release` is the publisher's version, which a field's `termList` names beside the
    checksum of the copy it relies on.
    """

    # A wrangler's bookkeeping, left out of the checksum a reference pins, so two copies of one list carry one checksum
    BOOKKEEPING: ClassVar[tuple[str, ...]] = ("uuid", "name", "version")

    uuid: Identifier = Field(description="Automatically generated unique identity for the term list.")
    name: DefinitionName = Field(
        ...,
        description="Machine-readable term to address this list: trimmed, lower case, its spaces underscores.",
    )
    iri: Optional[str] = Field(
        None, description="The list's IRI, its concept scheme's or ontology's; absent if private."
    )
    title: Optional[Text] = Field(None, description="A human-readable name for the list.")
    description: Optional[Text] = Field(None, description="What the list contains, and for what.")
    release: str = Field(
        ...,
        description="The publisher's version of the list, which a reference specifies, such as `1.25-20260626T1230Z`.",
    )
    origin: Optional[OriginModel] = Field(None, description="The publisher's file from which the list was derived.")
    roots: list[str] = Field(
        [], description="The terms, by IRI, whose branches the list contains; empty for the whole list."
    )
    notation: Optional[str] = Field(
        None,
        description="The system of the terms' codes, by its IRI, such as ISO 3166's; absent if the publisher specifies none.",
    )
    variantOf: Optional[ReferenceModel] = Field(
        None, description="The published list of which a private one is a variant."
    )
    terms: list[TermModel] = Field(..., description="The list's terms, and no others.")
    citation: Optional[CitationModel] = Field(None, description="Optional full citation for the list.")
    version: list[VersionModel] = Field(default=[], description="Version and update history for the definition.")
    model_config = ConfigDict(validate_assignment=True)

    @model_validator(mode="after")
    def terms_identified(self) -> TermListModel:
        if unidentified := [t.label for t in self.terms if (t.iri if self.iri else t.identifier) is None]:
            needs = "an IRI, as its list has one" if self.iri else "an IRI or a code"
            names = FindingModel.listed([f"`{label}`" for label in unidentified])
            raise ValueError(
                (
                    f"Term list `{self.name}` has terms {names} without {needs}. Add one to each. "
                    "[whyqd:term-list-unidentified]"
                )
            )
        identifiers = [t.identifier for t in self.terms]
        if repeated := sorted({i for i in identifiers if identifiers.count(i) > 1}):
            names = FindingModel.listed([f"`{i}`" for i in repeated])
            raise ValueError(
                (
                    f"Term list `{self.name}` contains terms {names} more than once. Remove the duplicates. "
                    "[whyqd:term-list-repeated]"
                )
            )
        return self
