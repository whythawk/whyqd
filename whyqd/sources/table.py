# SPDX-License-Identifier: BSD-3-Clause
from typing import ClassVar
import warnings

import polars as pl

from whyqd.dtypes import Place
from whyqd.models import DialectModel
from whyqd.sources.address import AddressParser
from whyqd.sources.grid import GridParser, ReadError
from whyqd.sources.row_key import RowKeyParser


class TableParser:
    """The grid as a table: the rows below the header, each column named once, each row keyed.

    In order: the rows before the header are skipped (`skipRows`); records over several rows are joined
    (`rowsPerRecord`); each cell is trimmed (`trim`), one left empty becoming empty; the header rows
    (`headerRowCount`) name the columns and leave the table; the row key is added. Nothing is inferred from the data:
    every setting is the dialect's, with its defaults. Frames beside the grid, such as each cell's type, take the same
    rows, so a column can be profiled as its cells read.
    """

    # Polars' string method for each end the dialect's `trim` names
    TRIM: ClassVar[dict[bool | str, str]] = {
        True: "strip_chars",
        "start": "strip_chars_start",
        "end": "strip_chars_end",
    }
    # What `trim` strips: every character Python's `str.isspace` takes, which Polars' own default does not (U+001C to
    # U+001F)
    WHITESPACE: ClassVar[str] = "".join(
        map(chr, (0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x1C, 0x1D, 0x1E, 0x1F, 0x20, 0x85, 0xA0, 0x1680))
    ) + "".join(map(chr, (*range(0x2000, 0x200B), 0x2028, 0x2029, 0x202F, 0x205F, 0x3000)))
    # A header's column with no name, and a named column the file leaves empty, each by its position from 0
    UNNAMED: ClassVar[str] = "Unnamed: {}"
    EMPTY: ClassVar[str] = "empty_{}"

    def __init__(self) -> None:
        self.address = AddressParser()
        self.grids = GridParser()
        self.row_key = RowKeyParser()

    def table(
        self,
        *,
        grid: pl.DataFrame,
        lines: list[int],
        dialect: DialectModel,
        source: str,
        place: Place,
        names: list[str] | None = None,
        beside: list[pl.DataFrame] | None = None,
    ) -> tuple[pl.DataFrame, list[pl.DataFrame], pl.DataFrame]:
        """The table a grid reads as under its dialect, its first column the row key, the frames beside it, and where
        the file holds each of its rows.

        Parameters:
          grid: Each cell's text, null where empty, as a reader gives it.
          lines: Where in the file each grid row starts, counted from 1, for messages.
          dialect: How the grid reads as a table.
          source: The file's name, for messages.
          place: What `lines` counts, as the wrangler would look for it: a text file's `line`, a sheet's `row`.
          names: One name per column, in place of the header row's; required for a header over several rows. Names past
            the grid's last column are columns the file leaves empty, which the grid trims: each is added, empty, so
            every file of a format with fixed fields reads to one shape. Columns past the last name are named by
            position, with a warning, so no cell is lost and none moves.
          beside: Frames in the grid's shape, such as each cell's type.

        Returns:
          The table: row `0` is the first row after the header; each column's name is its only name. A grid with no
          cells gives a table of no columns and no rows. Then each frame beside it, its rows and names the table's,
          without the row key, and its cells untrimmed. Then each row's place in the file, its `AddressParser.FIRST`
          and `LAST`, counted as `lines` are.

        Raises:
          ValueError: For a declaration the file does not fit, or one that is incomplete.
        """
        beside = beside or []
        if grid.width == 0:
            empty = pl.DataFrame({self.row_key.ROW: []}, schema={self.row_key.ROW: pl.UInt32})
            return empty, [pl.DataFrame()] * len(beside), self.places(lines=[])
        places = self.places(lines=lines).slice(dialect.skipRows)
        frames, lines = [f.slice(dialect.skipRows) for f in [grid, *beside]], lines[dialect.skipRows :]
        if dialect.rowsPerRecord:
            self.fit(grid=frames[0], lines=lines, fields=dialect.rowsPerRecord, source=source, place=place)
            frames = [self.join(grid=f, fields=dialect.rowsPerRecord) for f in frames]
            span = len(dialect.rowsPerRecord)
            last = places[self.address.LAST].gather_every(span, offset=span - 1)
            places = places.gather_every(span).with_columns(last)
        if side := self.TRIM.get(dialect.trim):
            stripped = [getattr(pl.col(c).str, side)(self.WHITESPACE) for c in frames[0].columns]
            frames[0] = frames[0].with_columns(
                pl.when(s == "").then(None).otherwise(s).alias(c)
                for s, c in zip(stripped, frames[0].columns, strict=True)
            )
        header = frames[0].head(dialect.headerRowCount)
        frames, places = [f.slice(dialect.headerRowCount) for f in frames], places.slice(dialect.headerRowCount)
        if header.height < dialect.headerRowCount:
            raise ReadError(
                (
                    f"`{source}` has no rows after `skipRows` {dialect.skipRows} and `headerRowCount` "
                    f"{dialect.headerRowCount}. Specify the row on which the header starts. [whyqd:header-past-end]"
                ),
                setting="skipRows",
            )
        if dialect.skipBlankRows:
            kept = ~frames[0].select(pl.all_horizontal(pl.all().is_null())).to_series()
            frames, places = [f.filter(kept) for f in frames], places.filter(kept)
        columns = self.names(header=header, names=names, dialect=dialect, source=source)
        empty = [pl.lit(None, dtype=pl.String).alias(self.EMPTY.format(i)) for i in range(header.width, len(columns))]
        frames = [f.with_columns(empty) for f in frames]
        for frame in frames:
            frame.columns = columns
        grid, *beside = frames
        return grid.with_row_index(self.row_key.ROW), beside, places

    def places(self, *, lines: list[int]) -> pl.DataFrame:
        """Where in the file each grid row starts, and the last line or row before the next starts; the last row's
        start stands for its end, which the grid does not say."""
        ends = [*(line - 1 for line in lines[1:]), *lines[-1:]]
        return pl.DataFrame(
            {self.address.FIRST: lines, self.address.LAST: ends},
            schema={self.address.FIRST: pl.Int64, self.address.LAST: pl.Int64},
        )

    def names(self, *, header: pl.DataFrame, names: list[str] | None, dialect: DialectModel, source: str) -> list[str]:
        """Each column's name: from `names` where given, a short list's rest named by position with a warning; else
        from a header of one row, a column it leaves unnamed by position; else, with no header row, by position. Any
        named like a part of the row key is renamed.

        Raises:
          ValueError: For a header over several rows with no `names`.
        """
        width = header.width
        if names is not None:
            if len(names) < width:
                warnings.warn(
                    (
                        f"`names` has {len(names)} names for the {width} columns of `{source}`, so the rest are named by "
                        "position. Check the list, and specify one for each column, in order. [whyqd:names-short]"
                    ),
                    UserWarning,
                    stacklevel=2,
                )
                names = [*names, *(self.UNNAMED.format(i) for i in range(len(names), width))]
        elif dialect.headerRowCount > 1:
            raise ValueError(
                (
                    f"`{source}` has `headerRowCount` {dialect.headerRowCount}, so specify its names in `names`, one for "
                    f"each of its {width} columns, in order. [whyqd:header-names]"
                )
            )
        elif dialect.headerRowCount == 0:
            names = [self.grids.COLUMN.format(i) for i in range(width)]
        else:
            names = [self.UNNAMED.format(i) if n is None else n for i, n in enumerate(header.row(0))]
        return self.row_key.deconflict(columns=names)

    def fit(self, *, grid: pl.DataFrame, lines: list[int], fields: list[int], source: str, place: Place) -> None:
        """Whether a grid's rows fit their records.

        Raises:
          ValueError: Naming the line where a row holds values past its fields, or where the file ends inside a record,
            since every record after it would be misread.
        """
        span, width = len(fields), grid.width
        for i in range(grid.height):
            n = fields[i % span]
            if n < width and any(v is not None for v in grid.row(i)[n:]):
                raise ReadError(
                    (
                        f"`rowsPerRecord` {fields} specifies {n} field{'s' if n != 1 else ''} on {place} {lines[i]} of `"
                        f"{source}`, but it contains more. Check the file there: a record may have lost a row. "
                        "[whyqd:record-overflow]"
                    ),
                    setting="rowsPerRecord",
                )
        if grid.height % span:
            last = grid.height - grid.height % span
            raise ReadError(
                (
                    f"`rowsPerRecord` {fields} specifies {span} rows for each record, but the last in `{source}`, from "
                    f"{place} {lines[last]}, has {grid.height - last}. Check the file's end, or correct `rowsPerRecord`. "
                    "[whyqd:record-short]"
                ),
                setting="rowsPerRecord",
            )

    def join(self, *, grid: pl.DataFrame, fields: list[int]) -> pl.DataFrame:
        """Each record's rows joined into one: the first `fields[0]` cells of its first row, then the first
        `fields[1]` of its next, and on."""
        span, width = len(fields), grid.width
        parts = []
        for j, n in enumerate(fields):
            part = grid.gather_every(span, offset=j).select(pl.nth(range(min(n, width))))
            for k in range(part.width, n):
                part = part.with_columns(pl.lit(None, dtype=pl.String).alias(self.grids.COLUMN.format(k)))
            parts.append(part.rename(lambda c, j=j: f"{j}:{c}"))
        return pl.concat(parts, how="horizontal")
