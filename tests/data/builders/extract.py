# SPDX-License-Identifier: BSD-3-Clause
"""Save an extract of a workbook's first sheet: every row, but only the columns named.

    python tests/data/builders/extract.py <source.xlsx> <target.xlsx> <column> ...

Each cell has the value and the number format that it has in the source, so that a date stored as text, or with its day
and month swapped, is the same in both. A column is named here with a space for any line break in its header, which the
extract preserves, or by its number, counted from 1, if its header is blank.

`tests/data/sample/thurrock` is four such extracts, of Thurrock Council's lists of business rates reliefs, without the
names and addresses of who is liable. Two are of the lists that the council dated 12 January and 23 May 2024, saved with
the columns `Property reference number`, `Relief type`, and `Relief start date`. Two are of lists without a date, named
for the day that each workbook was created, 21 October 2024 and 23 November 2025: columns 1, 2, and 3, which are the
parts of the reference, the relief's name (9 in the first, 8 in the second), and `Relief Start Date`.

`tests/data/sample/amber-valley/amber-valley-extract.xlsx` is the seven columns of `amber-valley-source.XLSX` that the
crosswalk in `amber-valley.TRANSFORM` reads, without the account holders: `Property address`, `Liablefrom`, `Emptyfrom`,
`Reference`, `Relief type`, `Exemption type`, and `Exemption date`.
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
    places = [int(column) - 1 if column.isdigit() else header.index(column) for column in columns]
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
