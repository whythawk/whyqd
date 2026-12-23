# SPDX-License-Identifier: BSD-3-Clause
from pathlib import Path
from typing import ClassVar
import warnings

import polars as pl

from whyqd.config.patterns import PythonPatterns
from whyqd.config.settings import settings
from whyqd.dtypes import CellType, EncodingMethod, FindingKind, MimeType, Place, SettingSource
from whyqd.models import DialectModel, FindingModel, ProposalModel, ReportModel, SettingModel
from whyqd.reading.swapped import SwappedDateParser
from whyqd.sources.number_format import NumberFormatParser
from whyqd.sources.profile import ProfileParser
from whyqd.sources.reader import Reader
from whyqd.sources.table import TableParser


class DiagnosisParser:
    """How a file was read, and what was found there, for the wrangler to review before going on.

    It changes nothing. An error is a file that could not be opened as written, or that lost something in opening; a
    warning is something to check with the publisher, such as dates that look swapped; a fact is something the file
    contains, with no claim of what it means, which the crosswalk may act on. Each finding's `code` is the one an error
    or warning for the same thing has, and every number counts as the wrangler would look for it.
    """

    # The dialect's settings the table reads, whatever the file's format
    TRIM: ClassVar[str] = "trim"
    TABLE: ClassVar[tuple[str, ...]] = ("skipRows", "headerRowCount", "skipBlankRows", TRIM, "rowsPerRecord")
    # Those a read can settle from the file where they are not declared
    SETTLED: ClassVar[tuple[str, ...]] = ("encoding", "encodingMethod", "cells", "sheet")
    # How many columns of padded names, each at one width, make a fixed-width export rather than a stray space
    PADDED: ClassVar[int] = 2
    # A column's cells by their number format: each cell's code and text
    CODE: ClassVar[str] = "code"
    TEXT: ClassVar[str] = "text"

    def __init__(self) -> None:
        self.tables = TableParser()
        self.patterns = PythonPatterns()
        self.number_formats = NumberFormatParser()
        self.swapped = SwappedDateParser()

    def report(
        self,
        *,
        source: Path,
        mime: MimeType,
        reader: Reader,
        given: DialectModel,
        sheet: str | None = None,
        hidden: bool = False,
        propose: bool = False,
    ) -> ReportModel:
        """The report on a file, or one sheet of a workbook.

        Parameters:
          source: The file.
          mime: Its format.
          reader: The reader of its format.
          given: The dialect as the wrangler declared it.
          sheet: The sheet to read, where the wrangler did not name it.
          hidden: Whether the workbook's publisher hid the sheet.
          propose: Also propose settings that would read past an error. Never applied.
        """
        dialect = given.model_copy(update={"sheet": sheet}) if sheet else given
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                grid, types, lines, read = reader.grid(source=source, mime=mime, dialect=dialect)
            except ValueError as e:
                report = self.failed(source=source, mime=mime, reader=reader, error=e, sheet=dialect.sheet)
                return (
                    self.propose(report=report, source=source, mime=mime, reader=reader, dialect=dialect)
                    if propose
                    else report
                )
        findings = [f for w in caught if (f := self.finding(error=w.message)) is not None]
        for w in caught:
            if not self.patterns.MESSAGE.match(str(w.message)):
                warnings.warn_explicit(w.message, w.category, w.filename, w.lineno)
        corrections = []
        try:
            table, (kinds,), places = self.tables.table(
                grid=grid, lines=lines, dialect=read, source=source.name, place=reader.PLACE, beside=[types]
            )
            for found, proposal in self.swapped_dates(
                table=table, types=kinds, places=places, place=reader.PLACE, lettered=not read.rowsPerRecord
            ):
                findings.append(found)
                corrections += [proposal] if proposal else []
        except ValueError as e:
            findings.append(self.finding(error=e))
        widths = self.widths(grid=grid)
        findings += self.facts(
            source=source,
            mime=mime,
            reader=reader,
            sheet=read.sheet,
            grid=grid,
            types=types,
            lines=lines,
            widths=widths,
            hidden=hidden,
        )
        report = ReportModel(
            path=str(source),
            mime=mime,
            sheet=read.sheet,
            place=reader.PLACE,
            settings=self.settings(given=given, read=read, names=(*reader.DIALECT, *self.TABLE)),
            height=grid.height,
            width=grid.width,
            rowWidths=dict(sorted(widths.value_counts().iter_rows())),
            findings=findings,
            preview=self.preview(grid=grid, lines=lines, place=reader.PLACE),
        )
        if propose:
            report = self.propose(
                report=report,
                source=source,
                mime=mime,
                reader=reader,
                dialect=dialect,
                widths=widths,
                grid=grid,
                types=types,
            )
            report.proposals += corrections
        return report

    def swapped_dates(
        self, *, table: pl.DataFrame, types: pl.DataFrame, places: pl.DataFrame, place: Place, lettered: bool
    ) -> list[tuple[FindingModel, ProposalModel | None]]:
        """A warning for each column whose stored dates look swapped, with the policy that corrects it.

        Parameters:
          table: The file's table.
          types: Each cell's stored type, in the table's shape.
          places: Where each row of the table is in the file.
          place: What those count.
          lettered: Whether each column of the table is the file's own, and so has its letter.
        """
        found = []
        for index, name in enumerate(types.columns):
            swapped = self.swapped.find(cells=table[name], types=types[name])
            if swapped is None:
                continue
            row = places[self.tables.address.FIRST][swapped.first]
            where = f"Column {self.tables.address.letters(column=index)}, `{name}`" if lettered else f"Column `{name}`"
            warning = FindingModel(
                code=self.swapped.CODE,
                kind=FindingKind.WARNING,
                message=f"{where}: {self.swapped.says(swapped)}, first at {place} {row}: {self.swapped.ADVICE}.",
                rows=[row],
                columns=[index] if lettered else [],
                field=name,
                count=swapped.stored,
            )
            found.append((warning, self.swapped.propose(field=name, cells=table[name], types=types[name])))
        return found

    def propose(
        self,
        *,
        report: ReportModel,
        source: Path,
        mime: MimeType,
        reader: Reader,
        dialect: DialectModel,
        widths: pl.Series | None = None,
        grid: pl.DataFrame | None = None,
        types: pl.DataFrame | None = None,
    ) -> ReportModel:
        """A report with the settings that would read past the file's errors added, and `trim` for a fixed-width
        export. Without the extra one needs, a finding says so, in place of that proposal."""
        errors = report.findings
        proposals = reader.proposals(source=source, mime=mime, dialect=dialect, errors=errors)
        try:
            if encoding := reader.encoding_proposal(source=source, dialect=dialect, errors=errors):
                proposals.append(encoding)
        except ImportError as e:
            message = self.patterns.MESSAGE.match(str(e))
            report.findings.append(self.fact(code=message.group(2), message=message.group(1)))
        if widths is not None and (records := self.records(widths=widths, dialect=dialect)):
            proposals.append(records)
        if grid is not None and (trimmed := self.padding(grid=grid, types=types, dialect=dialect)):
            proposals.append(trimmed)
        report.proposals = proposals
        return report

    def padding(self, *, grid: pl.DataFrame, types: pl.DataFrame, dialect: DialectModel) -> ProposalModel | None:
        """`trim`, where a fixed-width export was split into a workbook: in at least `PADDED` columns the name is
        padded, and every text cell of each such column has one width. A stray space in a name or two is not that.
        Declaring it renames each column to its trimmed name, so a crosswalk naming them padded keeps it unset."""
        if dialect.trim or grid.height <= dialect.skipRows:
            return None
        padded = []
        for column, name in zip(grid.columns, grid.row(dialect.skipRows), strict=True):
            if not isinstance(name, str) or name == name.strip():
                continue
            text = grid[column].filter(types[column] == CellType.STRING.value).drop_nulls()
            if text.str.len_chars().n_unique() != 1:
                return None
            padded.append(name.strip())
        if len(padded) < self.PADDED:
            return None
        return ProposalModel(
            setting=self.TRIM,
            value=True,
            evidence=(
                f"{len(padded)} columns have every text cell at one width, with each name padded to it, as a "
                f"fixed-width export writes them: `{padded[0]}` among them."
            ),
        )

    def records(self, *, widths: pl.Series, dialect: DialectModel) -> ProposalModel | None:
        """`rowsPerRecord`, where rows alternate through the whole file, past any declared `skipRows`: every first row
        of a pair reaches past every second, and every second holds something somewhere. Anything less is left silent:
        a record over more rows, or a mix, is for the wrangler to read and declare."""
        if dialect.rowsPerRecord:
            return None
        reaches = widths.to_list()[dialect.skipRows :]
        first, second = reaches[::2], reaches[1::2]
        if len(reaches) < 4 or len(first) != len(second) or min(first) <= max(second) or max(second) == 0:
            return None
        fields = [max(first), max(second)]
        return ProposalModel(
            setting="rowsPerRecord",
            value=fields,
            evidence=(
                f"All {len(reaches)} rows alternate: one of up to {fields[0]} cells, then one of up to {fields[1]}, "
                "and every first is longer than every second."
            ),
        )

    def failed(
        self, *, source: Path, mime: MimeType, reader: Reader, error: ValueError, sheet: str | None = None
    ) -> ReportModel:
        """The report on a file that could not be read: what failed and where, since no grid exists."""
        return ReportModel(
            path=str(source), mime=mime, sheet=sheet, place=reader.PLACE, findings=[self.finding(error=error)]
        )

    def finding(self, *, error: ValueError | Warning) -> FindingModel | None:
        """An error or warning as a finding, with the setting that addresses it where it names one. A message with no
        code is whyqd's own, not the file's: `None` for a warning, and an error is raised again, so a bug in the code
        is not reported as one in the file.
        """
        message = self.patterns.MESSAGE.match(str(error))
        if message is None:
            if isinstance(error, Warning):
                return None
            raise error
        return FindingModel(
            code=message.group(2),
            kind=FindingKind.ERROR,
            message=message.group(1),
            rows=getattr(error, "rows", []),
            setting=getattr(error, "setting", None),
        )

    def settings(self, *, given: DialectModel, read: DialectModel, names: tuple[str, ...]) -> list[SettingModel]:
        """Each setting the read used, and where its value came from. A byte-order mark overrides a declared encoding,
        so an encoding is declared only where the method that determined it says so."""
        models = []
        for name in names:
            declared = name in given.model_fields_set
            if name == "encoding":
                declared = read.encodingMethod == EncodingMethod.DECLARED
            if declared:
                source = SettingSource.DECLARED
            elif name in self.SETTLED and getattr(read, name) is not None:
                source = SettingSource.FILE
            else:
                source = SettingSource.DEFAULT
            models.append(SettingModel(name=name, value=getattr(read, name), source=source))
        return models

    def widths(self, *, grid: pl.DataFrame) -> pl.Series:
        """How far each of the grid's rows reaches: its last filled cell, counted from 1, so `0` is a blank row."""
        if grid.width == 0:
            return pl.Series("width", [], dtype=pl.Int64)
        reach = [pl.when(pl.col(c).is_not_null()).then(i + 1).otherwise(0) for i, c in enumerate(grid.columns)]
        return grid.select(pl.max_horizontal(reach).cast(pl.Int64).alias("width")).to_series()

    def facts(
        self,
        *,
        source: Path,
        mime: MimeType,
        reader: Reader,
        sheet: str | None,
        grid: pl.DataFrame,
        types: pl.DataFrame,
        lines: list[int],
        widths: pl.Series,
        hidden: bool,
    ) -> list[FindingModel]:
        """What the file holds: its blank rows and columns from the grid, what only its reader can show, and where a
        workbook's formats make Excel show other than whyqd reads."""
        findings = []
        blank = [lines[i] for i in widths.eq(0).arg_true().to_list()]
        if blank:
            place = reader.PLACE.capitalize()
            findings.append(
                self.fact(
                    code="blank-rows",
                    message=f"{place}{'s' if len(blank) > 1 else ''} {FindingModel.listed(blank)} {self.are(blank)} blank.",
                    rows=blank[: settings.REPORT_PLACES],
                )
            )
        empty = [i for i, c in enumerate(grid.columns) if grid.height and grid[c].null_count() == grid.height]
        lettered = [self.tables.address.letters(column=i) for i in empty]
        if empty:
            findings.append(
                self.fact(
                    code="blank-columns",
                    message=f"Column{'s' if len(empty) > 1 else ''} {FindingModel.listed(lettered)} {self.are(empty)} "
                    "blank.",
                    columns=empty[: settings.REPORT_PLACES],
                )
            )
        if hidden:
            findings.append(
                self.fact(
                    code="hidden-sheet",
                    message=f"Sheet `{sheet}` is hidden by its publisher, and opened like any other.",
                )
            )
        cells = reader.facts(source=source, sheet=sheet, types=types)
        if merged := cells["merged"]:
            findings.append(
                self.fact(
                    code="merged-range",
                    message=(
                        f"Cells {FindingModel.listed(merged)} are merged; the first of each contains its value, and the rest "
                        "are empty."
                    ),
                    cells=merged[: settings.REPORT_PLACES],
                )
            )
        if errors := cells["errors"]:
            findings.append(
                self.fact(
                    code="error-cells",
                    message=f"Cell{'s' if len(errors) > 1 else ''} {FindingModel.listed(errors)} {self.are(errors)} error "
                    "cells, each opened as its code.",
                    cells=errors[: settings.REPORT_PLACES],
                )
            )
        return findings + self.shown(source=source, mime=mime, reader=reader, sheet=sheet, grid=grid, types=types)

    def shown(
        self,
        *,
        source: Path,
        mime: MimeType,
        reader: Reader,
        sheet: str | None,
        grid: pl.DataFrame,
        types: pl.DataFrame,
    ) -> list[FindingModel]:
        """Each column whose number format makes Excel show its cells other than whyqd reads them, one fact a code,
        with the first cell as whyqd read it. Only stored numbers and dates have a format that counts."""
        codes = reader.formats(source=source, mime=mime, sheet=sheet, height=grid.height, width=grid.width)
        if codes is None:
            return []
        found = []
        for index, column in enumerate(grid.columns):
            cells = pl.DataFrame({self.CODE: codes[column], self.TEXT: grid[column]}).filter(
                types[column].is_in(ProfileParser.FORMATTED)
            )
            for code, texts in cells.group_by(self.CODE, maintain_order=True).agg(pl.col(self.TEXT)).iter_rows():
                if code is None or (says := self.number_formats.differs(code, texts)) is None:
                    continue
                found.append(
                    self.fact(
                        code="shown-differs",
                        message=f"Column {self.tables.address.letters(column=index)}: under `{code}`, {len(texts)} "
                        f"cell{'s' if len(texts) != 1 else ''}, first `{texts[0]}`. {says}",
                        columns=[index],
                    )
                )
        return found

    def fact(self, *, code: str, message: str, **where) -> FindingModel:
        """A fact, with where in the file it is: its `rows`, `columns`, or `cells`."""
        return FindingModel(code=code, kind=FindingKind.FACT, message=message, **where)

    def are(self, items: list) -> str:
        """The verb for so many items: `is` for one, `are` for more."""
        return "are" if len(items) > 1 else "is"

    def preview(self, *, grid: pl.DataFrame, lines: list[int], place: Place) -> str:
        """A short text of the grid as read, from its top and its end, each row numbered as the wrangler would look for
        it, so the rows above a header can be seen, which leave the table. A row's trailing empty cells are left out, a
        line break in a cell shows as `\\n`, and each cell and line is cut to the length a report shows."""
        head, tail = settings.REPORT_PREVIEW_HEAD, settings.REPORT_PREVIEW_TAIL
        shown = (
            list(range(grid.height))
            if grid.height <= head + tail
            else [*range(head), *range(grid.height - tail, grid.height)]
        )
        text = []
        for previous, i in zip([-1, *shown], shown, strict=False):
            if i - previous > 1:
                text.append(f"... {i - previous - 1} {place}s not shown ...")
            row = list(grid.row(i))
            while row and row[-1] is None:
                row.pop()
            cells = " | ".join(self.shortened(value=c, width=settings.REPORT_CELL_WIDTH) for c in row)
            text.append(self.shortened(value=f"{place} {lines[i]}: {cells}", width=settings.REPORT_LINE_WIDTH))
        return "\n".join(text)

    def shortened(self, *, value: str | None, width: int) -> str:
        """A cell or line on one line, its breaks shown as `\\r` and `\\n`, cut to `width` with `…` where longer."""
        value = (value or "").replace("\r", "\\r").replace("\n", "\\n")
        return value if len(value) <= width else f"{value[: width - 1]}…"
