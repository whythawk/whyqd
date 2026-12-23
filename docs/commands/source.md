<!-- Written by `python -m tools.command_pages` from each command's help: change the help, then run it again. -->
# `whyqd source`

Derive a data source from a file, report its structure, and validate that the file is unchanged.

## `source derive`

Derive a data source from FILE, report its structure, and save it.

For each sheet, it prints the header, the row numbers as a spreadsheet shows them, the row indexes a crosswalk
action uses for the same rows, and the column letters. Compare them with the file open in another application, and
specify whatever differs, such as `--skip-rows 3`.

A workbook of several sheets needs `--sheet` or `--all-sheets`. Without either, its sheets are listed and nothing is
saved. The data source is saved in the current folder, as FILE's name ending in `.data`, unless `--output` specifies
another.

```text
whyqd source derive [OPTIONS] FILE
```

| Option | |
|---|---|
| `--all-sheets` | Save a data source for every sheet, each opened with the default settings. |
| `--name TEXT` | A column's name, to replace the one in the header. Repeat the option for each. |
| `--sheet TEXT` | The sheet to open, in a workbook of several. |
| `--format [csv|feather|parquet|pdf|xls|xlsx]` | The file's format, if its name does not indicate it. |
| `--encoding TEXT` | The file's encoding, as the WHATWG Encoding Standard names it. |
| `--delimiter TEXT` | The character between cells. `\t` is a tab. |
| `--quote-char TEXT` | The character that quotes a cell; `null` for none. |
| `--double-quote / --no-double-quote` | A quote inside a quoted cell is doubled; if false, escaped by `\`. |
| `--skip-rows INTEGER` | Rows before the header, or before the data where there is no header. |
| `--header-row-count INTEGER` | Header rows; `0` if the file has none. |
| `--skip-blank-rows / --no-skip-blank-rows` | Leave out blank rows. By default a blank row is a row. |
| `--trim [both|start|end]` | Strip whitespace around each cell. |
| `--rows-per-record NUMBERS` | The fields in each row of one record, header included, if a record spans several rows: `[47, 1]` is 47 fields on the first row and 1 on the next. Absent if a record is one row. |
| `--cells [lines|text]` | How a PDF's cells are found: by its ruled lines (`lines`), or by the position of its text (`text`). By default, `lines` if its ruled lines form a table, else `text`. |
| `--pages TEXT` | The PDF pages that contain the table, counted from 1: `5-7`, or `1,3,5-7`. Absent for every page. |
| `--columns NUMBERS` | The left edge of each of a PDF table's columns, in points from the page's left, if its cells are found by `text` and the words do not show the columns. |
| `--output FILE` | The file to save, exactly as named. |
| `--replace` | Overwrite an existing file. |

## `source show`

Show rows of DATA, a saved data source, each with its row number and its row index. Prints cells of the data.

Specify the rows by `--rows` or by `--index`, but not both. `--rows` takes row numbers, counted from 1 as a
spreadsheet shows them. `--index` takes row indexes, counted from 0 after the header.

```text
whyqd source show [OPTIONS] DATA
```

| Option | |
|---|---|
| `--rows TEXT` | Row numbers, from 1 as a spreadsheet shows them, such as `5:8,12`. |
| `--index TEXT` | Row indexes, from 0 after the header, such as `3:6`. |
| `--columns TEXT` | Column letters, such as `A:D`. Every column by default. |

## `source values`

Show the distinct values of COLUMN, and how many cells contain each, the most common first. Prints cells of the
data.

DATA is a saved data source, and COLUMN is a column's name.

```text
whyqd source values [OPTIONS] DATA COLUMN
```

| Option | |
|---|---|
| `--matching TEXT` | Show only those containing this text, in upper or lower case. |
| `--limit INTEGER RANGE` | The maximum number to show. [default: 100; x>=1] |

## `source diagnose`

Report every error and warning found in opening FILE, and save nothing.

An error means that the file cannot be read as it is written, or that something was lost in reading it. A warning
describes values that may be wrong in the file itself, to check with its publisher. A fact describes something the
file contains, for a crosswalk to act on. Prints cells of the data where a report needs
them: the first number or date in a column that a spreadsheet shows differently from how it is stored, and, with
`--propose`, the evidence for a setting.

```text
whyqd source diagnose [OPTIONS] FILE
```

| Option | |
|---|---|
| `--propose` | Also propose settings that would correct an error, and the command that would correct a column of swapped dates, where SCHEMA is the source schema. None is applied. |
| `--preview` | Also show the file's first and last rows. Prints cells of the data. |
| `--sheet TEXT` | The sheet to open, in a workbook of several. |
| `--format [csv|feather|parquet|pdf|xls|xlsx]` | The file's format, if its name does not indicate it. |
| `--encoding TEXT` | The file's encoding, as the WHATWG Encoding Standard names it. |
| `--delimiter TEXT` | The character between cells. `\t` is a tab. |
| `--quote-char TEXT` | The character that quotes a cell; `null` for none. |
| `--double-quote / --no-double-quote` | A quote inside a quoted cell is doubled; if false, escaped by `\`. |
| `--skip-rows INTEGER` | Rows before the header, or before the data where there is no header. |
| `--header-row-count INTEGER` | Header rows; `0` if the file has none. |
| `--skip-blank-rows / --no-skip-blank-rows` | Leave out blank rows. By default a blank row is a row. |
| `--trim [both|start|end]` | Strip whitespace around each cell. |
| `--rows-per-record NUMBERS` | The fields in each row of one record, header included, if a record spans several rows: `[47, 1]` is 47 fields on the first row and 1 on the next. Absent if a record is one row. |
| `--cells [lines|text]` | How a PDF's cells are found: by its ruled lines (`lines`), or by the position of its text (`text`). By default, `lines` if its ruled lines form a table, else `text`. |
| `--pages TEXT` | The PDF pages that contain the table, counted from 1: `5-7`, or `1,3,5-7`. Absent for every page. |
| `--columns NUMBERS` | The left edge of each of a PDF table's columns, in points from the page's left, if its cells are found by `text` and the words do not show the columns. |

## `source validate`

Validate that the file DATA references is the one it was derived from, by its checksum.

If the file differs, the command fails with exit code 4. If it was saved again with no cell changed, it is valid,
with a warning.

```text
whyqd source validate [OPTIONS] DATA
```
