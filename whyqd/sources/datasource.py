# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import warnings
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

import polars as pl

from whyqd.config.settings import settings
from whyqd.parsers.format import FormatParser
from whyqd.reading.conformance import ConformanceParser
from whyqd.sources.arrow import ArrowParser
from whyqd.sources.cell import CellParser
from whyqd.sources.csv import CsvParser
from whyqd.sources.diagnosis import DiagnosisParser
from whyqd.sources.excel import ExcelParser
from whyqd.sources.fingerprint import FingerprintParser
from whyqd.sources.location import LocationParser
from whyqd.sources.pdf import PdfParser
from whyqd.sources.profile import ProfileParser
from whyqd.sources.reader import Reader
from whyqd.sources.row_key import RowKeyParser
from whyqd.sources.table import TableParser
from whyqd.models import (
    ChecksumModel,
    ColumnModel,
    DataSourceModel,
    DataSourceAttributeModel,
    DialectModel,
    FieldModel,
    FindingModel,
    DataStructureModel,
    LettersModel,
    ReportModel,
    SpanModel,
)
from whyqd.dtypes import ChecksumContent, FieldType, MimeType, Place

if TYPE_CHECKING:
    from collections.abc import Callable

    from whyqd.core.schema import SchemaDefinition
    from whyqd.sources.v1 import V1ChecksumParser


