# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pydantic import field_validator, ConfigDict, BaseModel, Field, ValidationInfo, model_validator
from typing import ClassVar, List, Optional, Union

from whyqd.config.patterns import PythonPatterns
from whyqd.dtypes import ExtensionKind, FieldType
from whyqd.models.citation import CitationModel
from whyqd.models.extension import ExtensionModel
from whyqd.models.fields import FieldModel
from whyqd.models.identifier import DefinitionName, Identifier
from whyqd.models.report import FindingModel
from whyqd.models.text import Text
from whyqd.models.version import VersionModel


class SchemaModel(BaseModel):
    """The fields that source data have, or that destination data must have.

    Two fields cannot have the same name. A field may have a type of your own only if `extensions` specifies it.
    """

    # What joins the schema's IRI and a field's name in the field's IRI
    FRAGMENT: ClassVar[str] = "#"

    uuid: Identifier = Field(description="Automatically generated unique identity for the schema.")
    name: DefinitionName = Field(
        ...,
        description="Machine-readable term to address this schema: trimmed, lower case, its spaces underscores.",
    )
    iri: Optional[str] = Field(
        None,
        description=(
            "The schema's IRI, if it is published; absent if private. Each field's IRI is the schema's, then `#` "
            "and the field's name."
        ),
    )
    title: Optional[Text] = Field(None, description="A human-readable version of the schema name.")
    release: Optional[str] = Field(
        None,
        description=(
            "A human-readable name for this copy of the schema, such as `2026 relief categories`. It does not "
            "set an order: the edit history's latest `updated` shows which copy came first."
        ),
    )
    description: Optional[Text] = Field(
        None,
        description="A complete description of the schema. Depending on how complex your work becomes, try and be as helpful as possible to 'future-you'. You'll thank yourself later.",
    )
    fields: List[FieldModel] = Field(
        default=[],
        description="The schema's fields, in order. Each must have a `name` and a `type`.",
    )
    missingValues: list[str] = Field(
        default=[],
        description="Text that means there is no value. There could be a variety of these, such as `..` or `-`.",
    )
    primaryKey: Optional[Union[list[str], str]] = Field(
        default=None,
        description="A field or set of fields which uniquely identifies each row in the table. Specify using the `name` of relevant fields.",
    )
    index: Optional[int] = Field(
        None,
        description=(
            "A 1.x schema's row count, preserved to save it as 1.x. It limits nothing: a row-level action's rows "
            "are validated against its data source's `index`."
        ),
    )
    citation: Optional[CitationModel] = Field(None, description="The schema's citation.")
    extensions: list[ExtensionModel] = Field([], description="The extension types the schema's fields use.")
    version: List[VersionModel] = Field(default=[], description="Version and update history for the schema.")
    model_config = ConfigDict(validate_assignment=True)

    @field_validator("iri")
    @classmethod
    def absolute(cls, v: Optional[str], info: ValidationInfo) -> Optional[str]:
        """Raise an error for an IRI that is not absolute, or that contains a `#`."""
        if v is not None and (not PythonPatterns.ABSOLUTE_IRI.fullmatch(v) or cls.FRAGMENT in v):
            raise ValueError(
                f"Schema `{info.data.get('name')}` has the IRI `{v}`, which is not an absolute IRI without a "
                f"`{cls.FRAGMENT}`, as a field's IRI adds one. Write one such as `https://example.org/schemas/rates`. [whyqd:iri-not-absolute]"
            )
        return v

    @field_validator("fields")
    @classmethod
    def are_fields_unique(cls, v: List[FieldModel], info: ValidationInfo):
        """Raise an error for two fields with one name."""
        names = [f.name for f in v]
        repeated = sorted({name for name in names if names.count(name) > 1})
        if repeated:
            raise ValueError(
                (
                    f"Schema `{info.data.get('name')}` has fields {', '.join((f'`{name}`' for name in repeated))} more "
                    "than once. Rename or remove the duplicates. [whyqd:field-repeated]"
                )
            )
        return v

    @model_validator(mode="after")
    def types_declared(self) -> SchemaModel:
        """Raise an error for a field whose extension type the schema does not specify."""
        builtin = {t.value for t in FieldType}
        declared = {e.name.lower() for e in self.extensions if e.kind == ExtensionKind.TYPE.value}
        if undeclared := [f.name for f in self.fields if f.dtype not in builtin and f.dtype.lower() not in declared]:
            names = FindingModel.listed([f"`{name}`" for name in undeclared], limit=None)
            raise ValueError(
                (
                    f"Schema `{self.name}` has fields {names} of an extension type it does not specify. Specify each in "
                    "its `extensions`. [whyqd:type-undeclared]"
                )
            )
        return self
