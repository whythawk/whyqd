---
title: Case study - Amber Valley, and corrections that last
summary: A list with a broken pound sign, swapped dates, and several reliefs in one cell, and what we learned about where to correct them.
authors:
  - Gavin Chait
tags: case study, mojibake, encoding, dates, reliefs, chain of custody, curation
---
# Amber Valley: corrections that last

Amber Valley is a district in Derbyshire. Its council publishes a list of the properties that pay business rates, with
one row for each of about 4,000. For our [openLocal.uk](https://openlocal.uk) project, we collect it every few months.

The columns are the same every time, so you might expect the work to be, too. In May 2026, the list was a CSV. In
September, it was an Excel workbook, with the same ten columns, and everything that we had written for May would have
gone wrong without saying so.

We found every problem, and corrected each one. Then our corrections were lost. That is what this page is about.

!!! abstract "To follow the examples"
    Save these files in a new folder, as `may.csv` and `september.xlsx`:

    - [Amber Valley in May 2026](https://github.com/whythawk/whyqd/blob/730989a17ebb1934ffd9fa1e1e73498fde400db4/tests/data/sample/amber-valley-reliefs/2026-05-17-amber-valley-reliefs.csv)
      and [in September 2026](https://github.com/whythawk/whyqd/blob/730989a17ebb1934ffd9fa1e1e73498fde400db4/tests/data/sample/amber-valley-reliefs/2026-09-07-amber-valley-reliefs.xlsx),
      five columns of the lists from Amber Valley Borough Council. We have removed the addresses, and changed nothing
      else

## What we found

This is the same property, in each file:

=== "Python"

    ```python
    import whyqd as qd

    may = qd.DataSourceDefinition()
    may.derive_model(source="may.csv", mimetype="csv")
    may.save(path="may.data")
    september = qd.DataSourceDefinition()
    september.derive_model(source="september.xlsx", mimetype="xlsx")
    september.save(path="september.data")
    print(may.get_data()["Relief"][1154])
    print(september.get_data()["Relief"][1160])
    ```

    ```text
    Mandatory: £-1404.18 Transitional: £-28.37 Trans Prem: £45.50
    Mandatory: ¬£-1404.18 Transitional: ¬£-28.37 Trans Prem: ¬£45.50
    ```

=== "Command line"

    ```bash
    whyqd source derive may.csv
    whyqd source derive september.xlsx
    whyqd source show may.data --index 1154 --columns D
    ```

    ```text
    Line  Index  D Relief
    1156  1154   Mandatory: £-1404.18 Transitional: £-28…
    ```

    ```bash
    whyqd source show september.data --index 1160 --columns D
    ```

    ```text
    Row   Index  D Relief
    1162  1160   Mandatory: ¬£-1404.18 Transitional: ¬£-…
    ```

### The pound sign

**Every `£` in September is `¬£`.** This is *mojibake*, a Japanese word for text that was opened with the wrong
encoding. This one can be traced exactly. In UTF-8, which almost everything uses, a pound sign is stored as two numbers:

| Number | In UTF-8 | In the encoding of older Macs |
|---|---|---|
| 194 | The first half of `£` | `¬` |
| 163 | The second half of `£` | `£` |

So on its way to becoming a workbook, a file like May's was opened as if it had come from an older Mac. Half of one
letter became a letter of its own.

If this were still a CSV, you could [specify its encoding](../strategies/files.md#text-that-looks-wrong), and the
problem would be gone. In a workbook, you can't. The wrong letters were saved as the text of each cell, and no setting
will change them back.

### The dates

The list has the date from which each empty property has been empty. These are the most common dates in each file:

=== "Python"

    ```python
    for source in [may, september]:
        dates = source.get_data()["Emptyfrom"].drop_nulls().value_counts(sort=True)
        print(dates.head(3).rows())
    ```

    ```text
    [('15/01/2016', 31), ('01/04/2025', 13), ('01/04/2024', 13)]
    [('15/01/2016', 30), ('2025-01-04', 13), ('2024-01-04', 13)]
    ```

=== "Command line"

    ```bash
    whyqd source values may.data Emptyfrom --limit 3
    ```

    ```text
    Emptyfrom: 288 distinct, 3576 empty.
    Cells  Value
    31     15/01/2016
    13     01/04/2025
    13     01/04/2024
    285 more not shown: raise `--limit`, or narrow by `--matching`.
    ```

    ```bash
    whyqd source values september.data Emptyfrom --limit 3
    ```

    ```text
    Emptyfrom: 299 distinct, 3570 empty.
    Cells  Value
    30     15/01/2016
    13     2025-01-04
    13     2024-01-04
    296 more not shown: raise `--limit`, or narrow by `--matching`.
    ```

In May, 13 properties had been empty since 1 April 2025. By September, it was 4 January. These are
[dates that Excel has swapped](../strategies/reading.md#dates-that-excel-has-swapped), as they were
[in Stockport](stockport.md).

In Stockport, we had to justify the correction from the pattern alone. Here, we had an earlier file. Of the 215 dates
that the workbook stores, 192 are for a property that was also empty in May. Exchange the day and month, and 189 of them
are the same as they were. The other three are later than May's, so those properties had been let, and were empty again.

**An earlier file from the same publisher is the best evidence you can have.** Keep them all.

### The new column that wasn't new

`Localdiscount` had been in the list in May, where every row was `£.00`. So we had ignored it. In September, it had 577
discounts in it, worth nearly £1.8 million, under two names that we had never seen.

Nothing about the file's structure told us. It had the same columns, in the same order.

### The reliefs

And then there is the problem that was always there. A property may have several reliefs, and this list puts them all in
one cell, each with its amount:

```text
Mandatory: ¬£-1404.18 Transitional: ¬£-28.37 Trans Prem: ¬£45.50
```

There can be up to four, in any combination. There is nothing between one and the next but a space, and one of the names
has a space in it.

## What we decided, the first time

We were using **whyqd** 1.x, which had no way to specify that a workbook's dates were swapped, or that `¬£` was a pound.
So we wrote a short program to tidy the file first. It replaced `¬£` with `£`. It exchanged the day and month of
the stored dates, after confirming that the pattern was there. It separated the reliefs, with a row for each, and
included the discounts. We checked its output against May's, and it was right.

Then the tidied file was opened in a spreadsheet, somewhere on its way to where it was needed.

**All 215 dates were swapped again.** Every date in the column was exactly as it had been in the workbook we started
from. It also swapped 148 dates of exemptions, in another column, which had never been wrong until we separated them.
In the original, each was in a cell with some text, such as `Listed Buildings 01/04/2000`, and Excel had left it alone.

We had corrected *the data*. So the correction was only as safe as the file it was in, and that file still had its own
[chain of custody](stockport.md#the-chain-of-custody) to get through.

## What we would do now

**Correct the data where you describe them, and not in the file.** The workbook stays as it was received. Each
correction is in a definition, which nobody will open in Excel, and it is performed every time the transform runs.

That is a lesson we learned on the way from **whyqd** 1.x to 2.0. If a tool cannot describe what is wrong with a file,
people correct it somewhere else, where nothing is recorded. So a source schema can now describe it.

Two of the corrections describe how the source is written, so they are in its schema:

=== "Python"

    ```python
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=september.get)
    schema_source.set(schema={"name": "september"})
    schema_source.fields.update(
        term={
            "name": "Emptyfrom",
            "type": "date",
            "policy": {"format": "dd/MM/yyyy", "rules": {"cellFormats": {"d": "yyyy-dd-MM"}}},
        }
    )
    schema_source.fields.update(
        term={
            "name": "Charge amount",
            "type": "number",
            "policy": {"rules": {"currency": ["¬£"]}},
        }
    )
    schema_source.save(path="september.schema")
    ```

=== "Command line"

    ```bash
    whyqd schema derive september.data
    whyqd schema field september.schema Emptyfrom --type date --format dd/MM/yyyy --cell-format yyyy-dd-MM
    whyqd schema field september.schema "Charge amount" --type number --currency-mark "¬£"
    ```

`¬£` is wrong, but it is always wrong in the same way, so it can be specified as this publisher's mark for a pound. If
you don't, **whyqd** accepts it, and [warns you](../strategies/reading.md#what-you-are-warned-about).

The reliefs are a matter of structure, so they are in the crosswalk. Each is separated in stages, and that needs a
[convenience schema](../strategies/convenience.md) with somewhere to put the parts:

!!! abstract "The convenience schema, and the actions"
    Save these in the same folder:

    ```json title="interim.json"
    {
      "name": "amber_valley_interim",
      "title": "Amber Valley's reliefs, separated",
      "description": "A field for each relief and its amount, and for the parts they are made from.",
      "fields": [
        {"name": "reference", "type": "string", "constraints": {"required": true, "unique": true}},
        {"name": "rateable_value", "type": "integer"},
        {"name": "empty_from", "type": "date"},
        {"name": "charge", "type": "number"},
        {"name": "relief_1", "type": "string"},
        {"name": "amount_1", "type": "number"},
        {"name": "relief_2", "type": "string"},
        {"name": "amount_2", "type": "number"},
        {"name": "relief_3", "type": "string"},
        {"name": "amount_3", "type": "number"},
        {"name": "relief_4", "type": "string"},
        {"name": "amount_4", "type": "number"},
        {"name": "discount", "type": "string"},
        {"name": "discount_amount", "type": "number"},
        {"name": "part_1", "type": "string"},
        {"name": "part_2", "type": "string"},
        {"name": "part_3", "type": "string"},
        {"name": "part_1a", "type": "string"},
        {"name": "part_1b", "type": "string"},
        {"name": "part_2a", "type": "string"},
        {"name": "part_2b", "type": "string"},
        {"name": "part_3a", "type": "string"},
        {"name": "part_3b", "type": "string"}
      ]
    }
    ```

    ```text title="actions.txt"
    SEPARATE > ['rateable_value', 'reference'] < ' '::['Rateable value andreference']
    RENAME > 'empty_from' < ['Emptyfrom']
    RENAME > 'charge' < ['Charge amount']
    SEPARATE > ['relief_1', 'part_1', 'part_2', 'part_3', 'amount_4'] < ': ¬£'::['Relief']
    SEPARATE > ['amount_1', 'part_1a', 'part_1b'] < ' '::['part_1']
    SEPARATE > ['amount_2', 'part_2a', 'part_2b'] < ' '::['part_2']
    SEPARATE > ['amount_3', 'part_3a', 'part_3b'] < ' '::['part_3']
    UNITE > 'relief_2' < ' '::['part_1a', 'part_1b']
    UNITE > 'relief_3' < ' '::['part_2a', 'part_2b']
    UNITE > 'relief_4' < ' '::['part_3a', 'part_3b']
    SEPARATE > ['discount', 'discount_amount'] < ' ¬£'::['Localdiscount']
    ```

The separator is `: ¬£`, which is only ever between a relief and its amount. That leaves each amount with the *next*
relief's name after it, such as `-1404.18 Transitional`. So the next three actions separate those at the spaces, and
`UNITE` puts `Trans Prem` back together.

=== "Python"

    ```python
    from pathlib import Path

    schema_interim = qd.SchemaDefinition(source="interim.json")
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(schema_source=schema_source.get, schema_destination=schema_interim.get)
    crosswalk.actions.add_multi(terms=Path("actions.txt").read_text(encoding="utf-8").splitlines())
    crosswalk.save(path="september.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=september.get)
    transform.process()
    transform.save(path="reliefs.parquet")
    row = transform.data.row(1160, named=True)
    for i in [1, 2, 3]:
        print(row[f"relief_{i}"], row[f"amount_{i}"])
    ```

    ```text
    Mandatory -1404.18
    Transitional -28.37
    Trans Prem 45.5
    ```

=== "Command line"

    ```bash
    whyqd crosswalk new --source september.schema --destination interim.json --output september.crosswalk
    whyqd crosswalk add september.crosswalk --file actions.txt
    whyqd transform run september.crosswalk september.data --output reliefs.parquet
    ```

    ```text
    4004 rows, 23 columns.
    Field            Type     Rows filled
    reference        string   4004
    rateable_value   integer  4004
    empty_from       date     434
    charge           number   4004
    relief_1         string   3994
    amount_1         number   3994
    relief_2         string   2317
    amount_2         number   2317
    relief_3         string   466
    amount_3         number   466
    relief_4         string   8
    amount_4         number   8
    discount         string   577
    discount_amount  number   577
    ...
    Wrote reliefs.parquet.
    Wrote reliefs.transform.
    ```

Every relief has an amount, and there are as many of each as there are in the source: 1,821 of `SBRR`, for example,
wherever in the cell it was. From here, a second crosswalk can
[collate them into lists](../tutorials/tutorial4.md), and leave the parts behind.

## Which correction goes where

| The problem | Where it was corrected | Because |
|---|---|---|
| Swapped dates, and `¬£` | The source schema | They are facts about how this file is written |
| Two values, or eight, in one cell | The crosswalk | It is a change of structure, and anyone can read how it was done |
| Discounts under new names | The crosswalk | Somebody has to decide what they mean |
| None of them | The spreadsheet | It is the evidence, and it will be opened again |

You can do this without **whyqd**. The principle is only that a correction should be something you *run*, and not
something you *did*. If you did it by hand, or in a program that saved over its input, then it happened once, to one
copy.

## The next file

When the next list arrives, don't assume that it is like the last. Ours had the same ten columns, and three differences
that mattered.

If the council's next file has a clean `£`, the separator `: ¬£` will not be found, and `amount_1` will be blank in every
row. That is easy to see, if you look at how many rows were filled, and very easy to miss if you don't. The same is true
of the dates: if they are right next time, this schema's correction would make them wrong, so
[ask for the evidence](../strategies/reading.md#dates-that-excel-has-swapped) again with each new file.

[Reusing crosswalks](../strategies/reuse.md#the-next-file-from-the-same-publisher) describes what to check when the next
file comes.
