# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar

from whyqd.dtypes import ActionKind, FieldType, TextOutput


class BaseAction:
    """What any action declares about itself, so whyqd asks the action rather than keeping a list of names. Each
    defaults to the action doing none of these; an action sets those it does.

    Attributes:
      kind: What it works on, set by its base: fields, the table's rows, or a field's categories.
      templates: Its script's forms, each term named for what it holds.
      examples: Scripts it parses, as a wrangler would write them.
      reads_as: The type it reads each source as, whatever the source schema declares.
      dated: Its sources come in pairs, each value with the date beside it, and only the dates are read as `reads_as`.
      maps_directly: Its destination takes a source's value as it is, so the two fields' types must agree.
      outputs: How many columns of text it builds, so how many policies it may declare.
      references_correspondence: It may reference the correspondence it maps by.
      takes_value: Its script gives a value, written into every row, in place of source fields.
      melts: Its sources become rows, so no later action can read them as columns.
      destinations: How many destination fields its script must have; any number, or none, if `None`.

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
        """What the action runs with apart from its code, as a transform records it: an extension carrying a trained
        model or a lookup table returns its checksum or its own version, since those can change while its package's
        version does not. whyqd's own actions carry none.

        Returns:
          Its data's identity, or `None` where it has no data apart from its code.
        """
        return None
