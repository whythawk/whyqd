# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pydantic import ConfigDict, BaseModel, Field
from typing import Optional

from whyqd.models.citation import CitationModel
from whyqd.models.crosswalk import CrosswalkModel
from whyqd.models.datasource import DataSourceModel
from whyqd.models.extension import UsedExtensionModel
from whyqd.models.identifier import DefinitionName, Identifier
from whyqd.models.reference import ReferenceModel
from whyqd.models.text import Text
from whyqd.models.utc import UtcTime
from whyqd.models.version import VersionModel


class TransformModel(BaseModel):
    """A crosswalk performed on source data, with a record of both and of the destination data it produced.

    It also records when it ran, with which version of whyqd, and the term lists and extensions it used, so that anyone
    can run it again and validate the result.
    """

    uuid: Identifier = Field(description="Automatically generated unique identity for the transform.")
    name: DefinitionName = Field(
        ...,
        description="Machine-readable term to address this transform: trimmed, lower case, its spaces underscores.",
    )
    title: Optional[Text] = Field(None, description="A human-readable version of the transform name.")
    description: Optional[Text] = Field(
        None,
        description="A complete description of the transform. Depending on how complex your work becomes, try and be as helpful as possible to 'future-you'. You'll thank yourself later.",
    )
    dataSource: Optional[DataSourceModel] = Field(
        None,
        description="The source data, which the crosswalk's source schema describes.",
    )
    dataDestination: Optional[DataSourceModel] = Field(
        None,
        description="The destination data, which conform to the crosswalk's destination schema.",
    )
    crosswalk: Optional[CrosswalkModel] = Field(
        None,
        description="The crosswalk the transform performs.",
    )
    citation: Optional[CitationModel] = Field(None, description="The transform's citation.")
    started: Optional[UtcTime] = Field(None, description="When the transform last ran, in UTC.")
    ended: Optional[UtcTime] = Field(None, description="When that run ended, in UTC.")
    whyqd: Optional[str] = Field(None, description="The version of whyqd that ran it.")
    references: list[ReferenceModel] = Field(
        [],
        description="The term lists the transform used, each as its schemas reference it, by the checksum of its content.",
    )
    extensions: list[UsedExtensionModel] = Field(
        [],
        description=(
            "The extensions the transform used, each at the exact version that ran (`==1.2.3`), with what it ran "
            "with apart from its code."
        ),
    )
    version: list[VersionModel] = Field(default=[], description="Version and update history for the transform.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)
