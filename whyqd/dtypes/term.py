# SPDX-License-Identifier: BSD-3-Clause
from enum import Enum


class TermValue(str, Enum):
    """What a cell categorised from a term list holds: the term's IRI, its code, or its label."""

    IRI = "iri"
    CODE = "code"
    LABEL = "label"
