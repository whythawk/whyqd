# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar

from whyqd.dtypes import ActionKind, FieldType, TextOutput


class BaseAction:
    """What an action defines about itself, which whyqd uses to validate its scripts and to describe it.

    An action defines only those that apply to it.

    Attributes:
      kind: What the action works on: fields, the whole table, or categories. Its base class defines this.
      templates: The forms of its script.
      examples: Valid scripts, as a wrangler would write them.
      reads_as: The type to which its source fields are coerced, whatever their type in the source schema.
      dated: Its source fields are in pairs, a value and its date, and only the dates are coerced to `reads_as`.
      maps_directly: It assigns a source field's values unchanged, so the types of the two fields must not conflict.
      outputs: How many columns of text it produces, which is how many policies it can have.
      references_correspondence: It can use a correspondence.
      takes_value: Its script has a value instead of source fields.
      melts: It pivots its source fields into rows, so no later action can use them.
      destinations: How many destination fields its script must have. If `None`, it can have any number.

    Examples:
      ```python
      class Action(BaseSchemaAction):
          reads_as = FieldType.NUMBER
      ```
    """

    kind: ClassVar[ActionKind | None] = None
    templates: ClassVar[tuple[str, ...]] = ()
    examples: ClassVar[tuple[str, ...]] = ()
    reads_as: ClassVar[FieldType | None] = None
    dated: ClassVar[bool] = False
    maps_directly: ClassVar[bool] = False
    outputs: ClassVar[TextOutput] = TextOutput.NONE
    references_correspondence: ClassVar[bool] = False
    takes_value: ClassVar[bool] = False
    melts: ClassVar[bool] = False
    destinations: ClassVar[int | None] = None

    def data(self) -> str | None:
        """Return the version of any data the action depends on, for a transform to record.

        An extension action that uses a trained model or a lookup table returns its checksum, or its version, as either
        can change without a new version of the extension. whyqd's own actions have no such data.

        Returns:
          The checksum or version, or `None` if the action depends on no data.
        """
        return None
