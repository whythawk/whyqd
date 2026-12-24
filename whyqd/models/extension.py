# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar, Optional

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from whyqd.dtypes import ExtensionKind


class ExtensionModel(BaseModel):
    """An action or type that a definition uses and another package provides.

    Its name begins `ext_`, in any case, such as `ext_postcode` or `EXT_NORMALISE_ADDRESS`. None of whyqd's own names
    do.

    Specify the versions the definition accepts as a Python
    [version specifier](https://packaging.python.org/en/latest/specifications/version-specifiers/), such as
    `>=1.2.3,<2`.
    """

    PREFIX: ClassVar[str] = "ext_"

    name: str = Field(..., description="The action's or type's name, as a definition writes it, beginning `ext_`.")
    kind: ExtensionKind = Field(..., description="Whether it is an action or a type.")
    distribution: str = Field(..., description="The installed package that provides it.")
    version: str = Field(..., description="The versions of that package the definition accepts.")
    iri: Optional[str] = Field(None, description="An IRI that defines the extension's meaning.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)

    @field_validator("name")
    @classmethod
    def is_prefixed(cls, v: str) -> str:
        """Raise an error for a name without the prefix that sets an extension's names apart from whyqd's own."""
        if not v.lower().startswith(cls.PREFIX):
            raise ValueError(
                f"Extension `{v}` does not begin with `{cls.PREFIX}`, which sets an extension apart from whyqd's own "
                f"actions and types. Name it `{cls.PREFIX}{v}`, in its package too. [whyqd:extension-prefix]"
            )
        return v

    @field_validator("version")
    @classmethod
    def is_specifier(cls, v: str, info: ValidationInfo) -> str:
        """Raise an error for a version that is not a version specifier."""
        try:
            SpecifierSet(v)
        except InvalidSpecifier as e:
            raise ValueError(
                f"Extension `{info.data.get('name')}`: `{v}` is not a version specifier, such as `>=1.2.3,<2`. Correct "
                "its `version`. [whyqd:extension-specifier]"
            ) from e
        return v


class UsedExtensionModel(ExtensionModel):
    """An extension that a transform used, at the exact version that ran, such as `==1.2.3`.

    An extension's data, such as a trained model, can change when its version does not, so `data` identifies it.
    """

    data: Optional[str] = Field(
        None,
        description=(
            "What the extension ran with apart from its code, such as its model's checksum, as it reports it; "
            "absent if it has none."
        ),
    )
