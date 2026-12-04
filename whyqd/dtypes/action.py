# SPDX-License-Identifier: BSD-3-Clause
from enum import Enum


class ActionKind(str, Enum):
    """What an action works on, so which parser reads its script: fields, the rows of the table, or a field's
    categories."""

    SCHEMA = "schema"
    MORPH = "morph"
    CATEGORY = "category"


class TextOutput(str, Enum):
    """How many columns of text an action builds, so how many policies its step may declare to read them."""

    NONE = "none"
    ONE = "one"
    PER_FIELD = "per-field"
