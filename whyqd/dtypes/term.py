# SPDX-License-Identifier: BSD-3-Clause
from enum import Enum, nonmember

from whyqd.dtypes.report import ConformanceFinding


class TermValue(str, Enum):
    """What destination data contain for a term of a term list: its `iri`, its `code`, or its `label`."""

    IRI = "iri"
    CODE = "code"
    LABEL = "label"


class TermChange(str, Enum):
    """How a term differs between two versions of its list. Each value is the code of a finding.

    - `term-deprecated`: the publisher has retired the term.
    - `term-removed`: the later version does not contain the term.
    - `term-relabelled`: the term has a different label.
    - `term-added`: the earlier version does not contain the term.
    """

    DEPRECATED = ConformanceFinding.TERM_DEPRECATED.value
    REMOVED = "term-removed"
    RELABELLED = "term-relabelled"
    ADDED = "term-added"


class SourceTermFinding(str, Enum):
    """Why a correspondence assigns a source term to no destination term. Each value is the code of a finding.

    - `term-unmapped`: no mapping has it as its subject.
    - `no-term-found`: it is mapped only to `sssom:NoTermFound`, so someone decided that it maps to nothing.
    - `term-several`: it is mapped to several objects, which only a list field can contain, each in its own item.
    """

    UNMAPPED = "term-unmapped"
    NO_TERM_FOUND = "no-term-found"
    SEVERAL = "term-several"


class TermMatch(str, Enum):
    """How closely a source term must match a correspondence's subject for whyqd to propose a mapping.

    whyqd tries each in this order, and each ignores more than the one before:

    - `exact`: the two are the same, as written.
    - `case`: the two are the same without regard to case, after Unicode's NFKC normalisation.
    - `punctuation`: the two have the same words, without regard to case, punctuation, or spacing.
    """

    EXACT = "exact"
    CASE = "case"
    PUNCTUATION = "punctuation"

    # What each ignores, as SEMAPV names it for SSSOM's `subject_preprocessing`
    PREPROCESSING = nonmember(
        {
            EXACT: [],
            CASE: ["semapv:CaseNormalization"],
            PUNCTUATION: ["semapv:CaseNormalization", "semapv:PunctuationElemination", "semapv:BlankNormalisation"],
        }
    )

    @property
    def preprocessing(self) -> list[str]:
        """The terms for what this match ignores, from the Semantic Mapping Vocabulary (SEMAPV)."""
        return list(self.PREPROCESSING[self.value])


class TermUnproposed(str, Enum):
    """Why whyqd proposes no mapping for a source term. Each value is the code of a finding.

    - `term-unmatched`: it matches no subject.
    - `term-mixed`: the subjects it matches most closely are mapped to different objects.
    """

    UNMATCHED = "term-unmatched"
    MIXED = "term-mixed"


class MappingUnderived(str, Enum):
    """Why whyqd derives no action from a mapping of a column correspondence. Each value is the code of a finding.

    - `mapping-unreviewed`: it was proposed by matching text, and you have not yet reviewed it.
    - `mapping-several`: its column is mapped to several fields, or its field from several columns.
    - `mapping-categorised`: its field has categories, so its terms are assigned with `CATEGORISE`.
    - `mapping-in-use`: an action already reads its column, or writes its field.
    """

    UNREVIEWED = "mapping-unreviewed"
    SEVERAL = "mapping-several"
    CATEGORISED = "mapping-categorised"
    IN_USE = "mapping-in-use"
