# SPDX-License-Identifier: BSD-3-Clause
import os
import time
from typing import Annotated, ClassVar
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import AfterValidator, Field, StringConstraints


class IdentifierParser:
    """Create the identifiers of definitions and their parts, as UUIDv7.

    A UUIDv7 ([RFC 9562, section 5.7](https://www.rfc-editor.org/rfc/rfc9562#section-5.7)) begins with the time in
    milliseconds, so identifiers sort in the order in which they were created. Those created in the same millisecond
    are in no order, as whyqd fills the remaining bits with random data, without the standard's optional counter.

    A model's `uuid` has the type `Identifier`, which creates one if it is not specified. An identifier in a saved
    definition is preserved, so a 1.x definition's remain UUIDv4.

    Python's own `uuid.uuid7()` needs 3.14.

    Examples:
      ```python
      from whyqd.models.identifier import IdentifierParser

      identifier = IdentifierParser()
      identifier.new()  # UUID('019a2f6c-…'), version 7
      ```

    """

    _VERSION_AT: ClassVar[int] = 76
    _VARIANT_AT: ClassVar[int] = 62
    _VERSION: ClassVar[int] = 7 << _VERSION_AT
    _VARIANT: ClassVar[int] = 0b10 << _VARIANT_AT

    def new(self) -> UUID:
        """Return a new UUIDv7."""
        value = (time.time_ns() // 1_000_000 & (1 << 48) - 1) << 80 | int.from_bytes(os.urandom(10))
        value = value & ~(0xF << self._VERSION_AT) | self._VERSION
        value = value & ~(0b11 << self._VARIANT_AT) | self._VARIANT
        return UUID(int=value)

    def named(self, *, name: str) -> UUID:
        """Return the UUIDv5 of a name, such as a term's IRI, which is always the same for that name.

        It is in the URL namespace ([RFC 9562, section 5.5](https://www.rfc-editor.org/rfc/rfc9562#section-5.5)).
        """
        return uuid5(NAMESPACE_URL, name)


Identifier = Annotated[UUID, Field(default_factory=IdentifierParser().new)]
# A definition's machine-readable name: trimmed, lower case, and its spaces underscores
DefinitionName = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True), AfterValidator(lambda name: name.replace(" ", "_"))
]