class DataSourceParser:
    """A file as a data source: found, read through its format's reader as its dialect says, described, diagnosed,
    and verified; and a transform's output written, described, and compared with the output written again."""

    # Formats storing each column's type, so an output in one is compared typed, never as text
    TYPED: ClassVar[frozenset[MimeType]] = frozenset({MimeType.PARQUET, MimeType.FEATHER})
    # The formats a transform's output is saved as: no maintained library writes `.xls`, and a PDF is read only
    WRITES: ClassVar[frozenset[MimeType]] = frozenset({MimeType.CSV, MimeType.PARQUET, MimeType.FEATHER, MimeType.XLSX})
    # A list's items in a text format, joined as CSV on the Web's `separator` splits them; a missing item is empty
    SEPARATOR: ClassVar[str] = ConformanceParser.SEPARATOR
    # The item types whose text a cast gives otherwise than a CSV column of their type holds
    SERIALISED: ClassVar[tuple[type[pl.DataType], ...]] = (pl.Datetime, pl.Time)
    # Fixed by CSV on the Web: the one context its metadata may name, and the suffix of a CSV's first default metadata
    # location (Model for Tabular Data, section 5.3)
    METADATA_CONTEXT: ClassVar[str] = "http://www.w3.org/ns/csvw"
    METADATA_SUFFIX: ClassVar[str] = "-metadata.json"

    def __init__(self):
        self.cell = CellParser()
        self.definition_formats = FormatParser()
        self.diagnoses = DiagnosisParser()
        self.fingerprints = FingerprintParser()
        self.location = LocationParser()
        self.profiles = ProfileParser()
        self._v1 = None
        self.tables = TableParser()
        self.row_key = RowKeyParser()
        arrow, excel = ArrowParser(), ExcelParser()
        self.readers: dict[MimeType, Reader] = {
            MimeType.CSV: CsvParser(),
            MimeType.PARQUET: arrow,
            MimeType.FEATHER: arrow,
            MimeType.XLS: excel,
            MimeType.XLSX: excel,
            MimeType.PDF: PdfParser(),
        }

    def get(
        self,
        *,
        source: str | Path | DataSourceModel,
        mimetype: str | MimeType | None = None,
        directory: str | Path | None = None,
        **settings: object,
    ) -> pl.DataFrame:
        """A data source's table, read by its `dialect`, every cell as its text, keyed by `__row__`.

        Parameters:
          source: The data source, or a file's path, read by the default dialect; a workbook's by path, its only sheet.
          mimetype: For a path: CSV, XLS, XLSX, Parquet, or Feather.
          directory: Where to download a source given by URI; `settings.WHYQD_DIRECTORY` where `None`.

        Raises:
          TypeError: For any other setting, since a file is read by its dialect: derive its data source, then get it by
            its model.
        """
        if settings:
            raise TypeError(
                f"`{'`, `'.join(settings)}` {'is not a setting' if len(settings) == 1 else 'are not settings'} of "
                "`get`. Derive the data source with a `dialect`, then get it by its model. [whyqd:get-settings]"
            )
        if isinstance(source, DataSourceModel):
            mime = self.get_mimetype(mimetype=source.mime)
            path = self.location.locate(source=source.path, directory=directory)
            table, _, _ = self.read(
                source=path, mime=mime, dialect=self.dialect(source=source), names=source.names or None
            )
            if (
                source.get_checksum(ChecksumContent.TABLE_1X) is not None
                and source.index is not None
                and table.height != source.index
            ):
                warnings.warn(
                    (
                        f"`{source.name}` has {table.height} rows where 1.x read {source.index}, so its rows are numbered "
                        "differently. Check any saved action that specifies rows. [whyqd:rows-renumbered]"
                    ),
                    UserWarning,
                    stacklevel=2,
                )
            return table
        path = self.location.locate(source=source, directory=directory)
        table, _, _ = self.read(source=path, mime=self.get_mimetype(mimetype=mimetype), dialect=DialectModel())
        return table

    def set(
        self,
        *,
        df: pl.DataFrame,
        source: str | Path,
        mimetype: MimeType,
        writers: dict[str, Callable[[pl.Series], pl.Series]] | None = None,
    ) -> Path:
        """Save a frame as a file of a format, its suffix the format's.

        Parquet and Feather keep every type. CSV and XLSX keep what each can hold, and write the rest as text: a list
        as its items joined by `SEPARATOR` (`a|b`), a missing item left empty (`a||b`); in a CSV, a duration as ISO
        8601 (`PT25M`); and a column `writers` names as its writer gives it, as an extension type writes itself.

        Parameters:
          df: The frame.
          source: The file's path; its suffix is replaced.
          mimetype: CSV, XLSX, Parquet, or Feather.
          writers: For a text format, the columns written by a writer of their own, by name.

        Returns:
          The path written.

        Raises:
          ValueError: For a format whyqd does not write, or a list's item holding `SEPARATOR` in a text format,
            before anything is written.
          ImportError: For XLSX, if the `excel` extra is not installed.
        """
        self.writable(mimetype=mimetype)
        source = Path(source).with_suffix(mimetype.suffix)
        if mimetype == MimeType.PARQUET:
            df.write_parquet(source)
        elif mimetype == MimeType.FEATHER:
            # Polars' newer layouts (a list of `string_view`) are not read by other Arrow readers, pandas' among them
            df.write_ipc(source, compat_level=pl.CompatLevel.oldest())
        elif mimetype == MimeType.XLSX:
            text = self.as_text(df=df, durations=False, writers=writers)
            try:
                text.write_excel(source)
            except ModuleNotFoundError as e:
                raise ImportError("Saving an XLSX file needs the extra: pip install whyqd[excel]") from e
        else:
            self.as_text(df=df, durations=True, writers=writers).write_csv(source)
        return source

    def as_text(
        self,
        *,
        df: pl.DataFrame,
        durations: bool,
        writers: dict[str, Callable[[pl.Series], pl.Series]] | None = None,
    ) -> pl.DataFrame:
        """A frame with each list, with `durations` each duration, and each column `writers` names, as the text a text
        format holds.

        Raises:
          ValueError: For a list's item holding `SEPARATOR`, naming its column and first row.
        """
        writers = writers or {}
        columns = []
        for name, dtype in df.schema.items():
            column = pl.col(name)
            if name in writers:
                column = writers[name](df[name]).alias(name)
            elif isinstance(dtype, pl.List):
                items = self.item_text(df[name]) if isinstance(dtype.inner, self.SERIALISED) else df[name]
                items = pl.lit(items).list.eval(pl.element().cast(pl.String))
                marked = items.list.eval(pl.element().str.contains(self.SEPARATOR, literal=True)).list.any()
                if (held := df.select(marked.alias(name))[name].fill_null(False)).any():
                    raise ValueError(
                        (
                            f"Column `{name}` has a list item containing `{self.SEPARATOR}`, at row {held.arg_true()[0]}, which a "
                            "text format uses to separate items. Save as Parquet or Feather, which preserve lists. "
                            "[whyqd:list-separator]"
                        )
                    )
                column = items.list.eval(pl.element().fill_null("")).list.join(self.SEPARATOR).alias(name)
            elif durations and isinstance(dtype, pl.Duration):
                column = column.map_elements(lambda v: self.cell.duration(value=v), return_dtype=pl.String)
            columns.append(column)
        return df.select(columns)

    def item_text(self, column: pl.Series) -> pl.Series:
        """A list's items as the text a CSV column of their type holds, by Polars' own CSV writer, whose text for a
        datetime or a time differs from a cast's: `2024-04-13T10:00:00.000000`, not `2024-04-13 10:00:00.000000`."""
        import io

        place = ConformanceParser.PLACE
        flat = pl.DataFrame({place: pl.int_range(0, column.len(), eager=True), column.name: column}).explode(
            column.name
        )
        buffer = io.StringIO()
        flat.select(column.name).write_csv(buffer, include_header=False, quote_style="never")
        texts = buffer.getvalue().splitlines()
        written = flat.with_columns(pl.Series(column.name, texts, dtype=pl.String).replace("", None))
        rebuilt = written.group_by(place, maintain_order=True).agg(pl.col(column.name))[column.name]
        return rebuilt.zip_with(column.is_not_null(), pl.Series([None] * column.len(), dtype=rebuilt.dtype))

    def metadata(
        self,
        *,
        df: pl.DataFrame,
        source: Path,
        activity: str,
        record: str,
        writers: dict[str, Callable[[pl.Series], pl.Series]] | None = None,
    ) -> dict:
        """A CSV output's [CSV on the Web](https://www.w3.org/TR/tabular-metadata/) metadata, so a reader other than
        whyqd reads each column as the type it was written: its header as `titles`, its datatype from the frame's type
        (`settings.CSVW_DATATYPES`), and a list's items split at `SEPARATOR`, in order; and where it came from, the run
        that made it (`prov:wasGeneratedBy`) and the transform's record ([`prov:has_provenance`](
        https://www.w3.org/TR/prov-aq/#resource-represented-as-rdf)).

        A CSV cannot tell a missing list, an empty list, and a list of one missing item apart: `set` writes each as an
        empty cell, which a CSV on the Web reader reads as an empty list ([Parsing Cells](
        https://www.w3.org/TR/tabular-data-model/#parsing-cells)). Parquet and Feather keep the three apart.

        Parameters:
          df: The frame `set` wrote.
          source: The CSV written, named in the metadata relative to it.
          activity: The IRI of the run that made it.
          record: The transform's record, relative to the CSV.
          writers: The columns written by a writer of their own, described as text.

        Returns:
          The metadata, as JSON-LD that names CSV on the Web's context alone.
        """
        writers = writers or {}
        text = settings.CSVW_DATATYPES[pl.String.__name__]
        columns = []
        for name, dtype in df.schema.items():
            listed = isinstance(dtype, pl.List) and name not in writers
            typed = dtype.inner if listed else dtype
            column = {
                "name": self.column_name(name),
                "titles": name,
                "datatype": text if name in writers else settings.CSVW_DATATYPES.get(type(typed).__name__, text),
            }
            if listed:
                column |= {"separator": self.SEPARATOR, "ordered": True}
            columns.append(column)
        return {
            "@context": self.METADATA_CONTEXT,
            "url": source.name,
            "prov:wasGeneratedBy": {"@id": activity},
            "prov:has_provenance": {"@id": record},
            "tableSchema": {"columns": columns},
        }

    def column_name(self, name: str) -> str:
        """A column's name as CSV on the Web allows one, a URI template's variable: letters, digits, and `_`, every
        other character percent-encoded, and a leading `_`, which it reserves, too ([Columns](
        https://www.w3.org/TR/tabular-metadata/#columns))."""
        reserved = "_"

        def encoded(character: str) -> str:
            return "".join(f"%{byte:02X}" for byte in character.encode(settings.FILE_ENCODING))

        written = "".join(
            character if character.isascii() and (character.isalnum() or character == reserved) else encoded(character)
            for character in name
        )
        return encoded(reserved) + written[1:] if written.startswith(reserved) else written

    def reproduces(self, *, saved: DataSourceModel, path: Path, again: Path) -> bool:
        """Whether a transform's output written again holds the same table as the output saved: a format storing types
        compared typed, value for value; a text format by `fp0`.

        Parameters:
          saved: The saved output's data source, its path the file to compare.
          path: The saved output's file.
          again: The output written again, in the same format.
        """
        mime = self.get_mimetype(mimetype=saved.mime)
        if mime in self.TYPED:
            read = pl.read_parquet if mime == MimeType.PARQUET else pl.read_ipc
            return read(path).equals(read(again))
        return self.fingerprint(source=saved, path=path) == self.fingerprint(source=saved, path=again)

    def writable(self, *, mimetype: MimeType) -> None:
        """Raise an error for a format whyqd does not write a transform's output as.

        Raises:
          ValueError: Naming the formats it writes.
        """
        if mimetype not in self.WRITES:
            formats = FindingModel.listed(sorted(f"`{m.suffix.removeprefix('.')}`" for m in self.WRITES), limit=None)
            raise ValueError(
                (
                    f"whyqd cannot save `{mimetype.suffix.removeprefix('.')}` files. Save as one of {formats}. "
                    "[whyqd:format-unwritable]"
                )
            )

    def declare(self, *, dialect: DialectModel | dict | None) -> DialectModel:
        """A dialect as the wrangler declares it, with an error for a setting whyqd does not know, naming those it
        does."""
        if dialect is None:
            return DialectModel()
        if isinstance(dialect, DialectModel):
            return dialect
        known = [k for k in DialectModel.model_fields if k != "encodingMethod"]
        unknown = [k for k in dialect if k not in known]
        if unknown:
            raise ValueError(
                (
                    f"`{'`, `'.join(unknown)}` {'is not a setting' if len(unknown) == 1 else 'are not settings'} by which "
                    f"whyqd opens a file. A `dialect`'s settings are {', '.join(known)}. [whyqd:dialect-unknown]"
                )
            )
        return DialectModel(**dialect)

    def dialect(self, *, source: DataSourceModel) -> DialectModel:
        """The dialect a data source is read by: its own, or, for a 1.x data source built without one, the one that
        reads its rows as 1.x read them (`FormatParser.dialect_1x`). Its `attributes` were pandas' keywords, which no
        dialect holds, so a data source with any is an error.
        """
        if source.dialect is not None:
            return source.dialect
        settings = {"header": source.header, "sheet_name": source.sheet_name}
        if source.attributes and source.attributes.terms:
            raise ValueError(
                f"`{source.name}` was read in 1.x with pandas' `{'`, `'.join(source.attributes.terms)}`, which whyqd "
                "no longer reads. Derive it again with a `dialect`. [whyqd:attributes-1x]"
            )
        return DialectModel(**self.definition_formats.dialect_1x(settings))

    def reader(self, *, mime: MimeType) -> Reader:
        """The reader of a format; every `MimeType` has one."""
        return self.readers[mime]

    def read(
        self,
        *,
        source: Path,
        mime: MimeType,
        dialect: DialectModel,
        names: list[str] | None = None,
        typed: bool = False,
    ) -> tuple[pl.DataFrame, pl.DataFrame | None, pl.DataFrame]:
        """A file's table, keyed by `__row__`; where `typed`, each cell's stored type in the table's shape; and where
        the file holds each row, as `TableParser.places` gives it."""
        reader = self.reader(mime=mime)
        grid, types, lines, dialect = reader.grid(source=source, mime=mime, dialect=dialect)
        table, beside, places = self.tables.table(
            grid=grid,
            lines=lines,
            dialect=dialect,
            source=source.name,
            place=reader.PLACE,
            names=names,
            beside=[types] if typed else [],
        )
        return table, beside[0] if typed else None, places

    def typed_table(self, *, source: DataSourceModel) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, Place]:
        """A data source's table, keyed by `__row__`, and each cell's stored type, for reading by its schema; and where
        the file holds each row, with what those places count."""
        path, mime = self.location.locate(source=source.path), self.get_mimetype(mimetype=source.mime)
        table, types, places = self.read(
            source=path, mime=mime, dialect=self.dialect(source=source), names=source.names or None, typed=True
        )
        return table, types, places, self.reader(mime=mime).PLACE

    def placed_table(self, *, source: DataSourceModel) -> tuple[pl.DataFrame, pl.DataFrame, Place]:
        """A data source's table, keyed by `__row__`, where the file holds each row, and what those places count."""
        path, mime = self.location.locate(source=source.path), self.get_mimetype(mimetype=source.mime)
        table, _, places = self.read(
            source=path, mime=mime, dialect=self.dialect(source=source), names=source.names or None
        )
        return table, places, self.reader(mime=mime).PLACE

    def structure(
        self, *, source: DataSourceModel, dialect: DialectModel, lines: list[int], places: pl.DataFrame, place: Place
    ) -> DataStructureModel:
        """What can be addressed in a data source: its header, rows, and columns, as the file and as whyqd number them.

        Parameters:
          source: The data source.
          dialect: The dialect it was read by.
          lines: Where in the file each row of its grid starts, as its reader gives them.
          places: Where the file holds each row of its table, as `TableParser.table` gives them.
          place: What those count.
        """
        address = self.tables.address
        heading = self.tables.places(lines=lines).slice(
            dialect.skipRows, dialect.headerRowCount * len(dialect.rowsPerRecord or [1])
        )
        columns = [c.name for c in source.columns]

        def span(rows: pl.DataFrame) -> SpanModel | None:
            if rows.is_empty():
                return None
            return SpanModel(first=rows[address.FIRST][0], last=rows[address.LAST][-1])

        return DataStructureModel(
            name=source.name,
            sheet=dialect.sheet,
            place=place,
            header=span(heading),
            rows=span(places),
            index=None if places.is_empty() else SpanModel(first=0, last=places.height - 1),
            letters=LettersModel(first=address.letters(column=0), last=address.letters(column=len(columns) - 1))
            if columns
            else None,
            columns=columns,
        )

    def get_structure(self, *, source: DataSourceModel) -> DataStructureModel:
        """What can be addressed in a data source, its file read again by its dialect."""
        path, mime = self.location.locate(source=source.path), self.get_mimetype(mimetype=source.mime)
        reader = self.reader(mime=mime)
        grid, _, lines, dialect = reader.grid(source=path, mime=mime, dialect=self.dialect(source=source))
        _, _, places = self.tables.table(
            grid=grid, lines=lines, dialect=dialect, source=path.name, place=reader.PLACE, names=source.names or None
        )
        return self.structure(source=source, dialect=dialect, lines=lines, places=places, place=reader.PLACE)

    def schema_findings(
        self,
        *,
        source: Path | str,
        mimetype: str | MimeType,
        dialect: DialectModel | dict | None,
        sheet: str | None,
        schema: SchemaDefinition,
    ) -> list[FindingModel]:
        """What a source schema's declared fields find in a file, every field counting as read. A file that cannot be
        read has already said so in its report, so it finds nothing here."""
        mime = self.get_mimetype(mimetype=mimetype)
        given = self.declare(dialect=dialect)
        given = given.model_copy(update={"sheet": sheet}) if sheet else given
        path = self.location.locate(source=source)
        try:
            table, types, places = self.read(source=path, mime=mime, dialect=given, typed=True)
        except ValueError:
            return []
        conformance = ConformanceParser()
        conformance.locate(places=places, place=self.reader(mime=mime).PLACE)
        conformance.extend(types=schema.types())
        fields = schema.fields.get_all()
        df = conformance.source(table=table, types=types, fields=fields, missing=schema.get.missingValues, inputs={})
        conformance.settle_source(df=df, read_fields={field.name for field in fields})
        return conformance.found()

    def derive(
        self,
        *,
        source: Path | str,
        mime: MimeType,
        dialect: DialectModel | dict | None = None,
        names: list[str] | None = None,
    ) -> tuple[DataSourceModel, pl.DataFrame, DataStructureModel]:
        """A file's data source, its columns, row count, `fp0` and byte hash, and the dialect that reads it; its
        table, as `get` would read it; and its structure."""
        path, reader = self.location.locate(source=source), self.reader(mime=mime)
        read = reader.grid(source=path, mime=mime, dialect=self.declare(dialect=dialect))
        fp0 = self.fingerprints.fp0(grid=read[0], types=read[1]) if reader.FINGERPRINTED else None
        return self.model(source=source, path=path, mime=mime, read=read, names=names, fp0=fp0)

    def model(
        self,
        *,
        source: Path | str,
        path: Path,
        mime: MimeType,
        read: tuple[pl.DataFrame, pl.DataFrame, list[int], DialectModel],
        names: list[str] | None,
        fp0: str | None,
        hidden: bool = False,
    ) -> tuple[DataSourceModel, pl.DataFrame, DataStructureModel]:
        """The data source of a grid as its reader gave it, each column profiled; its table; and its structure."""
        grid, types, lines, dialect = read
        reader = self.reader(mime=mime)
        beside = [grid, types]
        coded = reader.formats(source=path, mime=mime, sheet=dialect.sheet, height=grid.height, width=grid.width)
        if coded is not None:
            beside.append(coded)
        table, (text, types, *formats), places = self.tables.table(
            grid=grid, lines=lines, dialect=dialect, source=path.name, place=reader.PLACE, names=names, beside=beside
        )
        formats = formats[0] if formats else None
        checksum = self.definition_formats.checksum
        checksums = [checksum(value=self.fingerprints.byte_hash(source=path), content=ChecksumContent.BYTES)]
        if fp0 is not None:
            checksums.append(checksum(value=fp0, content=ChecksumContent.FP0))
        model = DataSourceModel(
            path=str(source),
            mime=mime,
            hidden=hidden or None,
            attributes=DataSourceAttributeModel({}),
            columns=[
                ColumnModel(
                    name=c,
                    profile=self.profiles.profile(
                        text=text[c], types=types[c], formats=None if formats is None else formats[c]
                    ),
                )
                for c in text.columns
            ],
            names=names or [],
            dialect=dialect,
            checksums=checksums,
            index=table.height,
        )
        structure = self.structure(source=model, dialect=dialect, lines=lines, places=places, place=reader.PLACE)
        return model, table, structure

    def fingerprint(self, *, source: DataSourceModel, path: Path) -> str | None:
        """The `fp0` of the sheet or file a data source's dialect reads, as it is now. `None` for a PDF, which has
        none."""
        mime = self.get_mimetype(mimetype=source.mime)
        reader = self.reader(mime=mime)
        if not reader.FINGERPRINTED:
            return None
        grid, types, _, _ = reader.grid(source=path, mime=mime, dialect=self.dialect(source=source))
        return self.fingerprints.fp0(grid=grid, types=types)

    @property
    def v1(self) -> V1ChecksumParser:
        """1.x's own read and hash, which the `verify-1x` extra holds, loaded when a 1.x checksum is first met.

        Raises:
          ImportError: Naming the extra, where it is not installed.
        """
        if self._v1 is None:
            try:
                from whyqd.sources.v1 import V1ChecksumParser
            except ImportError as e:
                raise ImportError("Validating a 1.x checksum needs the extra: pip install whyqd[verify-1x]") from e
            self._v1 = V1ChecksumParser()
        return self._v1

    def verify(self, *, source: DataSourceModel, directory: str | Path | None = None) -> None:
        """Verify a data source's file: by the table 1.x read where it has that checksum, through 1.x's own read;
        otherwise by its byte hash, else by `fp0`, warning that the file was saved again with no cell changed.

        Raises:
          ImportError: Where a 1.x checksum needs the `verify-1x` extra and it is not installed.
          ValueError: Where the file is not the one its data source was derived from, or it has no checksum.
        """
        table = source.get_checksum(ChecksumContent.TABLE_1X)
        if table is not None:
            if self.v1.checksum(model=source) != table:
                raise ValueError(
                    (
                        f"`{source.name}` has changed since its data source was derived in 1.x. Find the original file, or "
                        "derive the data source again. [whyqd:source-changed]"
                    )
                )
            return
        hashed, fp0 = source.get_checksum(ChecksumContent.BYTES), source.get_checksum(ChecksumContent.FP0)
        if hashed is None and fp0 is None:
            raise ValueError(
                (
                    f"`{source.path}` has no checksum whyqd can validate. Derive its data source again to create one. "
                    "[whyqd:checksum-none]"
                )
            )
        path = self.location.locate(source=source.path, directory=directory)
        if hashed is not None and self.fingerprints.byte_hash(source=path) == hashed:
            return
        if fp0 is None or self.fingerprint(source=source, path=path) != fp0:
            raise ValueError(
                (
                    f"`{source.name}` has changed since its data source was derived. Find the original file, or derive "
                    "the data source again from this one. [whyqd:source-changed]"
                )
            )
        warnings.warn(
            f"`{source.name}` was saved again: the file's bytes differ, but its cells (`fp0`) do not. "
            "[whyqd:source-saved-again]",
            UserWarning,
            stacklevel=2,
        )

    def checksums_beside_1x(self, *, source: DataSourceModel) -> list[ChecksumModel]:
        """The byte hash and `fp0` a data source verified through 1.x's read does not yet hold, so that once saved it
        verifies without the extra. No `fp0` for one read with pandas' `attributes`, which has no dialect to parse
        its grid by."""
        path = self.location.locate(source=source.path)
        found = {ChecksumContent.BYTES: self.fingerprints.byte_hash(source=path)}
        if not (source.attributes and source.attributes.terms):
            found[ChecksumContent.FP0] = self.fingerprint(source=source, path=path)
        return [
            ChecksumModel(**self.definition_formats.checksum(value=value, content=content))
            for content, value in found.items()
            if value is not None and source.get_checksum(content) is None
        ]

    def derive_sheets(
        self,
        *,
        source: Path | str,
        mime: MimeType,
        dialect: DialectModel | dict | list[DialectModel | dict] | None = None,
        names: list[str] | dict[str, list[str]] | None = None,
        sheet: str | None = None,
    ) -> tuple[DataSourceModel | list[DataSourceModel], pl.DataFrame | list[pl.DataFrame], list[DataStructureModel]]:
        """A workbook's data sources, one a sheet, every sheet read and a hidden one flagged; their tables; and their
        structures. With `sheet`, that sheet's alone, no other read, so an error in another does not stop it.

        Each sheet is its own table, with its own dialect, names, and `fp0`. A list of dialects names each one's
        `sheet`, a sheet named by none taking the defaults; or names none, giving one a sheet in workbook order. `names`
        maps a sheet to its names, or, for one sheet, is that sheet's names.

        Raises:
          ValueError: For a dialect or names given for a sheet the workbook does not have, or dialects that cannot be
            matched to its sheets.
        """
        path = self.location.locate(source=source)
        reader = self.reader(mime=mime)
        sheets = reader.sheets(source=path)
        if sheet is not None:
            self.check_sheets(given=[sheet], sheets=[name for name, _ in sheets], setting="sheet", source=source)
            sheets = [(name, hidden) for name, hidden in sheets if name == sheet]
        order = [name for name, _ in sheets]
        dialects = self.sheet_dialects(dialect=dialect, sheets=order, source=source)
        if isinstance(names, list):
            if len(order) != 1:
                raise ValueError(
                    f"`{Path(source).name}` has {len(order)} sheets, so specify `names` by sheet: "
                    f"{{'{order[0]}': [...]}}. [whyqd:names-by-sheet]"
                )
            names = {order[0]: names}
        names = names or {}
        self.check_sheets(given=names, sheets=order, setting="names", source=source)
        reads = {
            name: reader.grid(source=path, mime=mime, dialect=dialects[name].model_copy(update={"sheet": name}))
            for name in order
        }
        models, tables, structures = zip(
            *(
                self.model(
                    source=source,
                    path=path,
                    mime=mime,
                    read=reads[name],
                    names=names.get(name),
                    fp0=self.fingerprints.fp0(grid=reads[name][0], types=reads[name][1]),
                    hidden=hidden,
                )
                for name, hidden in sheets
            ),
            strict=True,
        )
        if len(models) == 1:
            return models[0], tables[0], list(structures)
        return list(models), list(tables), list(structures)

    def sheet_dialects(
        self, *, dialect: DialectModel | dict | list[DialectModel | dict] | None, sheets: list[str], source: Path | str
    ) -> dict[str, DialectModel]:
        """Each sheet's dialect, by the rule `derive_sheets` gives: by the sheet each names, the defaults for a sheet
        named by none; or, where none names a sheet, one a sheet in workbook order.

        Raises:
          ValueError: For dialects some of which name a sheet, unnamed dialects other than one a sheet, or a sheet the
            workbook does not have.
        """
        given = [] if dialect is None else dialect if isinstance(dialect, list) else [dialect]
        given = [self.declare(dialect=d) for d in given]
        named = [d for d in given if d.sheet is not None]
        if not named:
            if given and len(given) != len(sheets):
                listed = ", ".join(f"`{name}`" for name in sheets)
                raise ValueError(
                    (
                        f"`{Path(source).name}` has {len(sheets)} sheets, {listed}, but settings for {len(given)}. Specify "
                        "one as `sheet`, or settings for each, in order. [whyqd:dialects-count]"
                    )
                )
            return {name: given[i] if given else DialectModel() for i, name in enumerate(sheets)}
        if len(named) != len(given):
            raise ValueError(
                (
                    f"`{Path(source).name}` has some dialects that specify a `sheet` and some that do not. Specify every "
                    "dialect's `sheet`, or none. [whyqd:dialects-named]"
                )
            )
        by_name = {d.sheet: d for d in named}
        self.check_sheets(given=by_name, sheets=sheets, setting="dialect", source=source)
        return {name: by_name.get(name, DialectModel()) for name in sheets}

    def check_sheets(self, *, given: dict | list[str], sheets: list[str], setting: str, source: Path | str) -> None:
        """Raise an error for a `setting` given by sheet for a sheet the workbook does not have, naming those it has."""
        if unknown := [s for s in given if s not in sheets]:
            raise ValueError(
                (
                    f"`{setting}` is specified for `{'`, `'.join(unknown)}`, which `{Path(source).name}` does not have. "
                    f"Its sheets are `{'`, `'.join(sheets)}`. [whyqd:sheet-given]"
                )
            )

    def derive_data_model(
        self,
        *,
        source: Path | str,
        mimetype: str | MimeType,
        dialect: DialectModel | dict | list[DialectModel | dict] | None = None,
        names: list[str] | dict[str, list[str]] | None = None,
        sheet: str | None = None,
        **settings: object,
    ) -> tuple[DataSourceModel | list[DataSourceModel], pl.DataFrame | list[pl.DataFrame], list[DataStructureModel]]:
        """A data source derived from a file, and its table: a workbook's one a sheet, as lists where it has several;
        and a list of their structures, however many.

        Parameters:
          source: The file's path or URI.
          mimetype: CSV, XLS, XLSX, Parquet, Feather, or PDF.
          dialect: How the file is written, so it can be read; for a workbook, one a sheet (`derive_sheets`).
          names: One name per column; for a workbook, by sheet.
          sheet: For a workbook, the one sheet to read.

        Raises:
          TypeError: For `header` or any reader's keyword, naming the dialect's settings to declare instead.
          ValueError: For a `sheet` the workbook does not have, or of a file that has none.
        """
        if settings:
            raise TypeError(
                (
                    f"`{'`, `'.join(settings)}` {'is a pandas setting' if len(settings) == 1 else 'are pandas settings'}, "
                    "which whyqd no longer reads. Specify how the file is written in `dialect`, its column names in "
                    "`names`, and the one sheet to read in `sheet`. [whyqd:derive-settings]"
                )
            )
        mimetype = self.get_mimetype(mimetype=mimetype)
        if self.reader(mime=mimetype).WORKBOOK:
            return self.derive_sheets(source=source, mime=mimetype, dialect=dialect, names=names, sheet=sheet)
        if sheet is not None:
            raise ValueError(f"`{Path(source).name}` has no sheets. Remove `sheet`. [whyqd:sheet-unknown]")
        model, table, structure = self.derive(source=source, mime=mimetype, dialect=dialect, names=names)
        return model, table, [structure]

    def diagnose(
        self,
        *,
        source: Path | str,
        mimetype: str | MimeType,
        dialect: DialectModel | dict | None = None,
        propose: bool = False,
    ) -> list[ReportModel]:
        """How a file reads under a dialect, and what was found there: one report, or one a sheet of a workbook, or only
        the sheet the dialect names. A file that cannot be read gives a report saying so, rather than raising.

        Raises:
          ValueError: For a declaration whyqd cannot read, or a format it does not: neither is an error in the file.
          FileNotFoundError: For a file that is not there.
        """
        mime = self.get_mimetype(mimetype=mimetype)
        given, path, reader = self.declare(dialect=dialect), self.location.locate(source=source), self.reader(mime=mime)
        if not reader.WORKBOOK:
            return [self.diagnoses.report(source=path, mime=mime, reader=reader, given=given, propose=propose)]
        try:
            sheets = reader.sheets(source=path)
        except ValueError as e:
            return [self.diagnoses.failed(source=path, mime=mime, reader=reader, error=e)]
        if given.sheet is not None:
            sheets = [(given.sheet, dict(sheets).get(given.sheet, False))]
        return [
            self.diagnoses.report(
                source=path, mime=mime, reader=reader, given=given, sheet=sheet, hidden=hidden, propose=propose
            )
            for sheet, hidden in sheets
        ]

    def get_source_data_model(
        self, *, source: Path, mimetype: MimeType, fields: list[FieldModel], rows: int
    ) -> DataSourceModel:
        """The data source of a transform's saved output: each column typed by the destination field it holds, a field
        of an extension type as `string`, since a column takes whyqd's types alone and its schema keeps the extension;
        its row count; and its file's byte hash, with its `fp0` where the format is text, so a file saved again with the
        same cells still verifies.

        Parameters:
          source: The file written.
          mimetype: The format it was written as.
          fields: The destination fields the output holds, in its order.
          rows: The output's row count.
        """
        checksum = self.definition_formats.checksum
        parts = {
            "path": str(source),
            "mime": mimetype,
            "columns": [
                ColumnModel(
                    name=field.name,
                    dtype=field.dtype if field.dtype in {t.value for t in FieldType} else FieldType.STRING,
                )
                for field in fields
            ],
            "index": rows,
            "attributes": DataSourceAttributeModel({}),
        }
        checksums = [checksum(value=self.fingerprints.byte_hash(source=source), content=ChecksumContent.BYTES)]
        if mimetype not in self.TYPED:
            fp0 = self.fingerprint(source=DataSourceModel(**parts, checksums=checksums), path=source)
            checksums.append(checksum(value=fp0, content=ChecksumContent.FP0))
        return DataSourceModel(**parts, checksums=checksums)

    def get_mimetype(self, mimetype: str | MimeType) -> MimeType:
        """A format by its name (`CSV`, `PRQ`) or its media type (`text/csv`).

        Raises:
          ValueError: For a format whyqd does not read, naming those it does.
        """
        if isinstance(mimetype, MimeType):
            return mimetype
        if isinstance(mimetype, str):
            try:
                return MimeType.value_of(mimetype)
            except ValueError:
                pass
            try:
                return MimeType(mimetype)
            except ValueError:
                pass
        raise ValueError(
            f"whyqd does not read `{mimetype}` files. It reads {', '.join(sorted({m.name for m in self.readers}))}. "
            "[whyqd:format-unknown]"
        )
