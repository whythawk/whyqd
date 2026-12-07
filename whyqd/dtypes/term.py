# SPDX-License-Identifier: BSD-3-Clause
from enum import Enum

from whyqd.dtypes.report import ConformanceFinding


class TermValue(str, Enum):
    """What a cell categorised from a term list holds: the term's IRI, its code, or its label."""

    IRI = "iri"
    CODE = "code"
    LABEL = "label"


class TermChange(str, Enum):
    """How a term differs from one version of its list to another, each the code of the finding that reports it."""

    DEPRECATED = ConformanceFinding.TERM_DEPRECATED.value
    REMOVED = "term-removed"
    RELABELLED = "term-relabelled"
    ADDED = "term-added"


class LabelGap(str, Enum):
    """How a source's label falls short of a correspondence, each the code of the finding that reports it: no mapping
    names it; it is mapped only to `sssom:NoTermFound`; or it is mapped to several objects, which no run can apply."""

    UNCOVERED = "label-uncovered"
    UNMAPPED = "label-unmapped"
    SEVERAL = "label-several"
