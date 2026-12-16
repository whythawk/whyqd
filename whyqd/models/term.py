# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

from whyqd.models.text import Text


class TermModel(BaseModel):
    """One term of a term list, as [SKOS](https://www.w3.org/TR/skos-reference/) describes a concept: its IRI, its
    code (`skos:notation`), its label (`skos:prefLabel`), and its definition (`skos:definition`), with whether its
    publisher has retired it, and the terms that replace it or that a wrangler should consider instead.

    A retired term may have no label, since a publisher may strip it on retiring the term: it stays as a forwarding
    address, so data or a script naming its IRI or code is offered what replaced it.
    """

    iri: Optional[str] = Field(None, description="The term's IRI; absent only in a private list, whose codes identify.")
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
        """What identifies the term in its list: its IRI, or its code where it has none."""
        return self.iri or self.code
