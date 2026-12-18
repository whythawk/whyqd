# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar, Union, Optional
from pydantic import BaseModel, Field, StrictBool

from whyqd.models.identifier import Identifier
from whyqd.models.text import Text


class CategoryModel(BaseModel):
    """One of a field's categories: a term, or `true` or `false` if the categories are booleans.

    A crosswalk's scripts refer to a category by its `name`. A category derived from a term list also has the term's
    code and IRI, if the list has them.
    """

    # What a saved schema keeps of a default from a term list, by which the list's term is found again
    IDENTITY: ClassVar[tuple[str, ...]] = ("uuid", "name")

    uuid: Identifier = Field(description="Unique identity for the category. Automatically generated.")
    # Little gotcha ... if bool is 2nd, then any bools are automatically coerced to string ... order is priority.
    # Second gotcha, Pydantic is quite liberal with what it classifies as bool https://docs.pydantic.dev/latest/usage/types/booleans/
    name: Union[StrictBool, str] = Field(..., description="The term, as a crosswalk's scripts write it.")
    title: Optional[Text] = Field(None, description="The term's human-readable label, in one language or several.")
    description: Optional[Text] = Field(None, description="What the term means.")
    code: Optional[str] = Field(
        None, description="The term's code in its list, which identifies it where its label may change."
    )
    iri: Optional[str] = Field(None, description="The term's IRI, if it is from a published term list.")
