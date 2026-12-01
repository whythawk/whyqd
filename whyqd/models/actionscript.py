# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar, Optional, Union
from pydantic import ConfigDict, BaseModel, Field, model_validator

from whyqd.dtypes import TextOutput
from whyqd.models.identifier import Identifier
from whyqd.models.policy import PolicyModel
from whyqd.models.reason import ReasonModel
from whyqd.models.reference import ReferenceModel
from whyqd.parsers.script import ScriptParser


class ActionScriptModel(BaseModel):
    """One step of a crosswalk: its action script, why it holds, the correspondence a `CATEGORISE` step cites, and how
    to read the text it builds. Only `script` is required."""

    SCRIPT: ClassVar[ScriptParser] = ScriptParser()

    uuid: Identifier = Field(description="Unique identity for the Action. Automatically generated.")
    script: str = Field(..., description="An action script.")
    reason: Optional[ReasonModel] = Field(None, description="Why the step holds, covering every mapping in it.")
    correspondence: Optional[ReferenceModel] = Field(
        None, description="The versioned correspondence a `CATEGORISE` step cites for its mappings."
    )
    policy: Optional[Union[PolicyModel, dict[str, PolicyModel]]] = Field(
        None,
        description="How to read the text the step builds: one policy for `UNITE` and `NEW`, and for `SEPARATE` one "
        "per destination field it writes.",
    )
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)

    def action(self) -> type | None:
        """The class of the action the script names, or `None` where whyqd has none of that name."""
        # The actions import the models, so they are found once the models have loaded
        from whyqd.crosswalk.actions import actions

        return actions.get(self.SCRIPT.get_action_name(script=self.script))

    @model_validator(mode="after")
    def policy_builds_text(self) -> ActionScriptModel:
        if self.policy is None:
            return self
        name = self.SCRIPT.get_action_name(script=self.script)
        outputs = getattr(self.action(), "outputs", TextOutput.NONE)
        if outputs is TextOutput.NONE:
            raise ValueError(
                f"`{name}` builds no text, so a format goes on the source field it reads. Move the `policy` there. "
                "[whyqd:policy-on-action]"
            )
        per_field = outputs is TextOutput.PER_FIELD
        if isinstance(self.policy, dict) != per_field:
            raise ValueError(
                f"`{name}` needs {'one policy per destination field' if per_field else 'one policy'}, "
                "as it writes that many outputs. Change its `policy`. [whyqd:policy-on-action]"
            )
        return self

    @model_validator(mode="after")
    def correspondence_categorises(self) -> ActionScriptModel:
        if self.correspondence and not getattr(self.action(), "cites_correspondence", False):
            raise ValueError(
                f"Step `{self.script}` cites a correspondence, which only a `CATEGORISE` step maps by. Remove its "
                "`correspondence`. [whyqd:correspondence-not-categorise]"
            )
        return self
