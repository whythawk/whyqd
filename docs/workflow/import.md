---
title: Import source data
summary: Open a source as it is, find the setting that corrects whatever opens wrongly, and save a data source that records both.
authors:
  - Gavin Chait
tags: workflow, data source, dialect, import, spreadsheets, csv
---
# Import source data

The world data scientists operate in is far messier than your educators may have led you to believe. The majority of
tabular data are stored in spreadsheets on people's desktop computers, where Excel is both database and dashboard. Such
data are designed, foremost, for presentation.

**whyqd** opens a file as it is, and saves a **data source**: a definition of the file's path, its columns, how it is
written, and a checksum that identifies it. It does not guess. If a file opens wrongly, you specify the setting that
corrects it, and the data source records that setting, so that the same file opens in the same way every time.

!!! danger "Ethics"
    Never perform destructive changes to source data. A **destructive change** is one which is undocumented, and
    therefore unreproducible by others. If you correct a file by hand before you import it, nobody can tell what its
    publisher wrote.

It opens these formats. Specify one by its short name, as `mimetype` in Python, or by `--format` at the command line if
the file's name does not end in it:

| Format | Is |
|---|---|
| `csv` | Any text file with a character between its cells, whatever the character is |
| `xlsx`, `xls` | An Excel workbook. Each sheet is a source of its own |
| `parquet`, `feather` | Files that save each column's type, as **whyqd**'s own output can |
| `pdf` | Tables in a PDF. This is experimental, and [can lose text](../strategies/files.md#a-pdf-is-not-a-table) |

Keep the file open in a spreadsheet or a text editor as you work, so that you can compare it with what **whyqd**
reports.

!!! abstract "To follow the examples"
    Save these two files in one folder, as `world_bank.xlsx` and `reliefs.csv`:

    - [Urban population](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/working_test_world_bank_data.xlsx),
      a World Bank workbook
    - [Business rates reliefs](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/synthetic-layouts/two-line-records.csv),
      six properties published by West Berkshire Council, with dates and contacts that we made up, rearranged to show a
      problem that published files have

## Open the file

Open the World Bank's workbook with no settings:

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="world_bank.xlsx", mimetype="xlsx")
    for sheet in datasource.get:
        print(sheet.dialect.sheet, [column.name for column in sheet.columns][:3])
    ```

    ```text
    Data ['Data Source', 'World Development Indicators', 'Unnamed: 2']
    Metadata - Countries ['Country Code', 'Region', 'IncomeGroup']
    Metadata - Indicators ['INDICATOR_CODE', 'INDICATOR_NAME', 'SOURCE_NOTE']
    ```

=== "Command line"

    ```bash
    whyqd source derive world_bank.xlsx
    ```

    ```text
    Error: `world_bank.xlsx` has 3 sheets: `Data`, `Metadata - Countries`, `Metadata - Indicators`. Specify one as `sheet`. [whyqd:sheet-several]
    Sheet                  Header  Rows   Index  Columns
    Data                   row 1   2:268  0:266  A:BL (64)
    Metadata - Countries   row 1   2:264  0:262  A:E (5)
    Metadata - Indicators  row 1   2:2    0:0    A:D (4)
    ```

=== "Agent"

    **Tell it** about the project, what you need at the end, and what you already find difficult about this file:

    > Use the whyqd command line. Read `whyqd guide` first, before you open any file.
    >
    > I'm building a history of urban populations, and world_bank.xlsx is the first source for it. I have it open in
    > Excel. There are three sheets, and I think I only need the first. How does it open?

    **It should report** each sheet, with the row of its header, and how many rows and columns it has. The agent works
    at the command line, so ask it to show you what **whyqd** printed. It should look like the output in the **Command
    line** tab, here and at every step.

    **Check** the header, rows, and columns against the spreadsheet you have open.

It has three sheets, and the data are in the first. **whyqd** has used row 1 as its header. In the spreadsheet, row 1 is
a title, and the header is on row 4:

![Semi-structured World Bank source data](../images/world-bank-urban-population.jpg)

Specify the sheet, and that three rows come before the header:

=== "Python"

    ```python
    datasource.derive_model(
        source="world_bank.xlsx", mimetype="xlsx", sheet="Data", dialect={"skipRows": 3}
    )
    print([column.name for column in datasource.get.columns][:5])
    datasource.save(path="world_bank.data")
    ```

    ```text
    ['Country Name', 'Country Code', 'Indicator Name', 'Indicator Code', '1960']
    ```

=== "Command line"

    ```bash
    whyqd source derive world_bank.xlsx --sheet Data --skip-rows 3
    ```

    ```text
    Sheet  Header  Rows   Index  Columns
    Data   row 4   5:268  0:263  A:BL (64)
    Wrote world_bank.data.
    ```

=== "Agent"

    **Tell it** what is wrong, as you see it. Finding the setting is the agent's part:

    > The first row looks like a title, not the header row. The headings are on row 4, starting with Country Name.

    **It should report** a header on row 4, with the data from row 5.

    **Check** that the first and last columns are the ones you expect, `A` and `BL`.

That is the whole method: open the file, compare it with the original, specify what differs, and open it again.

## Ask what would correct it

Some files do not show you what is wrong. This one opens, but `Contact` is in the first row of data, when it looks like
a column's name:

=== "Python"

    ```python
    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="reliefs.csv", mimetype="csv")
    print(datasource.get_data()["Propref"].to_list()[:4])
    ```

    ```text
    ['Contact', 'NN00101700004185', 'N/A', 'NN03905740027005']
    ```

=== "Command line"

    ```bash
    whyqd source derive reliefs.csv
    whyqd source show reliefs.data --rows 2:5 --columns A
    ```

    ```text
    Line  Index  A Propref
    2     0      Contact
    3     1      NN00101700004185
    4     2      N/A
    5     3      NN03905740027005
    ```

=== "Agent"

    **Tell it** what looks odd, even if you cannot explain it:

    > In reliefs.csv, the first row under the headings only says Contact. That looks like a heading to me, and every
    > second row has almost nothing in it. What's going on?

    **It should report** a likely cause, which it may work out from the names of the columns alone, and ask before it
    looks any further. To be certain, it must read some of your data, and whatever it reads goes to its model's
    provider. If these data must not, look at the file yourself, and tell it what you find.

Ask for a report on the file, with the settings **whyqd** proposes and a preview of the rows:

=== "Python"

    ```python
    (report,) = datasource.diagnose(source="reliefs.csv", mimetype="csv", propose=True)
    for proposal in report.proposals:
        print(proposal.setting, proposal.value)
        print(proposal.evidence)
    print(report.preview)
    ```

    ```text
    rowsPerRecord [5, 1]
    All 14 rows alternate: one of up to 5 cells, then one of up to 1, and every first is longer than every second.
    line 1: Propref | Property Address | Ret Code | R/V | Start Date
    line 2: Contact
    line 3: NN00101700004185 | Unit 5, Orpheus House, Calleva Park, Al… | SBR3 | 13250 | 04/01/2024
    line 4: N/A
    ...
    ```

=== "Command line"

    ```bash
    whyqd source diagnose reliefs.csv --propose --preview
    ```

    ```text
    reliefs.csv: 14 lines, 5 columns
      encoding utf-8 (file)
      encodingMethod utf-8 (file)
    Fact: Line 10 is blank. [whyqd:blank-rows]
    Proposed: `--rows-per-record 5,1`. All 14 rows alternate: one of up to 5 cells, then one of up to 1, and every first is longer than every second.
    line 1: Propref | Property Address | Ret Code | R/V | Start Date
    line 2: Contact
    line 3: NN00101700004185 | Unit 5, Orpheus House, Calleva Park, Al… | SBR3 | 13250 | 04/01/2024
    line 4: N/A
    ...
    ```

=== "Agent"

    **It should report** what **whyqd** proposes, with its evidence, and wait for you to decide.

    **Check** the reason before the correction. Does it explain everything you saw, and is it true of the whole file, or
    only of the first few rows? If you have an earlier file from the same publisher, ask the agent to compare them.

Each record is on two lines, the header included, and the sixth column is alone on the second.

!!! tip "Strategy"
    Explicit rather than implicit. **whyqd** never applies what it proposes. It shows you the evidence, and you decide.

If you agree, specify the setting, and replace the data source:

=== "Python"

    ```python
    datasource.derive_model(
        source="reliefs.csv", mimetype="csv", dialect={"rowsPerRecord": [5, 1]}
    )
    print(datasource.get_data()["Contact"].to_list()[:3])
    datasource.save(path="reliefs.data")
    ```

    ```text
    ['N/A', ' ', 'Parish Clerk']
    ```

=== "Command line"

    ```bash
    whyqd source derive reliefs.csv --rows-per-record 5,1 --replace
    ```

    ```text
    File         Header     Lines  Index  Columns
    reliefs.csv  lines 1:2  3:14   0:5    A:F (6)
    Wrote reliefs.data.
    ```

=== "Agent"

    **Tell it** whether you agree, and why, so that the reason is part of the conversation:

    > Yes, that's it. Each property is on two lines. Open it that way.

    **It should report** six rows, where there were thirteen, and six columns, where there were five.

    **Check** that `Contact` is now a column, and that six is the right number of properties.

## Find the setting for what you see

In Python, each setting is a key of `dialect`, except `sheet` and `names`, which are parameters of `derive_model`.

| You see | Python | Command line |
|---|---|---|
| A title, or notes, above the header | `"skipRows": 3` | `--skip-rows 3` |
| The first row of data used as the columns' names | `"headerRowCount": 0` | `--header-row-count 0` |
| A header over two rows | `"headerRowCount": 2`, with `names` | `--header-row-count 2`, with a `--name` for each column |
| Everything in one column, or columns that split in the wrong place | `"delimiter": ";"` | `--delimiter ";"` |
| A record that continues on the next line | `"rowsPerRecord": [5, 1]` | `--rows-per-record 5,1` |
| An error, `csv-quote`, where a quotation mark is only text | `"quoteChar": None` | `--quote-char null` |
| An error, `csv-quote`, where `\"` is a quotation mark inside a cell | `"doubleQuote": False` | `--no-double-quote` |
| The wrong accented letters or symbols | `"encoding": "macintosh"` | `--encoding macintosh` |
| Spaces around the text in each cell | `"trim": True` | `--trim both` |
| Blank rows between the rows of data | `"skipBlankRows": True` | `--skip-blank-rows` |

