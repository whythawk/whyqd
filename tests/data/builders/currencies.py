# SPDX-License-Identifier: BSD-3-Clause
"""Write the currency codes a field may state, from ISO 4217's list one as its maintenance agency, SIX, publishes it.

    python tests/data/builders/currencies.py <list-one.xml> [target]

The list is fetched by hand from SIX, since whyqd reaches no network:
https://www.six-group.com/dam/download/financial-information/data-center/iso-currrency/lists/list-one.xml Target defaults to whyqd/config/currencies.json and is never overwritten. Whyqd reads only
the file, so a field's currency depends on no library, and a new list is a change made on purpose. Every code in list
one is kept: currencies, funds, and the codes for precious metals and for no currency.
"""

import json
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LIST = Path(sys.argv[1]).resolve()
TARGET = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT / "whyqd" / "config" / "currencies.json"


def main() -> None:
    assert not TARGET.exists(), f"{TARGET} exists; fixtures are never overwritten"
    root = ElementTree.parse(LIST).getroot()
    codes = sorted({entry.text for entry in root.iter("Ccy") if entry.text})
    written = {
        "source": "ISO 4217, list one, as SIX publishes it",
        "published": root.attrib["Pblshd"],
        "codes": codes,
    }
    TARGET.write_text(json.dumps(written, indent=2) + "\n", encoding="utf-8")
    print(f"{len(codes)} codes, published {written['published']}, to {TARGET}")


if __name__ == "__main__":
    main()
