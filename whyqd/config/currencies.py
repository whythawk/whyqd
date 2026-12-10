# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import json
from pathlib import Path
from typing import ClassVar

from whyqd.config.settings import settings


class CurrencyCodes:
    """The currency codes a field may state, fixed in `currencies.json`, ISO 4217's list one as its maintenance agency
    publishes it, with the date it was published, so a field's currency depends on no library and no network."""

    SOURCE: ClassVar[Path] = Path(__file__).resolve().with_name("currencies.json")
    held: ClassVar[frozenset[str] | None] = None

    @classmethod
    def codes(cls) -> frozenset[str]:
        """Every code, read from `currencies.json` once."""
        if cls.held is None:
            cls.held = frozenset(json.loads(cls.SOURCE.read_text(encoding=settings.FILE_ENCODING))["codes"])
        return cls.held
