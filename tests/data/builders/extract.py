# SPDX-License-Identifier: BSD-3-Clause
"""Save an extract of a workbook's first sheet: every row, but only the columns named.

    python tests/data/builders/extract.py <source.xlsx> <target.xlsx> <column> ...

Each cell has the value and the number format that it has in the source, so that a date stored as text, or with its day
and month swapped, is the same in both. `tests/data/sample/thurrock` is two such extracts, of the lists of business
rates reliefs that Thurrock Council dated 12 January and 23 May 2024, without the names and addresses of who is
liable. Both were saved with the columns `Property reference number`, `Relief type`, and `Relief start date`. A column is
named here with a space for any line break in its header, which the extract preserves.
"""

import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from workbook import save


def extract(source: Path, target: Path, columns: list[str]) -> None:
    if target.exists():
        raise SystemExit(f"{target} exists. Remove it first.")
    sheet = load_workbook(source).worksheets[0]
    header = [" ".join(str(cell.value).split()) for cell in sheet[1]]
    places = [header.index(column) for column in columns]
    workbook = Workbook()
    workbook.active.title = sheet.title
    for row in sheet.iter_rows():
        for place, cell in enumerate((row[i] for i in places), start=1):
            copied = workbook.active.cell(row=row[0].row, column=place, value=cell.value)
            copied.number_format = cell.number_format
    target.parent.mkdir(parents=True, exist_ok=True)
    save(workbook, target)


if __name__ == "__main__":
    extract(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
