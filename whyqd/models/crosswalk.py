# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pydantic import ConfigDict, BaseModel, Field
from typing import Optional

from whyqd.models.actionscript import ActionScriptModel
from whyqd.models.citation import CitationModel
from whyqd.models.extension import ExtensionModel
from whyqd.models.identifier import DefinitionName, Identifier
from whyqd.models.schema import SchemaModel
from whyqd.models.text import Text
from whyqd.models.version import VersionModel


class CrosswalkModel(BaseModel):
    """The mapping of a source schema's fields to a destination schema's, as a series of actions."""

    uuid: Identifier = Field(description="Automatically generated unique identity for the crosswalk.")
    name: DefinitionName = Field(
        ...,
        description="Machine-readable term to address this crosswalk: trimmed, lower case, its spaces underscores.",
    )
    title: Optional[Text] = Field(None, description="A human-readable version of the crosswalk name.")
    description: Optional[Text] = Field(
        None,
        description="A complete description of the crosswalk. Depending on how complex your work becomes, try and be as helpful as possible to 'future-you'. You'll thank yourself later.",
    )
    schemaSource: Optional[SchemaModel] = Field(
        None,
        description="The schema of the source data.",
    )
    schemaDestination: Optional[SchemaModel] = Field(
        None,
        description="The schema to which the destination data must conform.",
    )
    actions: list[ActionScriptModel] = Field(
        default=[],
        description="The actions, in the order in which a transform performs them.",
    )
    citation: Optional[CitationModel] = Field(None, description="The crosswalk's citation.")
    extensions: list[ExtensionModel] = Field([], description="The extension actions the crosswalk uses.")
    version: list[VersionModel] = Field(default=[], description="Version and update history for the crosswalk.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)
