# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import json
from pathlib import Path
from typing import ClassVar

from whyqd.config.settings import settings


class NameTables:
    """The month, weekday, and day-period names whyqd reads, per language, fixed in `names.json`, an extract of Unicode's
    [CLDR](https://cldr.unicode.org/), so a date depends on no library's version and no machine's locale."""

    SOURCE: ClassVar[Path] = Path(__file__).resolve().with_name("names.json")
    MONTHS: ClassVar[str] = "months"
    held: ClassVar[dict | None] = None

    @classmethod
    def languages(cls) -> dict:
        """Every language's names, by tag, read from `names.json` once."""
        if cls.held is None:
            cls.held = json.loads(cls.SOURCE.read_text(encoding=settings.FILE_ENCODING))["languages"]
        return cls.held

    @classmethod
    def language(cls, tag: str) -> dict | None:
        """A language's names, by its tag (`de`, `pt`), or `None` where whyqd holds none."""
        return cls.languages().get(tag)