**If the file has no names for its columns**, they are named `column_0`, `column_1`, and so on, unless you specify
`names`: a list with a name for each column, in order. If it has fewer names than the file has columns, the rest are
named by position, with a warning. If it has more, the extra columns are added, and are empty.

**A file may need several settings at once.** "CSV" is often a misnomer, as anything can be a separator. The Valuation
Office's rating lists have `*` between their cells, no header, and no quoting, so they need `--delimiter "*"`,
`--header-row-count 0`, and `--quote-char null`. Some of its files also have several kinds of record, each with its own
columns. **whyqd** opens them as one table, as wide as its longest record.

**Some text is already damaged in the file.** If `é` is saved in it as `Ã©`, no setting can correct it. Ask the
publisher for the original, which is often a workbook that was exported as CSV.

## Leave the rest for the crosswalk

A setting corrects how a file opens. Restructuring what is in it is the work of a [crosswalk](crosswalk.md),
where every change is recorded as an action. Import these as they are:

| Your source data have | An action for it |
|---|---|
| Categories as headings between the rows of data | [`PIVOT_CATEGORIES`](../actions/pivot_categories.md) |
| A column for each year | [`PIVOT_LONGER`](../actions/pivot_longer.md) |
| One value split over several columns | [`UNITE`](../actions/unite.md) |
| Several values joined in one column | [`SEPARATE`](../actions/separate.md) |
| Footnotes, totals, or a second table under the first | [`DELETE_ROWS`](../actions/delete_rows.md) |
| Repeated rows | [`DEDUPE`](../actions/dedupe.md) |

The same is true of types. Every value is imported as the text that is in the file, so a reference such as `0000130842`
does not lose its zeros. You define which columns are dates or numbers in the source schema, which comes next.

## Validate that the file is unchanged

The data source has a checksum of the file, so you, or anyone you share both with, can confirm that they belong
together:

=== "Python"

    ```python
    print(datasource.validate())
    ```

    ```text
    True
    ```

=== "Command line"

    ```bash
    whyqd source validate reliefs.data
    ```

    ```text
    `reliefs.csv` is the file recorded.
    ```

=== "Agent"

    **Ask it** to validate the data source whenever you return to the work, or start again with another agent.

If the file has changed in any way, validation fails, and you derive the data source again.

In Python, a source can also be a URL, and **whyqd** downloads the file. If your source data have a persistent URL, share
the data source, and whoever receives it has everything that describes them: where they are, what is in them, how they
open, and who to credit.

!!! abstract "API"
    For every parameter, see [DataSourceDefinition](../api/datasource.md), or `whyqd source derive --help`.
