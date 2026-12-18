# SPDX-License-Identifier: BSD-3-Clause
from enum import Enum


class ActionKind(str, Enum):
    """What an action works on.

    - `schema`: fields, such as `RENAME`.
    - `morph`: the table's rows or columns, such as `DELETE_ROWS` or `SEPARATE`.
    - `category`: a field's terms or headings, such as `CATEGORISE`.
    """

    SCHEMA = "schema"
    MORPH = "morph"
    CATEGORY = "category"


class MorphTerm(str, Enum):
    """What the script of an action of kind `morph` may contain.

    - `fields`: source fields.
    - `rows`: row indexes.
    - `source`: a source term. None of whyqd's own actions uses it.
    """

    FIELDS = "fields"
    ROWS = "rows"
    SOURCE = "source"


class TextOutput(str, Enum):
    """How many columns of new text an action produces, and so how many policies it may have.

    - `none`: none, so it has no policy.
    - `one`: one, with one policy, as for `NEW` and `UNITE`.
    - `per-field`: one for each destination field, each with its own policy, as for `SEPARATE`.
    """

    NONE = "none"
    ONE = "one"
    PER_FIELD = "per-field"
