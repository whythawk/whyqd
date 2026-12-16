# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
from pydantic import Json

from whyqd.dtypes import ChecksumContent, MimeType
from whyqd.models import (
    CitationModel,
    DataSourceModel,
    DialectModel,
    DataStructureModel,
    ReportModel,
    ShownModel,
    ShownRowModel,
    SpanModel,
)
from whyqd.core.base import BaseDefinition

if TYPE_CHECKING:
    import polars as pl

    from whyqd.core.schema import SchemaDefinition


class DataSourceDefinition(BaseDefinition):
    """Create and manage a data source schema.

    !!! tip "Strategy"
        Guidance on how to use this definition is in the strategies section on
        [DataSource Strategies](../strategies/datasource.md).

    !!! info
        **whyqd** supports any of the following file mime types:

        - `CSV`: "text/csv"
        - `XLS`: "application/vnd.ms-excel"
        - `XLSX`: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        - `PARQUET` (or `PRQ`): "application/vnd.apache.parquet"
        - `FEATHER` (or `FTR`): "application/vnd.apache.feather"

        Declare it like so:

        ```python
        MIMETYPE = "xlsx" # upper- or lower-case is fine
        ```

        Specify the mime type as a text string, uppper- or lower-case. Neither of
        [Parquet](https://parquet.apache.org/docs/overview/) or [Feather](https://arrow.apache.org/docs/python/feather.html)
        yet have official mimetypes, so this is what we're using for now.

    Parameters:
      source: A path to a json file containing a saved schema, or a dictionary conforming to the DataSourceModel.

    Examples:
      Create and validate a new `DataSourceDefinition` as follows:

      ```python
      import whyqd as qd

      datasource = qd.DataSourceDefinition()
      datasource.derive_model(source=DATASOURCE_PATH, mimetype=MIMETYPE)
      datasource.save(directory=DIRECTORY)
      datasource.validate()
      ```
    """

    def __init__(self, *, source: Path | str | DataSourceModel | None = None) -> None:
        super().__init__(model_name="data")
        self.data = None
        self.structures = None
        self.set(schema=source)

    @property
    def get(self) -> DataSourceModel | list[DataSourceModel] | None:
        """Get the data source model.

        !!! warning
            If your source data are `Excel`, and that spreadsheet consists of multiple `sheets`, then **whyqd** will
            produce multiple data models which will be returned as a list. Each model will reflect the metadata for
            each sheet.

            As always *look* at your data and test before implementing in code. Each sheet's data source names its
            sheet in `dialect.sheet`.

        Returns:
          Pydantic DataSourceModel as a list, a single, or None
        """
        return self.model

    def set(self, *, schema: Path | str | DataSourceModel | None = None) -> None:
        """Update or create the schema.

        Parameters:
          schema: A dictionary conforming to the DataSourceModel.
        """
        if schema:
            self.structures = None
            self.model = self.definitions.build(kind=DataSourceModel, source=schema, model=self.model)

    def get_data(self, *, refresh: bool = False, sheet: str | None = None) -> pl.DataFrame | None:
        """Get the data source's table as a Polars dataframe, every cell its text, keyed by `__row__`
        (`.to_pandas()` for pandas, with the `pandas` extra).

        Parameters:
          refresh: Force an update of the dataframe if there have been attribute changes.
          sheet: The sheet to get, where the data source is a workbook of several.

        Raises:
          ValueError: For a workbook of several sheets with none named, or a sheet it does not have.

        Returns:
          A dataframe, or none.
        """
        if not self.model:
            return self.data
        model = self.one(sheet=sheet)
        if isinstance(self.model, list):
            return self.reader.get(source=model)
        if refresh or self.data is None or self.data.is_empty():
            self.data = self.reader.get(source=model)
        return self.data

    def one(self, *, sheet: str | None = None) -> DataSourceModel:
        """The data source, or the one of a workbook's several that reads `sheet`.

        Raises:
          ValueError: Where there is none, several and no sheet named, or no such sheet; the last two list the sheets.
        """
        if not self.model:
            raise ValueError("This data source is empty. Derive it first. [whyqd:definition-empty]")
        models = self.model if isinstance(self.model, list) else [self.model]
        by_sheet = {m.dialect.sheet if m.dialect else m.sheet_name: m for m in models}
        if sheet is None and len(models) == 1:
            return models[0]
        if sheet in by_sheet:
            return by_sheet[sheet]
        path = Path(models[0].path).name
        if None in by_sheet:
            raise ValueError(f"`{path}` has no sheets. Remove `sheet`. [whyqd:sheet-unknown]")
        named = f"`{'`, `'.join(by_sheet)}`"
        if sheet is None:
            raise ValueError(
                f"`{path}` has {len(models)} sheets: {named}. Specify one as `sheet`. [whyqd:sheet-several]"
            )
        raise ValueError(f"`{path}` has no sheet `{sheet}`. Its sheets are {named}. [whyqd:sheet-unknown]")

    def structure(self) -> list[DataStructureModel]:
        """The structure of the source data, one for each sheet: the sheet, its header, and its rows and
        columns as the file and as whyqd number them, to compare with another application showing the same file.

        Examples:
          ```python
          datasource.derive_model(source="rates.xlsx", mimetype="xlsx", dialect={"skipRows": 3})
          structure = datasource.structure()[0]
          str(structure.rows), str(structure.index), str(structure.letters)  # ("5:268", "0:263", "A:BL")
          ```
        """
        if self.structures is None:
            models = self.model if isinstance(self.model, list) else [self.one()]
            self.structures = [self.reader.get_structure(source=m) for m in models]
        return self.structures

    def row_index(self, *, rows: str, sheet: str | None = None) -> list[int]:
        """The row indexes of rows named as the file numbers them, for a crosswalk action such as `DELETE_ROWS`.

        Parameters:
          rows: Rows as a spreadsheet numbers and writes them, from 1, both ends of a range included: `1:15,145:181`.
            A text file's are its lines.
          sheet: The sheet, where the data source is a workbook of several.

        Raises:
          ValueError: For anything but rows, or a row the table does not hold, its header's among them.

        Examples:
          ```python
          indexes = datasource.row_index(rows="1:15,145:181")
          crosswalk.actions.add(term=f"DELETE_ROWS < {indexes}")
          ```
        """
        _, places, place = self.reader.placed_table(source=self.one(sheet=sheet))
        return self.reader.tables.address.row_index(rows=rows, places=places, place=place)

    def column_names(self, *, letters: str, sheet: str | None = None) -> list[str]:
        """The names of columns given by their letters, for a crosswalk action.

        Parameters:
          letters: Columns as a spreadsheet writes them, both ends of a range included: `E:BL`, or `A,C:F`.
          sheet: The sheet, where the data source is a workbook of several.

        Raises:
          ValueError: For anything but letters, or a column the table does not have.

        Examples:
          ```python
          years = datasource.column_names(letters="E:BL")
          crosswalk.actions.add(term=f"PIVOT_LONGER > ['year', 'values'] < {years}")
          ```
        """
        names = [c.name for c in self.one(sheet=sheet).columns]
        return self.reader.tables.address.columns(letters=letters, names=names)

    def show(
        self,
        *,
        rows: str | None = None,
        index: str | None = None,
        letters: str | None = None,
        sheet: str | None = None,
    ) -> ShownModel:
        """Rows of the data source as whyqd reads them, each with both its numbers, to check against another
        application showing the same file.

        Parameters:
          rows: Rows as the file numbers them, from 1: `5:8,12`. Give this or `index`.
          index: Rows as a crosswalk action numbers them, from 0 after the header: `3:6`.
          letters: The columns to show, by their letters: `A:D`. By default, every one.
          sheet: The sheet, where the data source is a workbook of several.

        Raises:
          ValueError: Unless exactly one of `rows` and `index` is given, or for a row or column the table does not have.
        """
        if (rows is None) == (index is None):
            raise ValueError(
                (
                    "Specify the rows to show only once: by row number, in `rows`, or by row index, in `index`. "
                    "[whyqd:rows-numbering]"
                )
            )
        source = self.one(sheet=sheet)
        table, places, place = self.reader.placed_table(source=source)
        address = self.reader.tables.address
        if index is None:
            chosen = address.row_index(rows=rows, places=places, place=place)
        else:
            chosen = address.checked(index=index, height=table.height)
        every = [c.name for c in source.columns]
        names = every if letters is None else address.columns(letters=letters, names=every)
        held, cells = places[chosen], table.select(names)[chosen]
        return ShownModel(
            name=source.name,
            place=place,
            letters=[address.letters(column=every.index(name)) for name in names],
            columns=names,
            rows=[
                ShownRowModel(rows=SpanModel(first=first, last=last), index=key, cells=list(row))
                for key, (first, last), row in zip(chosen, held.iter_rows(), cells.iter_rows(), strict=True)
            ],
        )

    def derive_model(
        self,
        *,
        source: Path | str,
        mimetype: str | MimeType,
        dialect: DialectModel | dict | list[DialectModel | dict] | None = None,
        names: list[str] | dict[str, list[str]] | None = None,
        sheet: str | None = None,
        **settings: object,
    ) -> DataSourceModel | list[DataSourceModel]:
        """Derive a data source from a file, or one a sheet from a workbook. Every cell is read as its text.

        Parameters:
          source:  Source filename.
          mimetype:  **whyqd** supports `xls`, `xlsx`, `csv`, `parquet` and `feather`.
          dialect: How the file is written, so it can be read: the dialect of CSV on the Web, as `DialectModel`
                   describes it. Undeclared, each setting takes its default; a CSV's encoding, undeclared, is settled by
                   whyqd's ladder and recorded. For a workbook, a list, each naming its `sheet`, or one a sheet in
                   order.
          names: One name per column, for a file with no header row or a header over several rows; for a workbook, a
                 mapping of sheet to names. Names past the file's last filled column are added as empty columns;
                 columns past the last name are named by position, with a warning.
          sheet: For a workbook, the one sheet to derive, `dialect` and `names` then its own. No other sheet is read.
          settings: An error, naming the dialect: `header` and pandas' keywords are no longer read.

        Returns:
          The data source, or one a sheet of a workbook.
        """
        self.model, table, self.structures = self.reader.derive_data_model(
            source=source, mimetype=mimetype, dialect=dialect, names=names, sheet=sheet, **settings
        )
        # Held so the first `get_data` need not read the file again
        self.data = None if isinstance(self.model, list) else table
        return self.model

    def diagnose(
        self,
        *,
        source: Path | str,
        mimetype: str | MimeType,
        dialect: DialectModel | dict | None = None,
        propose: bool = False,
        schema: SchemaDefinition | None = None,
    ) -> list[ReportModel]:
        """How whyqd read a file and what it found there, to review before going on. Nothing is applied, and this
        definition does not change: declare what you decide in `derive_model`'s `dialect`.

        With a `schema`, the report also reads each field it declares, so a declaration can be checked before any
        crosswalk exists. A cell that does not fit is an error here, and stops nothing.

        A report says which setting took which value, and whether you declared it. An error is a file that cannot be
        read as written, or was read with a loss; a fact is something the file holds, with no claim of what it means,
        for the crosswalk to act on. A file that cannot be read gives a report saying why, rather than raising.

        Parameters:
          source:  Source filename.
          mimetype:  **whyqd** supports `xls`, `xlsx`, `csv`, `parquet`, `feather`, and, with its extra, `pdf`.
          dialect: How the file is written, as in `derive_model`. For a workbook, one naming its `sheet` reports on that
                   sheet alone; otherwise each sheet reads by it, and has its own report.
          propose: Also propose settings that would read past an error, and the policy that corrects a column's swapped
                   dates, each with its evidence.
          schema: A source schema whose declared fields to read against the file.

        Returns:
          One ReportModel, or one a sheet of a workbook.

        Examples:
          ```python
          import whyqd as qd

          report = qd.DataSourceDefinition().diagnose(source=DATASOURCE_PATH, mimetype=MIMETYPE)[0]
          print(report.preview)
          for finding in report.findings:
              print(finding)
          ```
        """
        reports = self.reader.diagnose(source=source, mimetype=mimetype, dialect=dialect, propose=propose)
        if schema is not None:
            names = {field.name for field in schema.fields.get_all()}
            for report in reports:
                # The schema's own read says whether a field of its is still to be corrected
                report.findings = [found for found in report.findings if found.field not in names]
                report.findings += self.reader.schema_findings(
                    source=source, mimetype=mimetype, dialect=dialect, sheet=report.sheet, schema=schema
                )
                warned = {found.field for found in report.findings}
                report.proposals = [p for p in report.proposals if p.field not in names or p.field in warned]
        return reports

    def validate(self) -> bool:
        """Verify the source data against the data source's checksum.

        A checksum of the table as 1.x read it (`table-1x`) verifies through 1.x's own read, which needs the
        `verify-1x` extra. Once it verifies, the `fp0` of what its dialect reads and the file's byte hash are added
        beside it. A data source without one verifies by its byte hash, else by `fp0`, warning that the file was saved
        again with no cell changed.

        Raises:
          ImportError: If a 1.x checksum needs verifying and the `verify-1x` extra is not installed.
          ValueError: If the file is not the one the data source was derived from, or there is no model.

        Returns:
          True if every data source verifies.
        """
        if not self.model:
            raise ValueError(
                (
                    "This data source is empty, so there is nothing to validate. Derive it first. "
                    "[whyqd:definition-empty]"
                )
            )
        models = self.model if isinstance(self.model, list) else [self.model]
        for m in models:
            self.reader.verify(source=m)
            if m.get_checksum(ChecksumContent.TABLE_1X) is not None:
                m.checksums += self.reader.checksums_beside_1x(source=m)
        return True

    def get_citation(self) -> dict[str, str | dict[str, str]] | list[dict[str, str | dict[str, str]]]:
        """Get the citation as a dictionary, or one a cited sheet of a workbook.

        Raises:
          ValueError: If no citation has been declared or the build is incomplete.

        Returns:
          A dictionary conforming to the CitationModel, or a list of them.
        """
        if not isinstance(self.model, list):
            return super().get_citation()
        return [
            m.citation.model_dump(by_alias=True, exclude_defaults=True, exclude_none=True)
            for m in self.model
            if m.citation
        ]

    def set_citation(self, *, citation: CitationModel, index: int | None = None) -> None:
        """Update or create the citation.

        Parameters:
          citation: A dictionary conforming to the CitationModel.
          index: For a workbook, the sheet to cite, counted from 0; by default, every sheet.
        """
        # Create a temporary CitationModel
        if not isinstance(self.model, list):
            super().set_citation(citation=citation)
        elif index is not None:
            self.model[index].citation = self.definitions.build(
                kind=CitationModel, source=citation, model=self.model[index].citation
            )
        else:
            for index in range(len(self.model)):
                self.model[index].citation = self.definitions.build(
                    kind=CitationModel, source=citation, model=self.model[index].citation
                )

    def get_json(self, hide_uuid: bool = False, format: str | None = None) -> Json | list[Json] | None:
        """Get the json model, or one per sheet.

        Parameters:
          hide_uuid: Hide all UUIDs in the nested JSON output. Mostly useful for validation assertions where the only
                     differences between sources are the UUIDs.
          format: The definition format to write, one of `settings.FORMAT_VERSIONS` (`whyqd.config.settings`).
                  Defaults to the current one.

        Returns:
          Json-conforming output, a list of them, or None.
        """
        if not isinstance(self.model, list):
            return super().get_json(hide_uuid=hide_uuid, format=format)
        formats = self.definitions.formats
        return [formats.dumps(formats.write(model=m, format=format, hide_uuid=hide_uuid)) for m in self.model]

    def save(
        self,
        directory: str | None = None,
        filename: str | None = None,
        created_by: str | None = None,
        hide_uuid: bool = False,
        format: str | None = None,
        path: Path | str | None = None,
    ) -> bool:
        """Save model as a json file.

        Parameters:
          directory:  Defaults to working directory
          filename:  Defaults to model name
          created_by:  Declare the model creator/updater
          hide_uuid:  Hide all UUIDs in the nested JSON output.
          format: The definition format to write, one of `settings.FORMAT_VERSIONS` (`whyqd.config.settings`).
                  Defaults to the current one.
          path: The file to write, exactly as named, in place of `directory` and `filename`; for one sheet alone.

        Raises:
          ValueError: For a `path` and a workbook of several sheets, each of which is a file of its own.

        Returns:
          Boolean True if saved.
        """
        if path is not None or not isinstance(self.model, list):
            model = self.one()
            if not filename:
                filename = "".join(model.name.split(".")[:-1] + [f".{self.model_name}"])
            return super().save(
                directory=directory,
                filename=filename,
                created_by=created_by,
                hide_uuid=hide_uuid,
                format=format,
                path=path,
            )
        directory = self.definitions.directory(directory)
        stem = filename.removesuffix(f".{self.model_name}") if filename else None
        for model, text in zip(self.model, self.get_json(hide_uuid=hide_uuid, format=format), strict=True):
            root, _, sheet = model.name.partition(DataSourceModel.SHEET_JOIN)
            name = f"{stem or root.rsplit('.', 1)[0]}-{sheet}.{self.model_name}"
            self.definitions.save(text=text, path=directory / name)
        return True
