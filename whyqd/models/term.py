# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

from whyqd.models.text import Text


class TermModel(BaseModel):
    """One term of a term list.

    It is a [SKOS](https://www.w3.org/TR/skos-reference/) concept, with a code (`skos:notation`), a label
    (`skos:prefLabel`), and a definition (`skos:definition`).

    A term its publisher has retired stays in the list, so that whyqd can tell you which terms replace it. It may have
    no label, as some publishers remove it.
    """

    iri: Optional[str] = Field(None, description="The term's IRI; absent only in a private list.")
    code: Optional[str] = Field(None, description="The term's code in its list, such as `SO:0000704`.")
    label: Optional[str] = Field(None, description="The term's preferred label; absent only on a retired term.")
    description: Optional[Text] = Field(None, description="The term's definition.")
    deprecated: bool = Field(False, description="Whether the list's publisher has retired the term.")
    replacedBy: list[str] = Field([], description="The terms that replace a retired one, by IRI, or code if private.")
    consider: list[str] = Field(
        [], description="The terms to consider instead of a retired one, where none replaces it, by IRI or code."
    )
    model_config = ConfigDict(validate_assignment=True)

    @model_validator(mode="after")
    def labelled_if_live(self) -> TermModel:
        """Raise an error for a term without a label, unless it is retired."""
        if self.label is None and not self.deprecated:
            raise ValueError(
                (
                    f"Term `{self.identifier or 'with no IRI or code'}` has no label and is not retired, so a wrangler "
                    "cannot identify it. Add a label. [whyqd:term-unlabelled]"
                )
            )
        return self

    @property
    def identifier(self) -> str | None:
        """The term's IRI, or its code if it has none."""
        return self.iri or self.code
