# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Optional, Union
from pydantic import ConfigDict, BaseModel, Field, model_validator

from whyqd.models.identifier import Identifier
from whyqd.models.policy import PolicyModel
from whyqd.models.reason import ReasonModel
from whyqd.models.reference import ReferenceModel


class ActionScriptModel(BaseModel):
    """One action of a crosswalk: its script, and optionally its reason, correspondence, and policy.

    Only a `CATEGORISE` action may have a `correspondence`, and only `NEW`, `SEPARATE`, and `UNITE` a `policy`. The
    crosswalk validates both when you add the action.
    """

    uuid: Identifier = Field(description="Unique identity for the action. Automatically generated.")
    script: str = Field(..., description="The action's script.")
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
        """Raise an error for a reference to a correspondence without its checksum."""
        if self.correspondence and self.correspondence.checksum is None:
            raise ValueError(
                (
                    f"Action `{self.script}` references correspondence `{self.correspondence.source}` without its "
                    "checksum. Add the checksum to the reference. [whyqd:correspondence-unpinned]"
                )
            )
        return self
