# SPDX-License-Identifier: BSD-3-Clause
import string
from typing import ClassVar

import polars as pl

from whyqd.config.patterns import PythonPatterns
from whyqd.dtypes import Place


class AddressParser:
    """A table's rows and columns as another application names them, and as whyqd does.

    A row has two numbers: where the file holds it, counted from 1 as a spreadsheet or a text editor counts, and its
    row index, counted from 0 after the header, which a crosswalk action names. They differ by the header, the rows
    skipped, blank rows left out, and records over several rows, so one is found from the other by what was read, never
    by subtraction. A column has its letters, as a spreadsheet writes them, and its name.

    Rows and columns are asked for as a spreadsheet writes a range, both ends included, several joined by commas:
    `1:15,145:181`, or `A:C,F`.

    Examples:
      ```python
      from whyqd.sources.address import AddressParser

      address = AddressParser()
      address.letters(column=63)  # "BL"
      address.index(letters="BL")  # 63
      address.spans(text="1:15,20")  # [(1, 15), (20, 20)]
      ```
    """

    # A column's letters count in base 26, `A` as 1 and `Z` as 26, with no zero
    LETTERS: ClassVar[str] = string.ascii_uppercase
    # A row's place in the file: where it starts and where it ends, the same but for a record over several rows
    FIRST: ClassVar[str] = "first"
    LAST: ClassVar[str] = "last"
    RANGE: ClassVar[str] = ":"
    SEVERAL: ClassVar[str] = ","

    def __init__(self) -> None:
        self.patterns = PythonPatterns()

    def letters(self, *, column: int) -> str:
        """A column's letters, from its index, counted from 0: 0 is `A`, 26 `AA`."""
        letters, column = "", column + 1
        while column:
            column, remainder = divmod(column - 1, len(self.LETTERS))
            letters = self.LETTERS[remainder] + letters
        return letters

    def index(self, *, letters: str) -> int:
        """A column's index, counted from 0, from its letters: `A` is 0, `AA` 26."""
        index = 0
        for letter in letters:
            index = index * len(self.LETTERS) + self.LETTERS.index(letter) + 1
        return index - 1

    def spans(self, *, text: str) -> list[tuple[int, int]]:
        """Each range of rows `text` names, as its first and last.

        Raises:
          ValueError: For anything but whole numbers and ranges of them, or a range that runs backwards.
        """
        spans = [self.ends(part=part) for part in text.split(self.SEVERAL)]
        if any(not (first.isdecimal() and last.isdecimal()) or int(first) > int(last) for first, last in spans):
            raise ValueError(
                (
                    f"`{text}` does not specify rows. Write a row or a range, several joined by commas, as `5:8,12`. "
                    "[whyqd:rows-form]"
                )
            )
        return [(int(first), int(last)) for first, last in spans]

    def ends(self, *, part: str) -> tuple[str, str]:
        """A range's two ends as written, the same for one alone."""
        first, ranged, last = part.strip().partition(self.RANGE)
        return first.strip(), (last if ranged else first).strip()

    def row_index(self, *, rows: str, places: pl.DataFrame, place: Place) -> list[int]:
        """The row indexes of the rows `rows` names as the file numbers them, in the order named, each once. A range
        passes over the blank rows the dialect leaves out.

        Parameters:
          rows: The rows, as `5:8,12`.
          places: Where the file holds each row of the table, in order.
          place: What the file's rows count, for the error.

        Raises:
          ValueError: For a row the table does not hold, or a range reaching past it.
        """
        keyed = places.with_row_index("index")
        found = []
        for first, last in self.spans(text=rows):
            held = keyed.filter((pl.col(self.LAST) >= first) & (pl.col(self.FIRST) <= last))
            if held.is_empty() or first < places[self.FIRST].min() or last > places[self.LAST].max():
                raise ValueError(self.absent(asked=(first, last), places=places, place=place))
            found += held["index"].to_list()
        return list(dict.fromkeys(found))

    def checked(self, *, index: str, height: int) -> list[int]:
        """The row indexes `index` names, in the order named, each once.

        Raises:
          ValueError: For an index past the table's last.
        """
        spans = self.spans(text=index)
        if any(last >= height for _, last in spans):
            holds = f"Its indexes are 0:{height - 1}" if height else "It has no rows"
            raise ValueError(f"`{index}` specifies a row index the table does not have. {holds}. [whyqd:rows-absent]")
        return list(dict.fromkeys(key for first, last in spans for key in range(first, last + 1)))

    def absent(self, *, asked: tuple[int, int], places: pl.DataFrame, place: Place) -> str:
        """The error for rows the table does not hold, with those it does."""
        first, last = asked
        named = f"{place} {first}" if first == last else f"{place}s {first}:{last}"
        if places.is_empty():
            return f"The table has no {named}, as it has no rows. [whyqd:rows-absent]"
        holds = f"{places[self.FIRST].min()}:{places[self.LAST].max()}"
        return (
            f"The table does not contain all of {named}: it contains {place}s {holds}, after any header. Specify "
            "rows within them. [whyqd:rows-absent]"
        )

    def columns(self, *, letters: str, names: list[str]) -> list[str]:
        """The columns `letters` names, in the order named, each once.

        Parameters:
          letters: Columns by their letters, in either case, as `A:C,F`.
          names: The table's columns, in order.

        Raises:
          ValueError: For anything but letters and ranges of them, a range that runs backwards, or a column the table
            does not have.
        """
        found = []
        for part in letters.split(self.SEVERAL):
            ends = [end.upper() for end in self.ends(part=part)]
            if not all(self.patterns.COLUMN_LETTERS.fullmatch(end) for end in ends):
                raise ValueError(self.unlettered(letters=letters))
            first, last = (self.index(letters=end) for end in ends)
            if first > last:
                raise ValueError(self.unlettered(letters=letters))
            if last >= len(names):
                has = f"Its columns are A:{self.letters(column=len(names) - 1)}" if names else "It has no columns"
                raise ValueError(f"The table has no column {ends[1]}. {has}. [whyqd:columns-absent]")
            found += names[first : last + 1]
        return list(dict.fromkeys(found))

    def unlettered(self, *, letters: str) -> str:
        """The error for text that does not name columns by their letters."""
        return (
            f"`{letters}` does not specify columns. Write a column's letters or a range, several joined by "
            "commas, as `A:C,F`. [whyqd:columns-form]"
        )
