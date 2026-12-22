---
title: Case study - Stockport, and a chain of custody
summary: What happens to data as they move between people and systems, shown by a list of business rates whose dates were all valid, and mostly wrong.
authors:
  - Gavin Chait
tags: case study, chain of custody, dates, Excel, interoperability, curation
---
# Stockport: a chain of custody

Every business in England that occupies a property pays tax on it to the local council. Each council has a list of who
pays, for which property, and since when. For our [openLocal.uk](https://openlocal.uk) project, we collect these lists,
and join them into a history of commercial property.

*Since when* is the most useful thing in the list. It tells you how long businesses last, how quickly an empty shop is
let, and which streets are getting better or worse. All of that is one column of dates.

Data move. A list like this passes from the system that holds it to a spreadsheet, and through several people, computers,
and programs, before anybody analyses it. That is its **chain of custody**, and each link in it can change the data.

In Stockport's list, more than half of the dates were wrong by the time they reached the people who needed them. No
program had failed, and nobody need have made a mistake.

!!! abstract "To follow the examples"
    Save this file in a new folder, as `stockport.xlsx`:

    - [Business rates in Stockport](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/sample/stockport/2026-09-04-stockport-original.XLSX),
      from Stockport Metropolitan Borough Council, as we had it on 4 September 2026

    And this one, as `accounts.json`. It is a destination schema with only what this page needs:

    ```json title="accounts.json"
    {
      "name": "accounts",
      "title": "Business rates accounts",
      "description": "When each account for business rates started.",
      "fields": [
        {
          "name": "reference",
          "type": "string",
          "title": "Reference",
          "description": "The council's reference for the property.",
          "constraints": {"required": true}
        },
        {
          "name": "start",
          "type": "date",
          "title": "Start",
          "description": "The date from which the ratepayer has to pay.",
          "constraints": {"required": true}
        }
      ]
    }
    ```

## What we found

**We didn't find it. The researchers who use our data did.** They know what to expect of business rates, and these dates
were not it.

Until then, it was invisible. The list has 6,614 accounts, and each has a start date. None is missing, and none is
impossible. Every one of them can be coerced to a date, so every one passed validation. A schema can require a value to
be a date. It cannot know that it is the wrong one.

So we looked at the distribution of the dates, starting with the most common:

=== "Python"

    ```python
    import polars as pl
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="stockport.xlsx", mimetype="xlsx")
    datasource.save(path="stockport.data")
    starts = datasource.get_data()["LiabStart"].value_counts(sort=True, name="accounts")
    for start, accounts in starts.head(5).rows():
        print(start, accounts)
    ```

    ```text
    1990-01-04 261
    2008-01-04 186
    2017-01-04 137
    2023-01-04 106
    2015-01-04 80
    ```

=== "Command line"

    ```bash
    whyqd source derive stockport.xlsx
    whyqd source values stockport.data LiabStart --limit 5
    ```

    ```text
    LiabStart: 2688 distinct, 0 empty.
    Cells  Value
    261    1990-01-04
    186    2008-01-04
    137    2017-01-04
    106    2023-01-04
    80     2015-01-04
    2683 more not shown: raise `--limit`, or narrow by `--matching`.
    ```

**The five most common dates are all 4 January.** Over the whole list, 1,351 accounts start on that day, one in every
five. Nothing happens on 4 January. The next most common are 7, 9, and 11 January, and nothing happens on those either.

Then we looked at the end of the list:

=== "Python"

    ```python
    for start, accounts in starts.filter(pl.col("LiabStart").str.starts_with("2026-12")).sort("LiabStart").rows():
        print(start, accounts)
    ```

    ```text
    2026-12-01 6
    2026-12-02 1
    2026-12-03 1
    2026-12-05 1
    2026-12-06 1
    ```

=== "Command line"

    ```bash
    whyqd source values stockport.data LiabStart --matching 2026-12
    ```

    ```text
    LiabStart: 2688 distinct, 5 matching, 0 empty.
    Cells  Value
    6      2026-12-01
    1      2026-12-02
    1      2026-12-05
    1      2026-12-03
    1      2026-12-06
    ```

Our copy was last saved on 4 September 2026. Ten businesses had apparently started paying tax in December.

## How it happened

Read those dates the other way round. 4 January is `04/01`, which is also how an American writes 1 April. The British
financial year starts on 1 April, and so do most changes to business rates.

When Excel opens a list that was saved as text, such as a CSV, it decides what each value is, and replaces the text with
its decision. For a date, it decides by the settings of the computer it is running on. This list has British dates, and
at some point it was opened on a computer set to American ones:

| In the list | Excel stored | Because |
|---|---|---|
| `01/04/1990` | 4 January 1990 | The first number could be a month, so it was taken as one |
| `19/07/1994` | The text `19/07/1994` | There is no month 19, so Excel left it alone |

Then the file was saved. That need not have been anybody's decision, either. So many people have lost work by forgetting
to save that programs now do it for them, and Excel is one of those that can. You open a file to look at it, and what
you pass on is a different file.

There is no message at any point, because as far as Excel is concerned, nothing has gone wrong.

**whyqd** finds this from the pattern it leaves. All 4,232 dates that the workbook stores have a day of 12 or below. All
2,382 that are still text have a day above 12.
[Dates that Excel has swapped](../strategies/reading.md#dates-that-excel-has-swapped) shows how to ask for that
evidence, and what cannot be found this way.

## The chain of custody

This is the usual journey of a list like Stockport's, and what each part of it can do:

| The data are | So that | And may be |
|---|---|---|
| Exported from the council's system | Somebody can use them | Converted to text, without their types |
| Opened in a spreadsheet | Somebody can check them, or remove what is private | Given new types, by that computer's settings |
| Sent, uploaded, and downloaded | They reach whoever asked | Converted again, by each service on the way |
| Opened again | Somebody can see what they have received | Given new types, by another computer's settings |

Every one of these is reasonable, and people do them every day. It doesn't matter which of them swapped the dates. It
could have been any time the list was opened, and everyone after that would pass on the wrong dates in good faith. The
file has no record of what its cells were before.

The difficulty starts with the format. An Excel workbook has a type for each cell, and none for the column. It cannot
say *these are all dates, and this is how they are written*. So the meaning of the column depends on whoever opened it
last.

## What we decided

The best evidence would be one date, confirmed by the council. Without that, a correction has to be justified by the
data. We had three separate reasons for it:

| | As the workbook has them | With day and month exchanged |
|---|---|---|
| The most common day to start | 4 January | 1 April |
| The next three | 7, 9, and 11 January | 1 July, 1 September, and 1 November |
| Accounts that start after the file was saved | 20 | None |
| The last date | 6 December 2026 | 2 July 2026 |

Businesses move in on the first of the month. And the most common date of all, for 261 accounts, becomes 1 April 1990,
which is when business rates in their present form began.

So we decided:

- **To correct every stored date, and none of the text.** Excel treated the whole column in the same way, so if one
  stored date is wrong, they all are.
- **To correct them in the source schema**, and not in the spreadsheet. The file stays as it was, and anyone can read
  what we changed. If we are wrong, it is one setting to remove.

The correction describes both ways that the column is written, and the crosswalk then has nothing special in it:

=== "Python"

    ```python
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    schema_source.set(schema={"name": "stockport"})
    schema_source.fields.update(
        term={
            "name": "LiabStart",
            "type": "date",
            "policy": {"format": "dd/MM/yyyy", "rules": {"cellFormats": {"d": "yyyy-dd-MM"}}},
        }
    )
    schema_source.save(path="stockport.schema")
    schema_destination = qd.SchemaDefinition(source="accounts.json")
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(schema_source=schema_source.get, schema_destination=schema_destination.get)
    crosswalk.actions.add_multi(
        terms=[
            "RENAME > 'reference' < ['PlaceRef']",
            "RENAME > 'start' < ['LiabStart']",
        ]
    )
    crosswalk.save(path="stockport.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    transform.save(path="accounts.parquet")
    output = qd.DataSourceDefinition()
    output.derive_model(source="accounts.parquet", mimetype="parquet")
    output.save(path="accounts.data")
    starts = output.get_data()["start"].value_counts(sort=True, name="accounts")
    for start, accounts in starts.head(5).rows():
        print(start, accounts)
    ```

    ```text
    1990-04-01 261
    2008-04-01 186
    2017-04-01 137
    2023-04-01 106
    2015-04-01 80
    ```

=== "Command line"

    ```bash
    whyqd schema derive stockport.data
    whyqd schema field stockport.schema LiabStart --type date --format dd/MM/yyyy --cell-format yyyy-dd-MM
    whyqd crosswalk new --source stockport.schema --destination accounts.json --output stockport.crosswalk
    whyqd crosswalk add stockport.crosswalk "RENAME > 'reference' < ['PlaceRef']"
    whyqd crosswalk add stockport.crosswalk "RENAME > 'start' < ['LiabStart']"
    whyqd transform run stockport.crosswalk stockport.data --output accounts.parquet
    whyqd source derive accounts.parquet
    whyqd source values accounts.data start --limit 5
    ```

    ```text
    start: 2688 distinct, 0 empty.
    Cells  Value
    261    1990-04-01
    186    2008-04-01
    137    2017-04-01
    106    2023-04-01
    80     2015-04-01
    2683 more not shown: raise `--limit`, or narrow by `--matching`.
    ```

## What it would have cost

The correction changed 3,980 dates. The other 252 that Excel stored have the same day and month, such as 1 January, so
exchanging them does nothing.

None moved by less than 27 days. Half moved by 88 days or more, and the furthest by 324. Of all the accounts in the
list, 2,950 moved into a different financial year. Any count of how many businesses started in each year would have been
wrong, and it would have looked perfectly reasonable.

That is the real danger. An error stops you. A valid date that is wrong goes into your analysis, and into everyone's who
uses it after you.

## If this is your organisation

You don't need to publish anything for this to happen to you. It takes one spreadsheet, and two people whose computers
are set up differently. If you have an office abroad, a contractor, or somebody who has never changed the settings on a
new laptop, you probably have it already.

You will never get everyone onto the same computer. You can stop the meaning of your data depending on it:

- **Move data in a format that preserves its types.** A Parquet file stores a column as dates, and they are the same
  dates on every computer. If it must be text, write them as `2024-04-01`, with the year first, and send the schema too.
- **Agree what each column means, in a schema**, which belongs to nobody's computer. This is what
  [interoperability](../concepts/interoperability.md) is for.
- **Record what you received, before anybody opens it.** A **whyqd** data source has a
  [checksum of the file, and another of its data](../concepts/probity.md#how-whyqd-supports-it). If the file is opened
  and saved on the way to the next person, the second tells you whether any data changed.
- **Look at the distribution, as well as the validation.** The most common values in a column, and the first and last,
  take a minute to count.
- **Listen to the people who use the data.** They know what it should look like, and no software does.

From the moment you import a file, **whyqd** maintains the chain: the source, each decision, and the output are recorded,
and anyone can validate them. It cannot tell you what happened before that. The earlier in its journey you start, the
less there is to find out.

[Spreadsheets, encodings, and PDFs](../strategies/files.md) describes what else a program can change without telling you,
in this file and others. [Tutorial 4](../tutorials/tutorial4.md) has the same problem in the opposite direction, with
American dates on a British computer, and a whole transform to go with it.
