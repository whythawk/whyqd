# Loading a file

Found as a file is read into a data source: its encoding, sheets, header, rows, and columns, and what `diagnose` reports of it.

## `encoding-unknown`

The encoding is not one whyqd decodes; declare one it does, or none.

## `encoding-replaced`

Bytes the declared encoding cannot decode read as U+FFFD, with the count and commonest bytes; declare the file's own encoding.

## `csv-character`

`delimiter` or `quoteChar` is not one character.

## `file-unreadable`

The file is not a sound workbook, Parquet, Feather, or PDF, whichever it was declared; check its format, or ask its owner for a sound copy.

## `csv-quote`

The file cannot be read from a line, the parser's reason given; a quote that is text wants `quoteChar` null, and a backslash before a quote `doubleQuote` false.

## `sheet-unknown`

The workbook has no such sheet; its sheets named. Or a sheet named for a file that has none.

## `sheet-several`

The workbook has several sheets; they are listed, and one is to be named.

## `rows-form`

The text does not name rows, or columns by their letters; the form shown.

## `columns-form`

The text does not name rows, or columns by their letters; the form shown.

## `rows-absent`

A row, key, or column the table does not hold; those it holds given.

## `columns-absent`

A row, key, or column the table does not hold; those it holds given.

## `rows-numbering`

Rows are named once, by `rows` or by `keys`.

## `duration-range`

A sheet's row holds a duration too large to read; change that cell's format to a number and derive from that copy.

## `arrow-type`

A column holds a type whyqd has no text for.

## `pdf-extra`

Reading a PDF needs `whyqd[pdf]`.

## `pdf-scan`

The PDF holds images, no text; recognise its text first.

## `pdf-pages`

`pages` is malformed, or names a page the PDF does not have.

## `header-past-end`

`skipRows` and `headerRowCount` pass every row.

## `names-short`

A warning: `names` gives fewer names than the table has columns, so the rest are named by position; check the list. More names than columns are empty columns, with no message.

## `header-names`

A header over several rows needs `names`.

## `record-overflow`

A row holds values past the fields `rowsPerRecord` declares for it.

## `record-short`

The file ends inside a record; check its end, or declare `rowsPerRecord` again.

## `source-missing`

No file at the path, for a derive and the 1.x read alike.

## `dialect-unknown`

A setting no dialect has; the dialect's settings named.

## `attributes-1x`

A 1.x data source read with pandas' settings; derive it again with a dialect.

## `format-unknown`

A format whyqd does not read, by name, media type, or the ending of a file's name; those it reads named.

## `get-settings`

A setting passed to `get`; derive with a dialect, then get by the model.

## `derive-settings`

`header` or a pandas keyword; declare a dialect and names.

## `names-by-sheet`

A workbook of several sheets needs `names` by sheet.

## `dialects-count`

Settings that name no sheet, for a workbook of several, the sheets listed; specify one as `sheet`, or settings for each.

## `dialects-named`

A workbook's dialects, some naming a `sheet` and some not; name every one's, or none.

## `sheet-given`

A dialect or names given for a sheet the workbook does not have.

## `rows-renumbered`

A 1.x data source reads as a different number of rows, so its rows are numbered differently.

## `checksum-none`

No checksum whyqd can verify; derive the data source again.

## `source-changed`

The cells of the file, or of the sheet its dialect names, are not those its data source was derived from, or, for a 1.x checksum, its table is not the one 1.x read; a `ValueError`; find that file, or derive again from this one.

## `source-saved-again`

The file's bytes differ but the cells (`fp0`) of it, or of the sheet its dialect names, do not, so it verifies.

## `blank-rows`

Lines or rows that hold nothing.

## `blank-columns`

Columns inside the grid that hold nothing.

## `hidden-sheet`

The publisher hid this sheet, which is read like any other.

## `merged-range`

Merged cells: the first of each holds its value, and the rest read as empty.

## `error-cells`

Error cells, each read as its code.

## `diagnose-extra`

Proposing an encoding needs `whyqd[diagnose]`; a finding only where one would be proposed.

## `shown-differs`

A workbook column's number format makes Excel show its cells other than whyqd reads them: the code, the count, the first cell, and what Excel shows.
