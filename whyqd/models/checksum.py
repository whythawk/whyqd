# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pydantic import ConfigDict, BaseModel, Field

from whyqd.dtypes import ChecksumContent


class ChecksumModel(BaseModel):
    """The hash by which a file or a definition is validated as unchanged.

    `algorithm` and `checksumValue` are [SPDX](https://spdx.dev/)'s names. `content` is whyqd's own.
    """

    algorithm: str = Field(..., description="SPDX's name for the hash algorithm, such as `BLAKE2b-512`.")
    checksumValue: str = Field(..., description="The digest, in lowercase hexadecimal.")
    content: ChecksumContent = Field(..., description="What was hashed.")
    model_config = ConfigDict(use_enum_values=True, validate_assignment=True)
