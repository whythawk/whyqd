# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Optional, Union
from pydantic import ConfigDict, BaseModel, Field, model_validator

from whyqd.models.identifier import Identifier
from whyqd.models.policy import PolicyModel
from whyqd.models.reason import ReasonModel
from whyqd.models.reference import ReferenceModel


class ActionScriptModel(BaseModel):
    """One action of a crosswalk: its script, why it holds, the correspondence a `CATEGORISE` action references, and how
    to read the text it builds. Only `script` is required. Whether its `policy` and `correspondence` suit its action is
    checked where the action is known, as the crosswalk parses the script (`CRUDAction.parse`)."""

    uuid: Identifier = Field(description="Unique identity for the Action. Automatically generated.")
    script: str = Field(..., description="An action script.")
    reason: Optional[ReasonModel] = Field(None, description="The reason for the action, covering every mapping in it.")
    correspondence: Optional[ReferenceModel] = Field(
        None, description="The versioned correspondence a `CATEGORISE` action references for its mappings."
    )
    policy: Optional[Union[PolicyModel, dict[str, PolicyModel]]] = Field(
        None,
        description=(
            "The policy by which to coerce the text the action produces: one policy for `UNITE` and `NEW`, and "
            "for `SEPARATE` one per destination field it writes."
        ),
    )
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)

    @model_validator(mode="after")
    def correspondence_pinned(self) -> ActionScriptModel:
        if self.correspondence and self.correspondence.checksum is None:
            raise ValueError(
                (
                    f"Action `{self.script}` references correspondence `{self.correspondence.source}` without its "
                    "checksum. Add the checksum to the reference. [whyqd:correspondence-unpinned]"
                )
            )
        return self
