# SPDX-License-Identifier: BSD-3-Clause
from enum import Enum


class ChecksumContent(str, Enum):
    """What a checksum hashed.

    - `bytes`: the file itself, so any change to the file changes it.
    - `fp0`: the data in the file, each cell's type and text. Saving the file again without changing its data does not
      change it. A PDF has none.
    - `definition`: a definition's content, as canonical JSON
      ([RFC 8785](https://www.rfc-editor.org/rfc/rfc8785)), without its version history.
    - `table-1x`: the table as whyqd 1.x read it with pandas.
    """

    TABLE_1X = "table-1x"
    FP0 = "fp0"
    BYTES = "bytes"
    DEFINITION = "definition"
