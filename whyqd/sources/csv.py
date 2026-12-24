# SPDX-License-Identifier: BSD-3-Clause
from itertools import islice
from pathlib import Path
from typing import ClassVar
import csv
import warnings

import polars as pl

from whyqd.config.patterns import PythonPatterns
from whyqd.config.settings import settings
from whyqd.dtypes import EncodingMethod, MimeType, Place
from whyqd.models import DialectModel, FindingModel, ProposalModel
from whyqd.sources.encoding import EncodingParser
from whyqd.sources.grid import GridParser, ReadError
from whyqd.sources.reader import Reader


class CsvParser(Reader):
    """A CSV file as the grid: each cell's text as written, in rows as read, by the dialect and nothing else.

    Every line end (`\\r\\n`, `\\n`, `\\r`) ends a row, and a quoted cell keeps its line breaks. The grid is as wide
    as its widest row, a shorter row's missing cells empty; trailing empty rows and columns are trimmed. An empty cell is
    null; any other text, whitespace included, is kept.

    Python's `csv` parses, not Polars' reader, which fixes a table's width from its first row and has no escape for a
    quote, so it cannot read every file as written.
    """

    PLACE: ClassVar[Place] = Place.LINE
    DIALECT: ClassVar[tuple[str, ...]] = ("encoding", "encodingMethod", "delimiter", "quoteChar", "doubleQuote")
    QUOTE_CODE: ClassVar[str] = "csv-quote"
    # What a `csv-quote` error's setting takes, to read past it
    PAST_QUOTE: ClassVar[dict[str, str | bool | None]] = {"quoteChar": None, "doubleQuote": False}

    def __init__(self) -> None:
        self.encoding = EncodingParser()
        self.grids = GridParser()
        self.patterns = PythonPatterns()

    def grid(
        self, *, source: Path, mime: MimeType, dialect: DialectModel
    ) -> tuple[pl.DataFrame, pl.DataFrame, list[int], DialectModel]:
        """The file's grid and its types, the line each of its rows starts on, and the dialect with the encoding
        recorded. Every cell is text, so typed `s`; each is kept as written, `trim` being the table's.

        Parameters:
          source: The file.
          mime: Not read; every reader takes it.
          dialect: How the file is written. Its encoding is read as declared where the wrangler declared it; otherwise
            the ladder settles it, and the dialect returned records which method did.

        Raises:
          ValueError: Where the file cannot be read as the dialect describes it, naming the line and the setting.
        """
        text, encoding, method = self.decoded(source=source, dialect=dialect)
        dialect = dialect.model_copy(update={"encoding": encoding, "encodingMethod": method})
        rows, lines = self.rows(text=text, dialect=dialect, source=source)
        grid, types = self.grids.from_rows(rows=rows)
        return grid, types, lines[: grid.height], dialect

    def decoded(self, *, source: Path, dialect: DialectModel) -> tuple[str, str, EncodingMethod]:
        """The file's text, the encoding it was read in, and the method that determined it: the dialect's encoding where it
        was declared, or was by the definition this dialect comes from; otherwise the ladder's."""
        declared = None
        if dialect.encodingMethod == EncodingMethod.DECLARED or (
            dialect.encodingMethod is None and "encoding" in dialect.model_fields_set
        ):
            declared = dialect.encoding
        return self.encoding.decode(data=source.read_bytes(), declared=declared, source=f"`{source.name}`")

    def proposals(
        self, *, source: Path, mime: MimeType, dialect: DialectModel, errors: list[FindingModel]
    ) -> list[ProposalModel]:
        """The settings that would read past this file's errors, each with its evidence: what lets the file read at all,
        or else a delimiter that fits its lines where the one read by does not.

        A quote setting is proposed only once the whole file has read with it. A delimiter may be any character that is
        not a letter, a digit, or a space (a tab may be), since a publisher may use any: it is proposed only where it
        alone splits every line, the first included, and the one read by leaves them uneven or does not split them.
        Where that one leaves most lines unsplit, the new one's widths may differ, as a file holding several kinds of
        record does; otherwise they must not, and it must give as many cells as that one's widest row, so a valid file
        is never second-guessed. Where the evidence is mixed, nothing is proposed.
        """
        found = []
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for error in errors:
                if error.code != self.QUOTE_CODE or error.setting not in self.PAST_QUOTE:
                    continue
                value = self.PAST_QUOTE[error.setting]
                try:
                    self.grid(source=source, mime=mime, dialect=dialect.model_copy(update={error.setting: value}))
                except ValueError:
                    continue
                found.append(
                    ProposalModel(
                        setting=error.setting,
                        value=value,
                        evidence=f"Line {error.rows[0]} cannot be read without it, and the whole file can be read with it.",
                    )
                )
            if not found and not any(f.code == self.QUOTE_CODE for f in errors):
                text = self.decoded(source=source, dialect=dialect)[0]
                found += self.delimiter(text=text, dialect=dialect)
        return found

    def delimiter(self, *, text: str, dialect: DialectModel) -> list[ProposalModel]:
        """A delimiter that fits the file's first lines where the one read by does not, by the rules `proposals` gives;
        none where the evidence is mixed."""
        lines = [m.group() for m in islice(self.patterns.LINE.finditer(text), settings.REPORT_SAMPLE_LINES)]
        lines = [line for line in lines if line.strip("\r\n")]
        if len(lines) < 2:
            return []

        def widths(delimiter: str) -> list[int]:
            try:
                return [len(row) for row in csv.reader(lines, delimiter=delimiter) if row]
            except csv.Error:
                return []

        read = widths(dialect.delimiter)
        if len(set(read)) == 1 and read[0] != 1:
            return []
        unsplit = sum(w == 1 for w in read) > len(read) / 2
        candidates = sorted(
            c
            for c in set(lines[0])
            if not c.isalnum() and (c == "\t" or not c.isspace()) and c not in (dialect.delimiter, dialect.quoteChar)
        )
        fits = {}
        for candidate in candidates:
            found = set(widths(candidate))
            if found and min(found) > 1 and (unsplit or (len(found) == 1 and min(found) >= max(read))):
                fits[candidate] = found
        if len(fits) != 1:
            return []
        delimiter, found = fits.popitem()
        cells = " or ".join(str(w) for w in sorted(found))
        before = "does not separate most of them" if unsplit else "separates them into differing numbers"
        return [
            ProposalModel(
                setting="delimiter",
                value=delimiter,
                evidence=(
                    f"It separates each of the first {len(lines)} lines into {cells} cells; `{dialect.delimiter}` {before}"
                    "."
                ),
            )
        ]

    def encoding_proposal(
        self, *, source: Path, dialect: DialectModel, errors: list[FindingModel]
    ) -> ProposalModel | None:
        """The encoding this file more likely is, where its read could only fall back on `windows-1252`, or replaced
        bytes it could not decode. A file that decoded as itself is never second-guessed.

        Raises:
          ImportError: Without the `diagnose` extra, only where a proposal is called for.
        """
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            _, read, method = self.decoded(source=source, dialect=dialect)
        if method != EncodingMethod.WINDOWS_1252 and not any(f.code == self.encoding.REPLACED_CODE for f in errors):
            return None
        detected = self.encoding.detect(data=source.read_bytes())
        if detected is None or detected[0] == read:
            return None
        return ProposalModel(setting="encoding", value=detected[0], evidence=detected[1])

    def rows(self, *, text: str, dialect: DialectModel, source: Path) -> tuple[list[list[str]], list[int]]:
        """The text's rows, each its cells as written, and the line each starts on, counted from 1.

        Raises:
          ValueError: Where the dialect's characters are not single characters, or a line cannot be parsed by them,
            naming the line and the setting to change.
        """
        options = {"delimiter": dialect.delimiter, "doublequote": dialect.doubleQuote, "strict": True}
        if dialect.quoteChar is None:
            options["quoting"] = csv.QUOTE_NONE
        else:
            options["quotechar"] = dialect.quoteChar
        if not dialect.doubleQuote:
            options["escapechar"] = "\\"
        try:
            # lines matched from the text, since `io.StringIO` copies it at four bytes a character
            reader = csv.reader((m.group() for m in self.patterns.LINE.finditer(text)), **options)
        except TypeError as e:
            raise ReadError(
                f"`{source.name}` cannot be read with `delimiter` {dialect.delimiter!r} and `quoteChar` "
                f"{dialect.quoteChar!r}: each must be one character ({e}). [whyqd:csv-character]",
                setting="delimiter",
            ) from e
        rows, lines, line = [], [], 1
        try:
            for row in reader:
                rows.append(row)
                lines.append(line)
                line = reader.line_num + 1
        except csv.Error as e:
            found = next(islice(self.patterns.LINE.finditer(text), line - 1, None), None)
            escaped = found is not None and f"\\{dialect.quoteChar}" in found.group()
            setting = "doubleQuote" if escaped else "quoteChar"
            advice = (
                "If a backslash escapes a quote there, set `doubleQuote` to false."
                if escaped
                else "If a quote there is text, set `quoteChar` to null."
            )
            raise ReadError(
                f"`{source.name}` cannot be read from line {line}: {e}. {advice} [whyqd:{self.QUOTE_CODE}]",
                rows=[line],
                setting=setting,
            ) from e
        return rows, lines
