# SPDX-License-Identifier: BSD-3-Clause
from enum import Enum


class ExtensionKind(str, Enum):
    """What an extension adds to whyqd: an `action`, or a field `type`."""

    ACTION = "action"
    TYPE = "type"

    @property
    def group(self) -> str:
        """The entry point group in which a package registers an extension of this kind, such as `whyqd.actions`."""
        return f"whyqd.{self.value}s"
