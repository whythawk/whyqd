# SPDX-License-Identifier: BSD-3-Clause
from enum import Enum, nonmember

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


class SourceTermFinding(str, Enum):
    """How a source's term falls short of a correspondence, each the code of the finding that reports it: no mapping
    names it; it is mapped only to `sssom:NoTermFound`; or it is mapped to several objects, which no run can apply."""

    UNMAPPED = "term-unmapped"
    NO_TERM_FOUND = "no-term-found"
    SEVERAL = "term-several"


class TermMatch(str, Enum):
    """How far a source term is normalised before it is matched against a correspondence's subjects, each level doing
    what the one before does and more, in the order a proposal tries them: as written; in Unicode's NFKC, case-folded;
    and as its words, letters and digits, joined by one blank, so punctuation and runs of blanks part words alike."""

    EXACT = "exact"
    CASE = "case"
    PUNCTUATION = "punctuation"

    # Each level's steps, as SEMAPV names them for SSSOM's `subject_preprocessing`
    PREPROCESSING = nonmember(
        {
            EXACT: [],
            CASE: ["semapv:CaseNormalization"],
            PUNCTUATION: ["semapv:CaseNormalization", "semapv:PunctuationElemination", "semapv:BlankNormalisation"],
        }
    )

    @property
    def preprocessing(self) -> list[str]:
        """The SEMAPV terms for the steps this level takes."""
        return list(self.PREPROCESSING[self.value])


class TermUnproposed(str, Enum):
    """Why a proposal gives a source's term no mapping, each the code of the finding that reports it: no subject
    matches it at any level tried; or the subjects matching it at the first level that matches are mapped to
    different objects, so the evidence is mixed."""

    UNMATCHED = "term-unmatched"
    MIXED = "term-mixed"
