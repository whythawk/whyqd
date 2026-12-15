# SPDX-License-Identifier: BSD-3-Clause
from enum import Enum, nonmember


class EncodingMethod(str, Enum):
    """How a file's encoding was determined, the methods a read tries in order."""

    BOM = "bom"
    DECLARED = "declared"
    UTF8 = "utf-8"
    WINDOWS_1252 = "windows-1252"

    DESCRIPTIONS = nonmember(
        {
            BOM: "The file opens with a byte-order mark naming its encoding, which overrides any declaration.",
            DECLARED: "Declared by the wrangler.",
            UTF8: "The file decodes as strict UTF-8.",
            WINDOWS_1252: "Read as windows-1252, which decodes any byte and loses none, since no other method determined it.",
        }
    )

    @property
    def describe(self) -> str:
        """What this value means."""
        return self.DESCRIPTIONS[self.value]
