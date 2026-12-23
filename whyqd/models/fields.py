# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import warnings
from pydantic import ConfigDict, BaseModel, Field, ValidationInfo, WithJsonSchema, field_validator, model_validator
from typing import Annotated, Optional, Union

from whyqd.config.currencies import CurrencyCodes
from whyqd.config.patterns import JsonSchemaPatterns
from whyqd.models.constraints import ConstraintsModel
from whyqd.models.extension import ExtensionModel
from whyqd.models.identifier import Identifier
from whyqd.models.policy import PolicyModel
from whyqd.models.reference import ReferenceModel
from whyqd.models.report import FindingModel
from whyqd.models.text import Text
from whyqd.dtypes import FieldFamilies, FieldType, TermValue

ExtensionTypeName = Annotated[str, WithJsonSchema({"type": "string", "pattern": JsonSchemaPatterns.EXTENSION})]
CurrencyCode = Annotated[str, WithJsonSchema({"type": "string", "pattern": JsonSchemaPatterns.CURRENCY})]


class FieldModel(BaseModel):
    """One field of a schema: its name, its type, the constraints on its values, and the policy that coerces them.

    The type is one of whyqd's, or an extension type, whose name begins `ext_` and which the schema's `extensions`
    specifies. The items of a `list` have a type of their own, `itemType`, as in
    [Table Schema](https://datapackage.org/standard/table-schema/#list).
    """

    uuid: Identifier = Field(description="Unique identity for the field. Automatically generated.")
    name: str = Field(
        ...,
        description="Defined exactly as it appears in the source data. By convention, it should be a machine-readable term to uniquely address this field. Should not have spaces. CamelCase or snake_case for preference.",
    )
    title: Optional[Text] = Field(None, description="A human-readable version of the field name.")
    description: Optional[Text] = Field(None, description="A description for the field.")
    dtype: Union[FieldType, ExtensionTypeName] = Field(
        ...,
        alias="type",
        description="A field must contain values of a specific type: whyqd's, or an extension type its schema specifies.",
    )
    itemType: Optional[FieldType] = Field(
        None,
        description=(
            "The type of a `list`'s items: `string`, `integer`, `number`, `boolean`, `date`, `datetime`, or "
            "`time`; `string` by default."
        ),
    )
    example: Optional[str] = Field(None, description="An example value, as a string, for the field.")
    currency: Optional[CurrencyCode] = Field(
        None,
        description=(
            "The currency of the field's amounts, by its ISO 4217 code, such as `GBP`, on a `number` or "
            "`integer` field or a `list` of either. It describes what the values mean, and does not convert or "
            "coerce them."
        ),
    )
    constraints: Optional[ConstraintsModel] = Field(
        None, description="A set of optional constraints to define the field."
    )
    policy: Optional[PolicyModel] = Field(
        None, description="The policy by which the field's text is coerced to its type."
    )
    termList: Optional[ReferenceModel] = Field(
        None,
        description=(
            "The versioned term list from which the field's categories are derived, by the checksum of its copy, "
            "taking precedence over `enum`."
        ),
    )
    termValue: Optional[TermValue] = Field(
        None,
        description=(
            "What a cell categorised from the field's `termList` contains: the term's `iri`, its `code`, or its "
            "`label`; `iri` by default."
        ),
    )
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True, populate_by_name=True)

    @field_validator("dtype", mode="before")
    @classmethod
    def is_known(cls, v, info: ValidationInfo):
        """Raise an error for a type that is neither whyqd's nor an extension's."""
        if isinstance(v, FieldType) or v in {t.value for t in FieldType}:
            return v
        if isinstance(v, str) and v.lower().startswith(ExtensionModel.PREFIX):
            return v
        name = info.data.get("name")
        if v == FieldFamilies.ARRAY:
            raise ValueError(
                (
                    f"Field `{name}` is `{v}`, which whyqd reserves for a JSON array, and does not yet support. A list of "
                    f"one type of item is `{FieldType.LIST.value}`, with its `itemType`. Specify that instead. "
                    "[whyqd:type-unknown]"
                )
            )
        raise ValueError(
            f"Field `{name}` has type `{v}`, which is not one of whyqd's, nor an extension's, whose names begin "
            f"`{ExtensionModel.PREFIX}`. Use one of whyqd's types. [whyqd:type-unknown]"
        )

    @model_validator(mode="after")
    def item_type_fits(self) -> FieldModel:
        """Raise an error for an `itemType` on a field that is not a `list`, or one that a list cannot contain."""
        if self.itemType is None:
            return self
        if self.dtype != FieldType.LIST.value:
            raise ValueError(
                (
                    f"Field `{self.name}` is `{self.dtype}`, so it has no items for `itemType` to describe. Remove it, or "
                    f"make the field a `{FieldType.LIST.value}`. [whyqd:item-type-not-list]"
                )
            )
        if self.itemType not in FieldFamilies.ITEMS:
            allowed = FindingModel.listed([f"`{t}`" for t in sorted(FieldFamilies.ITEMS)], limit=None)
            raise ValueError(
                (
                    f"Field `{self.name}` has items of type `{self.itemType}`, which a list cannot contain. Use {allowed}"
                    ". [whyqd:item-type]"
                )
            )
        return self

    @model_validator(mode="after")
    def policy_fits(self) -> FieldModel:
        """Standardise the policy's date patterns, and raise an error for a policy that does not fit the field's type."""
        # An extension type reads only the parts of a policy it declares, checked as its schema loads it
        if self.policy and self.dtype in {t.value for t in FieldType}:
            self.policy.standardise(dtype=self.dtype)
            self.policy.check(name=self.name, dtype=self.dtype)
        return self

    @model_validator(mode="after")
    def usdate_deprecated(self) -> FieldModel:
        """Warn that `usdate` is only for 1.x definitions."""
        # A 1.x definition's `usdate` is a `date` once read, so only a current one declares it
        if self.dtype == FieldType.USDATE.value:
            warnings.warn(
                (
                    f"Field `{self.name}` is `usdate`, which is only for 1.x definitions. Specify `date` with a "
                    "month-first `policy`, such as `MM/dd/yyyy`. [whyqd:usdate-deprecated]"
                ),
                FutureWarning,
                stacklevel=2,
            )
        return self

    @model_validator(mode="after")
    def term_list_fits(self) -> FieldModel:
        """Raise an error for a term list without its checksum, or a `termValue` without a term list."""
        if self.termList and self.termList.checksum is None:
            raise ValueError(
                (
                    f"Field `{self.name}` references term list `{self.termList.source}` without its checksum. Add the "
                    "checksum to the reference. [whyqd:term-list-unpinned]"
                )
            )
        if self.termValue and not self.termList:
            raise ValueError(
                (
                    f"Field `{self.name}` has a `termValue` but no `termList`, whose terms it would write. Remove it, or "
                    "reference a term list. [whyqd:term-value-no-list]"
                )
            )
        return self

    @model_validator(mode="after")
    def currency_fits(self) -> FieldModel:
        """Raise an error for a currency that is not an ISO 4217 code, or on a field that has no amounts."""
        if self.currency is None:
            return self
        if self.currency not in CurrencyCodes.codes():
            raise ValueError(
                (
                    f"Field `{self.name}` has the currency `{self.currency}`, which is not an ISO 4217 code. Write one "
                    "such as `GBP` or `EUR`. [whyqd:currency-unknown]"
                )
            )
        amounts = self.itemType if self.dtype == FieldType.LIST.value else self.dtype
        if amounts not in FieldFamilies.NUMBERS:
            raise ValueError(
                (
                    f"Field `{self.name}` is `{self.dtype}`, which has no amounts for `currency` to describe. Remove it, "
                    f"or make the field a `{FieldType.NUMBER.value}`, an `{FieldType.INTEGER.value}`, or a `"
                    f"{FieldType.LIST.value}` of either. [whyqd:currency-type]"
                )
            )
        return self

    @model_validator(mode="after")
    def zero_fits(self) -> FieldModel:
        """Raise an error for `zeroAsTrue` on a field that is not a number."""
        if self.constraints and self.constraints.zeroAsTrue and self.dtype not in FieldFamilies.NUMBERS:
            raise ValueError(
                (
                    f"Field `{self.name}` is `{self.dtype}`, which has no zero, so `zeroAsTrue` cannot apply. Remove it, "
                    "or change the field's type. [whyqd:constraint-zero-as-true]"
                )
            )
        return self
