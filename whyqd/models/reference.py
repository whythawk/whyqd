# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

from whyqd.models.checksum import ChecksumModel


class ReferenceModel(BaseModel):
    """The term list, correspondence, or other source that a definition uses, and its version.

    The version is required, as a definition never changes to a newer one by itself. A publisher may change a file
    without changing its version, so a field's `termList` and an action's `correspondence` must also have the checksum
    of the copy used.
    """

    source: str = Field(..., description="The source's IRI, or its path if it is private.")
    version: str = Field(..., description="The version used.")
    checksum: Optional[ChecksumModel] = Field(
        None,
        description=(
            "The checksum of the copy used, whose `content` is `definition`. Required for a field's `termList` and "
            "an action's `correspondence`."
        ),
    )
    model_config = ConfigDict(validate_assignment=True)
