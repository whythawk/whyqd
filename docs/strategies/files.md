---
title: Spreadsheets, encodings, and PDFs
summary: How software changes data before you receive them, how to recognise it for each kind of file, and what can still be recovered.
authors:
  - Gavin Chait
tags: strategies, spreadsheets, Excel, encoding, CSV, PDF, import
---
# Spreadsheets, encodings, and PDFs

The strategies so far assume that a file contains what its publisher meant. It may not. Every program that opens a file
and saves it again makes decisions about what is in it, and tells nobody.

**whyqd** opens a file [as it is](../workflow/import.md), and reports what looks wrong. It cannot recover what is no
longer there. So the strategy is the same for all of them:

!!! tip "Strategy"
    Find the earliest version of the file. Ask the publisher what it was before it was a PDF, or a CSV, or an email
    attachment. Every conversion that you can avoid is one that cannot have gone wrong.

!!! abstract "To follow the examples"
    Save these files in a new folder, as `stockport.xlsx`, `accents.csv`, and `maldon.pdf`:

    - [Business rates in Stockport](https://github.com/whythawk/whyqd/blob/da561b243ad1c112ad88b1cf6f137d7154fcabe6/tests/data/sample/stockport/2026-09-04-stockport-original.XLSX),
      published by Stockport Metropolitan Borough Council
    - [A file of difficult text](https://github.com/whythawk/whyqd/blob/da561b243ad1c112ad88b1cf6f137d7154fcabe6/tests/data/synthetic-excel/fixture-excel-mac.csv),
      which we made as a test, in the encoding that older Macs used
    - [Empty business properties in Maldon](https://github.com/whythawk/whyqd/blob/da561b243ad1c112ad88b1cf6f137d7154fcabe6/tests/data/sample/pdf/NDR_Empty_Property_List___March_2026.pdf),
      published by Maldon District Council

## What a spreadsheet shows, and what it stores

A cell has two parts: a **value**, and a **format** that says how to show it. You see the second. Your output has the
first.

| You see | The cell may store | Why |
|---|---|---|
| `5%` | `0.05` | A percentage is a number, shown multiplied by 100 |
| `1,235` | `1234.567` | The format hides the decimals. Nothing is lost |
| `2.66E+13` | `26620000000000` | The column is too narrow for the number, or it was typed this way |
| `04/01/2024` | `2024-01-04` | The order of a date may depend on the computer you are looking at it on |
| `2-Apr` | `2026-04-02` | The format hides the year |
| `0000000012` | `12` | The zeros are only for show |

So if **whyqd** shows you something different from your spreadsheet, it is usually showing you what is there. Ask it
where the two differ:

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    (report,) = datasource.diagnose(source="stockport.xlsx", mimetype="xlsx")
    for finding in report.findings:
        if finding.code == "shown-differs":
            print(finding.message)
    ```

    ```text
    Column E: under `mm-dd-yy`, 4232 cells, first `1990-01-04`. Excel shows it by the machine's own date and time settings, which no file records.
    Column F: under `d-mmm`, 5 cells, first `2026-04-02`. Excel shows the date without its year.
    Column L: under `0.00E+00`, 79 cells, first `11662200000000000`. Excel shows exponential notation, against the whole value, whose digits may have been lost when typed.
    ```

=== "Command line"

    ```bash
    whyqd source diagnose stockport.xlsx
    ```

    ```text
    ...
    Fact: Column E: under `mm-dd-yy`, 4232 cells, first `1990-01-04`. Excel shows it by the machine's own date and time settings, which no file records. [whyqd:shown-differs]
    Fact: Column F: under `d-mmm`, 5 cells, first `2026-04-02`. Excel shows the date without its year. [whyqd:shown-differs]
    Fact: Column L: under `0.00E+00`, 79 cells, first `11662200000000000`. Excel shows exponential notation, against the whole value, whose digits may have been lost when typed. [whyqd:shown-differs]
    ```

=== "Agent"

    **Ask it** whether the spreadsheet stores anything different from what it shows you.

    **It should report** three columns, how many cells are affected, and what Excel shows for each.

    **Check** the columns against what you know they contain. The agent has no reason to think that a date is odd in a
    column called `PropAddress1`. You do.

**Column F is an address.** Five properties in Stockport are on 2 April, 9 December, 9 November, 1 March, and 2 April
again. The first is on Cherry Tree Lane. Somebody almost certainly typed *2-4*, and Excel made it a date.

**Column L is also an address**, and has 79 numbers of 17 digits. Excel preserves only the first 15 of any number, so if
there were more, they are zeros now.

Neither can be corrected by a setting. `2-4` and `2 April` are the same value once Excel has finished with them, and the
digits are gone. But you know where to look, and how many there are, and that is enough to ask the publisher.

!!! info "Two computers"
    Excel could only make *2-4* into 2 April on a computer set to day first. The dates in column E
    [have been swapped](reading.md#dates-that-excel-has-swapped), which takes a computer set to month first. So this file
    has been through at least two, each of them confident, and they disagreed.

**If it is your own spreadsheet**, format a column as text *before* you type or paste references into it. Afterwards is
too late.

## Text that looks wrong

A text file contains no letters. It contains numbers, and an **encoding** is the table that says which number is which
letter. Almost everything uses the same one now, **UTF-8**, which has every letter of every language. Older programs each
had their own table. Read a file with the wrong one, and the plain letters are usually right, and everything else is not.

| You see | What has happened | What to do |
|---|---|---|
| `CafŽ`, `na•ve`, where you expect *Café* and *naïve* | A file from an older Mac, opened as if it were from Windows | Specify `macintosh` |
| `Caf�` | The encoding you specified has no letter for that number | Specify another, or none |
| `CafÃ©`, `Â£`, or `â€™`, in some places | The damage is in the file. It was opened with the wrong table once, and saved | Nothing can be specified. Ask for the original |
| `ï»¿` at the start of the first column's name | The same, with a mark that some programs put at the start of a UTF-8 file | Correct the name with `names`, or ask for the original |

**whyqd** does not guess which table to use. It follows the
[standard that web browsers use](https://encoding.spec.whatwg.org/), in this order:

1. If the file begins with a mark that identifies its encoding, that decides it.
2. If you have specified an encoding, it is used.
3. If the whole file is valid UTF-8, it is UTF-8. This is very unlikely to happen by accident.
4. Otherwise, it is `windows-1252`, which is what Excel on Windows has saved for most of its life.

The data source records which of these it was, as `encodingMethod`. The last is an assumption, and is never an error, as
that table has a letter for every number. So if you see `windows-1252`, and did not specify it, look at the accented
letters.

=== "Python"

    ```python
    datasource.derive_model(source="accents.csv", mimetype="csv")
    print(datasource.get.dialect.encoding, datasource.get_data()["accented"].to_list()[:4])
    datasource.derive_model(
        source="accents.csv", mimetype="csv", dialect={"encoding": "macintosh"}
    )
    print(datasource.get.dialect.encoding, datasource.get_data()["accented"].to_list()[:4])
    datasource.save(path="accents.data")
    ```

    ```text
    windows-1252 ['CafŽ', 'na•ve', '®tna', 'MŸller £']
    macintosh ['Café', 'naïve', 'Ætna', 'Müller £']
    ```

=== "Command line"

    ```bash
    whyqd source derive accents.csv
    whyqd source show accents.data --rows 2:5 --columns I
    ```

    ```text
    Line  Index  I accented
    2     0      CafŽ
    3     1      na•ve
    4     2      ®tna
    5     3      MŸller £
    ```

    ```bash
    whyqd source derive accents.csv --encoding macintosh --replace
    whyqd source show accents.data --rows 2:5 --columns I
    ```

    ```text
    Line  Index  I accented
    2     0      Café
    3     1      naïve
    4     2      Ætna
    5     3      Müller £
    ```

=== "Agent"

    **Tell it** what you see, and what it should be:

    > The accented column in accents.csv has "CafŽ" in it. That's a café. I think this came from a Mac.

    **It should report** the encoding it specified, and that the pound signs are still right.

If you do not know what it should be, ask **whyqd** to [propose an encoding](../workflow/import.md#ask-what-would-correct-it).
It compares the few that are common, and says how likely its answer is. That needs the extra `whyqd[diagnose]`.

**A workbook has no encoding to get wrong.** If your CSV was exported from a spreadsheet, the spreadsheet is the better
file.

## A PDF is not a table

A PDF is a description of a printed page. It says where to put each letter, and nothing about which of them are in a
column together. A table in a PDF is something that *you* see. Software has to work it out, from the ruled lines, or from
the gaps between words.

!!! warning "Experimental"
    Opening a PDF is **best effort, and never guaranteed**. Text may be missing from what is opened, **and nothing
    tells you**. It needs the extra `whyqd[pdf]`.

Maldon's list of empty properties has no ruled lines. This is one row of it, in the PDF, and opened without any settings:

| | Address | Account holder |
|---|---|---|
| In the PDF | `ESSEX BREEDING CENTRE` | `OLD OAK FARM PROPERTIES LIMITED` |
| Opened | `ESSEX BREEDIN`, `G CENTRE` | `OLD OAK FARM`, `PROPER` |

The address is in two pieces, and can be put back together. The company's name is in two pieces, and the rest of it has
gone.

It can be opened properly, if you specify where each column begins. Measure from the left edge of the page, in points, of
which there are 72 to an inch:

=== "Python"

    ```python
    datasource.derive_model(
        source="maldon.pdf",
        mimetype="pdf",
        dialect={"skipRows": 1, "columns": [19, 151, 262, 364, 463, 496, 533, 679]},
    )
    datasource.save(path="maldon.data")
    row = datasource.get_data().row(2, named=True)
    print(row["Addr1"], "/", row["Account Holder1"])
    ```

    ```text
    ESSEX BREEDING CENTRE / OLD OAK FARM PROPERTIES LIMITED
    ```

=== "Command line"

    ```bash
    whyqd source derive maldon.pdf --skip-rows 1 --columns 19,151,262,364,463,496,533,679
    whyqd source show maldon.data --rows 5 --columns A,H
    ```

    ```text
    Row  Index  A Addr1                H Account Holder1
    5    2      ESSEX BREEDING CENTRE  OLD OAK FARM PROPERTIES LIMITED
    ```

=== "Agent"

    **Tell it** what each column is, and one row in full, so that it has something to compare with:

    > The columns are four lines of address, the postcode, the rateable value, a description, and the account holder. Row
    > three should be Essex Breeding Centre, and the holder is Old Oak Farm Properties Limited.

    **Check** the longest value in every column, against the PDF. Those are the ones that are cut short.

You can also specify:

- **`pages`**, if the table is on only some of them, such as `5-7`.
- **`cells`**, as `lines` if the table is ruled, or `text` if it is not. **whyqd** uses the lines if there are any.

Expect more to do afterwards. A title and a page number that are printed on every page are rows in your data, and the
[crosswalk](tidying.md) has to remove them.

**Count something.** Find a total that you can confirm in some other way, such as the number of properties, or a sum that
is printed at the end. If you cannot find one, say so when you share the data.

If the pages were scanned, or photographed, there is no text in them at all, only pictures of it. That is an error, until
other software has recognised the text, which adds mistakes of its own.

!!! tip "Strategy"
    Before any of this, write to the publisher. Every PDF of a table was something else first. If they cannot send it, they
    will often tell you why, and that is worth knowing too.

!!! abstract "API"
    For every setting, see [DialectModel](../api/models/datasources.md), or `whyqd source derive --help`.
