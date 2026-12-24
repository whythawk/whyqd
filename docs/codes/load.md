---
title: Loading a file
summary: The codes whyqd reports as it opens a file into a data source, as it validates that file later, and as it diagnoses one.
authors:
  - Gavin Chait
tags: codes, errors, warnings, data source, dialect, import
---
# Loading a file

These codes are reported as a file is opened into a data source, by `derive_model` or `whyqd source derive`; as it is
validated again later; and as `diagnose` reports what it contains. Most mean the file opens other than you expected,
and a setting corrects it: [Import source data](../workflow/import.md#find-the-setting-for-what-you-see) lists each.
A setting is a key of `dialect` in Python, and an option of the same name at the command line, such as `skipRows` and
`--skip-rows`.

## Opening the file

### `source-missing`

There is no file at the path given. The path is read from the folder you are working in, unless it is absolute. A
saved data source records its file's path, so this is also what you see when the file has moved since: give its
new path, or work from the folder the path is relative to.

### `format-unknown`

**whyqd** cannot tell the file's format from the end of its name, or does not read the format named. Specify it, as
`mimetype` in Python or `--format` at the command line: one of `csv`, `xlsx`, `xls`, `parquet`, `feather`, or `pdf`.
A text file with any character between its cells is a `csv`.

### `file-unreadable`

The file is not what its format says: a workbook that does not open as one, or a Parquet, Feather, or PDF file that is
damaged. A file saved under the wrong ending, such as a CSV named `.xlsx`, is one case. Check what it is, and if it
is damaged, ask its publisher for a copy that opens.

### `encoding-unknown`

The `encoding` specified is not one **whyqd** decodes. The message lists those it does. Specify one of them, or none,
and **whyqd** finds it: by a byte-order mark, then by trying UTF-8 and then `windows-1252`. How a file's encoding is
found: [Text that looks wrong](../strategies/files.md#text-that-looks-wrong).

### `encoding-replaced`

A warning. Some of the file's bytes are not characters of the encoding specified, so each was replaced by `�`. The
message counts them, and names the most common with the line each first appears on. The file is almost always in
another encoding, most often `windows-1252`, which Excel uses to save a CSV: specify that one. `diagnose`, with
`--propose`, proposes one from the bytes themselves.

### `diagnose-extra`

Proposing an encoding needs a package that **whyqd** installs only with its `diagnose` extra:
`pip install whyqd[diagnose]`. Without it, everything else is diagnosed, and no encoding is proposed.

### `csv-character`

`delimiter` or `quoteChar` is more than one character, or none. Each must be one: `;`, `|`, or `\t` for a tab. For a
file with no quoting, specify `quoteChar` as null (`--quote-char null`), not as an empty text.

### `csv-quote`

The CSV cannot be read from the line the message names, as a quote there does not open or close a cell as the
settings specify. The message reports which of two cases it looks like:

| What the line contains | Specify |
|---|---|
| A quotation mark that is only text, as in `5" floppy` | `quoteChar` null: `--quote-char null` |
| `\"`, a quotation mark inside a cell, escaped by a backslash | `doubleQuote` false: `--no-double-quote` |

### `arrow-type`

A column of a Parquet or Feather file contains a type **whyqd** cannot convert to text, such as a nested structure.
Every value is opened as text, so the column must be one of text, numbers, booleans, or dates. Save it again so, from
the application that wrote it.

### `duration-range`

A workbook's cell, in the sheet and row named, is formatted as a duration too large to read. Change that cell's
format to a number in a copy of the workbook, and derive from that copy, keeping the original as the source data.

## Sheets

A workbook's sheets are each a source of their own.

### `sheet-several`

The workbook has several sheets, and none was specified. The message lists them. Specify one, as `sheet` in Python or
`--sheet` at the command line, or derive every sheet at once by `--all-sheets`. A source schema is derived from one
sheet: in Python, `datasource.get[0]`, or the sheet you mean.

### `sheet-unknown`

The workbook has no sheet of that name: the message lists those it has, spelt as the workbook spells them. Or a sheet
was specified for a file that has none, such as a CSV: remove it.

### `names-by-sheet`

`names` is one list for a workbook of several sheets. Specify a list for each sheet, by its name:
`{"Sheet1": [...], "Sheet2": [...]}`.

### `dialects-count`

Settings were specified for fewer sheets than the workbook has, and none names its sheet. Specify the one sheet, as
`sheet`, or settings for every sheet, in order.

### `dialects-named`

Some of a workbook's dialects specify their `sheet`, and some do not, so **whyqd** cannot tell which is for which.
Specify every dialect's `sheet`, or none.

### `sheet-given`

A dialect or a list of `names` is specified for a sheet the workbook does not have. The message lists the sheets it
has.

## The header and the records

### `header-past-end`

`skipRows` and `headerRowCount` together pass every row, so there is no data. Count again the rows above the header,
which the command line shows as row numbers as a spreadsheet shows them, and specify the row on which the header
starts.

### `header-names`

A header over several rows (`headerRowCount` greater than 1) cannot give each column one name, so specify them: a
list of `names` in Python, or a `--name` for each column at the command line, in order.

### `names-short`

A warning. `names` has fewer names than the file has columns, so the rest are named by position, as `column_7`. Check
the list against the file: a name may be missing in the middle, which moves every name after it onto the wrong column.
Specify one for each column, in order.

### `record-overflow`

`rowsPerRecord` specifies how many cells each row of a record contains, and a row named in the message contains more.
A record has most often lost or gained a row there, so that every record after it is misaligned. Check the file at
that row; if the error is in the file, raise it with its publisher.

### `record-short`

The file ends part of the way through a record: its last record has fewer rows than `rowsPerRecord` specifies. Check
the file's end, which may have been cut short, or correct `rowsPerRecord`.

### `dialect-unknown`

A setting given in `dialect` is not one by which **whyqd** opens a file. The message lists those that are. A setting
spelt as pandas spells it, such as `header`, is the most common case: [Find the setting for what you
see](../workflow/import.md#find-the-setting-for-what-you-see).

## PDFs

Reading a PDF is experimental, and [can lose text](../strategies/files.md#a-pdf-is-not-a-table).

### `pdf-extra`

Reading a PDF needs packages that **whyqd** installs only with its `pdf` extra: `pip install whyqd[pdf]`.

### `pdf-scan`

The pages have no text, only images: the PDF is a scan. **whyqd** reads the text a PDF contains, and does not
recognise it in an image. Ask the publisher for the file it was printed from, or recognise its text first (OCR), with
the scan remaining the source data.

### `pdf-pages`

`pages` is not written as page numbers, or names a page the PDF does not have. Pages are counted from 1, as `5-7`, or
`1,3,5-7`.

## Showing rows and columns

When you show a data source's rows, by `get` and `show` in Python or `whyqd source show`, you name them.

### `rows-numbering`

Rows were named both by row number and by row index, or by neither. Name them one way: by row number, from 1 as a
spreadsheet shows them (`rows`, `--rows 5:8`), or by row index, from 0 after the header, as an action names them
(`index`, `--index 3:6`).

### `rows-form`

The text does not name rows. Write a row, or a range, several joined by commas: `5:8,12`.

### `columns-form`

The text does not name columns by their letters. Write a column's letters, or a range, several joined by commas:
`A:C,F`.

### `rows-absent`

A row asked for is past the table's end. The message names the rows it has.

### `columns-absent`

A column asked for is past the table's last, or, for `whyqd source values`, there is no column of that name. The
message names the columns it has; a name must be spelt as the data source spells it, which `whyqd source show`
prints.

## Validating the file

A data source has a checksum of its file, so it can be validated as the file it was derived from: [Validate that the
file is unchanged](../workflow/import.md#validate-that-the-file-is-unchanged).

### `source-changed`

The file's cells are not those its data source was derived from, or, for a workbook, those of the sheet its dialect
names. Some value has changed, been added, or been removed. Find the original file; or, if this one is meant to
replace it, derive the data source again from this one, and check the crosswalk against it before you transform it.
The command line exits with 4, as for every file that is not the one recorded.

### `source-saved-again`

A warning: the file's bytes differ from those recorded, but its cells do not, so it validates. This is a file opened
and saved again, as a spreadsheet application does even when nothing is changed.

### `checksum-none`

The data source records no checksum **whyqd** can validate the file by, as a data source written by hand, or edited,
may not. Derive the data source again to create one.

## Data sources from 1.x

### `attributes-1x`

A 1.x data source was read with pandas' settings, such as `header`, which **whyqd** no longer reads. Derive it again
with a `dialect`.

### `derive-settings`

`header`, or another of pandas' settings, was passed to `derive_model`. Specify how the file is written in `dialect`,
and its column names in `names`. Replace `sheet_name` with `sheet`.

### `get-settings`

A setting was passed to `get`, which takes none now. Derive the data source with a `dialect`, then get it by its
model.

### `rows-renumbered`

A warning. A 1.x data source opens with a different number of rows than 1.x read, so its rows are numbered
differently, and any saved action that names rows, such as `DELETE_ROWS`, may name the wrong ones. Check each such
action against the rows as they are now shown.

## What `diagnose` reports

These are facts: what the file contains, with nothing wrong in reading it. Each is for a crosswalk to act on, or for
you to know.

### `blank-rows`

Rows, or lines of a CSV, that contain nothing. They open as rows, so they are counted in the row indexes. Leave them
out with `skipBlankRows` (`--skip-blank-rows`), or remove them in the crosswalk: [Remove what is not
data](../strategies/tidying.md#remove-what-is-not-data).

### `blank-columns`

Columns inside the table that contain nothing, often a spacer between groups of columns. A crosswalk that does not use
them leaves them out.

### `hidden-sheet`

The workbook's publisher has hidden this sheet. **whyqd** opens it like any other, so check whether it is meant to be
read: it may be a lookup or an old copy.

### `merged-range`

These cells are merged. The first of each range contains its value, and the rest are empty, so a heading merged across
several columns names only the first.

### `error-cells`

These cells contain an error of the spreadsheet's, such as `#N/A` or `#DIV/0!`. Each opens as the text of its code, so
they are values to plan for when you specify a column's type.

### `shown-differs`

A column's number format makes Excel show its cells otherwise than **whyqd** reads what is stored: a date stored as a
number, or a figure rounded for display. The message names the format, how many cells it covers, and the first.
**whyqd** reads what is stored: [What a spreadsheet shows, and what it
stores](../strategies/files.md#what-a-spreadsheet-shows-and-what-it-stores).
