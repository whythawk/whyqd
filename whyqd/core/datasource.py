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
    """Define a data source: a file's path, its columns, how it is written, and a checksum that identifies it.

    whyqd opens the file as it is, every value as text, and never changes it.
    [Import source data](../workflow/import.md) describes how to find the settings a file needs.

    Parameters:
      source: A saved data source's path, a dictionary conforming to the
        [DataSourceModel][whyqd.models.DataSourceModel], or the model.

    Examples:
      Every example on this page uses `world_bank.xlsx`, from [Import source data](../workflow/import.md). Its first
      sheet has a title above the header, which is on row 4.

      ```python
      import whyqd as qd

      datasource = qd.DataSourceDefinition()
      datasource.derive_model(
          source="world_bank.xlsx", mimetype="xlsx", sheet="Data", dialect={"skipRows": 3}
      )
      ```
    """

    def __init__(self, *, source: Path | str | DataSourceModel | None = None) -> None:
        super().__init__(model_name="data")
        self.data = None
        self.structures = None
        self.set(schema=source)

    def __repr__(self) -> str:
        """Return the definition's kind and name, or the name of each of several sheets."""
        if not isinstance(self.model, list):
            return super().__repr__()
        return f"{self.model_name.title()}: `{'`, `'.join(model.name for model in self.model)}`"

    @property
    def describe(self) -> dict[str, None] | list[dict[str, None]] | None:
        """The data source's `name`, `title`, and `description`, as a dictionary, or a list of them for several sheets."""
        if not isinstance(self.model, list):
            return super().describe
        return [{"name": m.name, "title": m.title, "description": m.description} for m in self.model]

    @property
    def get(self) -> DataSourceModel | list[DataSourceModel] | None:
        """The data source's model, or `None` if you have not derived or set one.

        !!! warning
            If you derive a workbook of several sheets without specifying one, this is a list, with a model for each
            sheet. Each model's `dialect.sheet` is the name of its sheet. As always, *look* at your data, and test
            before implementing in code.
        """
        return self.model

    def set(self, *, schema: Path | str | DataSourceModel | None = None) -> None:
        """Import a saved data source, or update this one.

        Parameters:
          schema: A saved data source's path, a dictionary conforming to the
            [DataSourceModel][whyqd.models.DataSourceModel], or the model. It must have every field the model requires,
            even to update another.
        """
        if schema:
            self.structures = None
            self.model = self.definitions.build(kind=DataSourceModel, source=schema, model=self.model)

    def get_data(self, *, refresh: bool = False, sheet: str | None = None) -> pl.DataFrame | None:
        """Return the source data as a Polars dataframe, every value as text.

        The first column, `__row__`, is each row's index, counted from 0 after the header. Call `.to_pandas()` on the
        result for a pandas dataframe, which needs the `pandas` extra.

        Parameters:
          refresh: Open the file again, instead of returning the data already in memory.
          sheet: The name of the sheet, if the data source has several.

        Returns:
          The dataframe, or `None` if there is no data source yet.

        Raises:
          ValueError: If the data source has several sheets and you do not specify one, or it has no such sheet.

        Examples:
          ```python
          df = datasource.get_data()
          print(df.select("__row__", "Country Name", "1960").head(3))
          ```

          ```text
          shape: (3, 3)
          ┌─────────┬──────────────┬────────┐
          │ __row__ ┆ Country Name ┆ 1960   │
          │ ---     ┆ ---          ┆ ---    │
          │ u32     ┆ str          ┆ str    │
          ╞═════════╪══════════════╪════════╡
          │ 0       ┆ Aruba        ┆ 27526  │
          │ 1       ┆ Afghanistan  ┆ 755836 │
          │ 2       ┆ Angola       ┆ 569222 │
          └─────────┴──────────────┴────────┘
          ```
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
        """Return one data source's model, from a workbook's several if need be.

        Parameters:
          sheet: The name of the sheet, if the data source has several.

        Raises:
          ValueError: If there is no data source, it has several sheets and none is specified, or it has no such sheet.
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
        """Return the structure of each sheet: where its header, rows, and columns are.

        Compare it with the file open in a spreadsheet, to confirm that whyqd has found all of your data.

        Returns:
          A [DataStructureModel][whyqd.models.DataStructureModel] for each sheet. Its `rows` are row numbers, as a
          spreadsheet shows them, and its `index` is the same rows as whyqd counts them, from 0 after the header.

        Raises:
          ValueError: If there is no data source yet.

        Examples:
          ```python
          (structure,) = datasource.structure()
          print(structure.header, structure.rows, structure.index, structure.letters)
          ```

          ```text
          4:4 5:268 0:263 A:BL
          ```
        """
        if self.structures is None:
            models = self.model if isinstance(self.model, list) else [self.one()]
            self.structures = [self.reader.get_structure(source=m) for m in models]
        return self.structures

    def row_index(self, *, rows: str, sheet: str | None = None) -> list[int]:
        """Convert row numbers to the row indexes that an action such as `DELETE_ROWS` needs.

        Parameters:
          rows: Row numbers, as a spreadsheet shows them, or line numbers in a text file. A range includes both its
            ends: `5:8,12`.
          sheet: The name of the sheet, if the data source has several.

        Returns:
          The row indexes, counted from 0 after the header.

        Raises:
          ValueError: If `rows` is not written as row numbers, or includes a row that is not in the data, such as the
            header.

        Examples:
          ```python
          indexes = datasource.row_index(rows="5:8,12")
          print(f"DELETE_ROWS < {indexes}")
          ```

          ```text
          DELETE_ROWS < [0, 1, 2, 3, 7]
          ```
        """
        _, places, place = self.reader.placed_table(source=self.one(sheet=sheet))
        return self.reader.tables.address.row_index(rows=rows, places=places, place=place)

    def column_names(self, *, letters: str, sheet: str | None = None) -> list[str]:
        """Convert column letters to the column names that an action needs.

        Parameters:
          letters: Column letters, as a spreadsheet shows them. A range includes both its ends: `A,C:F`.
          sheet: The name of the sheet, if the data source has several.

        Returns:
          The columns' names, in the order of `letters`.

        Raises:
          ValueError: If `letters` is not written as column letters, or includes a column that is not in the data.

        Examples:
          ```python
          years = datasource.column_names(letters="E:G")
          print(f"PIVOT_LONGER > ['year', 'population'] < {years}")
          ```

          ```text
          PIVOT_LONGER > ['year', 'population'] < ['1960', '1961', '1962']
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
        """Return the rows you specify, each with its row number and its row index.

        Compare them with the file open in a spreadsheet, to confirm that each row is the one you expect.

        Parameters:
          rows: Row numbers, as a spreadsheet shows them: `5:8,12`. Specify either this or `index`.
          index: Row indexes, as an action uses them, counted from 0 after the header: `0:3,7`.
          letters: The letters of the columns to return: `A:D`. By default, every column.
          sheet: The name of the sheet, if the data source has several.

        Returns:
          The rows, and the columns' names and letters.

        Raises:
          ValueError: If you specify both `rows` and `index`, or neither, or a row or column that is not in the data.

        Examples:
          ```python
          for row in datasource.show(rows="5:6", letters="A:B").rows:
              print(row.rows, row.index, row.cells)
          ```

          ```text
          5:5 0 ['Aruba', 'ABW']
          6:6 1 ['Afghanistan', 'AFG']
          ```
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
        """Derive a data source from a file.

        Parameters:
          source: The file's path, or its address on the web.
          mimetype: The file's format: `csv`, `xls`, `xlsx`, `parquet`, `feather`, or, with the `pdf` extra, `pdf`.
          dialect: How the file is written, such as the rows to skip before its header, as the
            [DialectModel][whyqd.models.DialectModel] describes. If you do not specify a CSV's encoding, whyqd
            determines it, and records how. For several sheets, specify a list, with a dialect for each sheet in order,
            or with each dialect's `sheet`.
          names: A name for each column, if the file has no header, or one that extends over several rows. For several
            sheets, specify a dictionary of names by sheet. An extra name adds an empty column, and a column without
            one is named by its position, with a warning.
          sheet: The name of the one sheet to derive from a workbook. `dialect` and `names` are then for that sheet.
          settings: Not used. Any other setting, such as pandas' `header`, is an error.

        Returns:
          The data source's model, or a list with one for each sheet if a workbook has several and you do not specify
          `sheet`.

        Raises:
          ValueError: If whyqd cannot open the file with these settings.
          TypeError: If you specify any other setting.

        Examples:
          Without a `sheet`, derive every sheet:

          ```python
          workbook = qd.DataSourceDefinition()
          for sheet in workbook.derive_model(source="world_bank.xlsx", mimetype="xlsx"):
              print(sheet.dialect.sheet, len(sheet.columns))
          ```

          ```text
          Data 64
          Metadata - Countries 5
          Metadata - Indicators 4
          ```
        """
        self.model, table, self.structures = self.reader.derive_data_model(
            source=source, mimetype=mimetype, dialect=dialect, names=names, sheet=sheet, **settings
        )
        # So that the first `get_data` does not open the file again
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
        """Report how whyqd opens a file, and what it finds there.

        Nothing is changed, this definition included. Review the report, then specify the settings you decide on in
        `derive_model`.

        A report lists each setting and whether you specified it, a preview of the rows, and its findings. Each finding
        is one of three kinds:

        - An **error** is a problem that stops whyqd opening the file, or that loses some of what it contains.
        - A **warning** is something to check.
        - A **fact** is something in the file that your crosswalk may need to act on, such as a blank row.

        Parameters:
          source: The file's path, or its address on the web.
          mimetype: The file's format: `csv`, `xls`, `xlsx`, `parquet`, `feather`, or, with the `pdf` extra, `pdf`.
          dialect: How the file is written, as in `derive_model`. To report on one sheet of a workbook, specify its
            `sheet`.
          propose: Also propose settings that correct an error, and a policy that corrects swapped dates, each with its
            evidence.
          schema: A source schema, to report each value that cannot be coerced to its field's type.

        Returns:
          A [ReportModel][whyqd.models.ReportModel] for each sheet, or one for a file without sheets. If whyqd cannot
          open the file, the report describes why.

        Raises:
          FileNotFoundError: If there is no such file.
          ValueError: If a setting is invalid, or whyqd does not support the format.

        Examples:
          ```python
          (report,) = datasource.diagnose(
              source="world_bank.xlsx",
              mimetype="xlsx",
              dialect={"sheet": "Data", "skipRows": 3},
          )
          for finding in report.findings:
              print(f"{finding.kind}: {finding.message}")
          ```

          ```text
          fact: Row 3 is blank.
          ...
          ```
        """
        reports = self.reader.diagnose(source=source, mimetype=mimetype, dialect=dialect, propose=propose)
        if schema is not None:
            names = {field.name for field in schema.fields.get_all()}
            for report in reports:
                # A field in the schema is reported by the schema's policy for it, not by the file alone
                report.findings = [found for found in report.findings if found.field not in names]
                report.findings += self.reader.schema_findings(
                    source=source, mimetype=mimetype, dialect=dialect, sheet=report.sheet, schema=schema
                )
                warned = {found.field for found in report.findings}
                report.proposals = [p for p in report.proposals if p.field not in names or p.field in warned]
        return reports

    def validate(self) -> bool:
        """Confirm that the source data have not changed since you derived the data source.

        whyqd compares the file's checksum with the one recorded. If the file has been saved again, but every cell is
        the same, it is valid, with a warning.

        A data source from whyqd 1.x is validated as 1.x did it, which needs the `verify-1x` extra. whyqd then adds
        current checksums, so that once you save it, it no longer needs the extra.

        Returns:
          `True` if the file is the one recorded, or, for several sheets, if every sheet is.

        Raises:
          ValueError: If the file has changed, or there is no data source or no checksum.
          ImportError: If the data source is from whyqd 1.x, and the `verify-1x` extra is not installed.

        Examples:
          ```python
          print(datasource.validate())
          ```

          ```text
          True
          ```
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
        """Return the citation as a dictionary.

        Returns:
          The fields of the [CitationModel][whyqd.models.CitationModel] that have a value. For several sheets, a list
          with one for each sheet that has a citation.

        Raises:
          ValueError: If there is no data source yet, or it has no citation.
        """
        if not isinstance(self.model, list):
            return super().get_citation()
        return [
            m.citation.model_dump(by_alias=True, exclude_defaults=True, exclude_none=True)
            for m in self.model
            if m.citation
        ]

    def set_citation(self, *, citation: CitationModel, index: int | None = None) -> None:
        """Create the citation, or update it.

        **whyqd** is designed to support a research process and ensure citation of the incredible work done by
        research-based data scientists.

        Parameters:
          citation: A dictionary conforming to the [CitationModel][whyqd.models.CitationModel]. It must have an `author`
            and a `title`, even to update another field.
          index: The sheet to cite, counted from 0, if the data source has several. By default, every sheet.

        Raises:
          ValueError: If there is no data source yet, or the citation is invalid.

        Examples:
          ```python
          datasource.set_citation(
              citation={
                  "author": "World Bank",
                  "title": "Urban population",
                  "year": 2020,
                  "licence": "Attribution 4.0 International (CC BY 4.0)",
              }
          )
          print(datasource.get_citation()["author"])
          ```

          ```text
          World Bank
          ```
        """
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
        """Return the data source as JSON, as `save` writes it.

        Parameters:
          hide_uuid: Leave out every UUID, to compare two definitions that differ only by them.
          format: The definition format. Specify `"1.x"` to share the definition with someone who has an older whyqd. By
            default, the current format.

        Returns:
          The JSON as text, a list with one for each of several sheets, or `None` if there is no data source yet.

        Raises:
          ValueError: If whyqd does not recognise `format`, or the definition contains something that format cannot.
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
        """Save the data source as a JSON file, or one for each of several sheets.

        An existing file is overwritten, and a folder that does not exist is created.

        Parameters:
          directory: The folder to save in. By default, `WHYQD_DIRECTORY` if it is set, otherwise the current folder.
          filename: The file's name, to which `.data` is added. By default, the source's name, such as
            `world_bank.data`. For several sheets, each sheet's name is added too, such as `world_bank-Data.data`.
          created_by: Not used, as a data source has no version history.
          hide_uuid: Leave out every UUID.
          format: The definition format. Specify `"1.x"` to share the definition with someone who has an older whyqd. By
            default, the current format.
          path: The file to save, exactly as named, instead of `directory` and `filename`. It is an error for several
            sheets.

        Returns:
          `True` once saved.

        Raises:
          ValueError: If there is no data source to save, you specify `path` for several sheets, whyqd does not
            recognise `format`, or the definition contains something that format cannot.

        Examples:
          ```python
          datasource.save(path="urban_population.data")
          print(qd.DataSourceDefinition(source="urban_population.data").get.path)
          ```

          ```text
          world_bank.xlsx
          ```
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
