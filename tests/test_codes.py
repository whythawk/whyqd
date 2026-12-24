# SPDX-License-Identifier: BSD-3-Clause
"""Every code whyqd reports has a heading in the documentation's pages of codes, and every heading a code."""

import re
from pathlib import Path

from whyqd.dtypes.report import ConformanceFinding, InvalidReason, ReadingWarning
from whyqd.dtypes.term import MappingUnderived, SourceTermFinding, TermChange, TermUnproposed

ROOT = Path(__file__).parent.parent
PAGES = ROOT / "docs" / "codes"
GUIDE = ROOT / "whyqd" / "guide" / "wrangling-data" / "references" / "errors.md"
CODE = r"[a-z][a-z0-9]*(?:-[a-z0-9]+)+"
# A code ending a message, set as a finding's or a class's `CODE`, or passed to `CrosswalkDefinition.whole`'s `error`
WRITTEN = [
    re.compile(rf"\[whyqd:({CODE})\]"),
    re.compile(rf"\bcode\s*=\s*\"({CODE})\""),
    re.compile(rf"\b\w*CODE\w*\s*(?::[^=\n]+)?=\s*\"({CODE})\""),
    re.compile(rf"\berror\(\s*\"({CODE})\""),
]
# A message's code split over two literals, `"... [whyqd:"` and `"code]"`, joined
CONTINUED = re.compile(r"\"\s*\n\s*f?\"")
COMMENT = re.compile(r"^\s*#.*$", re.MULTILINE)
ENUMS = (
    ConformanceFinding,
    InvalidReason,
    ReadingWarning,
    MappingUnderived,
    SourceTermFinding,
    TermChange,
    TermUnproposed,
)
HEADING = re.compile(rf"^#+ `({CODE})`$", re.MULTILINE)


def reported() -> set[str]:
    codes = {member.value for enum in ENUMS for member in enum}
    for path in (ROOT / "whyqd").rglob("*.py"):
        text = CONTINUED.sub("", COMMENT.sub("", path.read_text(encoding="utf-8")))
        codes.update(code for pattern in WRITTEN for code in pattern.findall(text))
    return codes


def headings() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for path in sorted(PAGES.glob("*.md")):
        for code in HEADING.findall(path.read_text(encoding="utf-8")):
            found.setdefault(code, []).append(path.name)
    return found


def test_every_code_has_a_heading():
    assert sorted(reported() - set(headings())) == []


def test_every_heading_is_a_code():
    assert sorted(set(headings()) - reported()) == []


def test_each_code_has_one_heading():
    assert {code: pages for code, pages in headings().items() if len(pages) > 1} == {}


def test_every_code_the_guide_explains_has_a_heading():
    rows = re.findall(r"^\| (`[^|]+)\|", GUIDE.read_text(encoding="utf-8"), re.MULTILINE)
    named = {code for row in rows for code in re.findall(rf"`({CODE})`", row)}
    assert sorted(named - set(headings())) == []
