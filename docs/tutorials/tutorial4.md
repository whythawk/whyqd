---
title: Tutorial 4 - Transforming data containing American dates, currencies as strings and misaligned columns
summary: Specify how a publisher wrote its dates and amounts, correct the dates that Excel has swapped, and align columns into lists that you can explode.
authors:
  - Gavin Chait
tags: wrangling, crosswalks, curation, tutorial
---
# Tutorial 4: Transforming data containing American dates, currencies as strings and misaligned columns

**whyqd** (/wɪkɪd/) can support you with even the most poorly-formatted and misaligned data, through judicious use of
schema definitions and lists.

!!! abstract "Learning outcomes"
    - Find out what a source needs you to specify, by letting a transform fail
    - Specify how dates and amounts are written, and find dates that Excel has swapped
    - Collate misaligned data columns into lists of the same length
    - Explode lists into single-value, long-form data

    The source data are from [Basildon Council](https://www.basildon.gov.uk/article/5193/Business-Rates-Published-Data).
    Save [this copy](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/raw-e07000066-tutorial-4.xlsx)
    in a folder of its own, as `basildon.xlsx`.

## Background

This is a similar use-case as in the [first tutorial](tutorial1.md) based on our [openLocal.uk](https://openlocal.uk)
project, which is a quarterly-updated commercial location database, aggregating open data on vacancies, rental
valuations, rates and ratepayers, into an integrated time-series database of individual retail, industrial, office and
leisure business units.

In this tutorial, the source data have been deliberately made worse to illustrate commonly-occurring challenges. These
are problems we regularly experience, just not always in one spreadsheet.

Our source contains the following:

- Dates stored as US-formatted strings (`"1/14/15"`)
- Numbers stored as currency strings (`"£45,234"`)
- Misaligned fields (there are four tax relief types, but we only have relief amounts for three of these)

It has another problem, which is much harder to see. We'll come to that.

## Strategy

!!! tip "Strategy"
    Our source data are in a wide format, meaning that values we would like to be in a single column are provided in
    columns in the source. There's a number of ways we can go about
    [pivoting from wide to long](../strategies/long-or-wide.md), and here we will assemble a list of values, and then
    `explode` these fields afterwards. We must be **very** careful to ensure that the sequence of each list
    corresponds, so that terms in one list refer to the term at the same position in another.

Our source data also include some peculiar data type formatting which can be very stubborn to correct. These include
numbers formatted as currency strings. As example, `"£45,234"`, where the `£` and `,` are not stylistic but present in
the "number". Most programs will see this as text. Adding `"£45,234"` to `"£45,234"` will get you `"£45,234£45,234"`,
not `"£90,468"`.

We also have to deal with American date formats. Hardly anybody else in the world uses this format, and it causes
incredible headaches. How should your program interpret something like `1/04/03`? Any of these terms can be any of a
month, day or year. There is no way to algorithmically determine this. You - as the data curator - will need to make a
format decision.

Software can speed up, simplify and make transparent any curation decisions you make, but it cannot replace the insight
which a data owner brings to bear. Don't leave these decisions to the software.

We want our destination data to conform to the following structure:

| la_code   | ba_ref     | occupant_name                      | occupation_state | occupation_state_date | prop_ba_rates        | occupation_state_reliefs |
|:----------|:-----------|:-----------------------------------|:-----------------|:----------------------|:---------------------|:-------------------------|
| E07000066 | '0654079   | Noak Bridge Community Association  |                  | 1995-04-01            | [5800, 5800, 5800, ] | [exempt, , retail, ]     |

## 1. Import the source data, and look at them

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="basildon.xlsx", mimetype="xlsx")
    datasource.save(path="basildon.data")
    print(datasource.get.index, "rows,", len(datasource.get.columns), "columns")
    data = datasource.get_data()
    for row in data.select("PlaceRef", "RateableVal", "MandRlf", "DiscRlf", "LiabStart").rows()[:5]:
        print(row)
    ```

    ```text
    5583 rows, 21 columns
    ("'0664302", '£156,000', '£80', '£80', '2018-08-01')
    ("'1065061", '£157,000', '£88', '£88', '2023-06-03')
    ("'1065061", '£158,000', '£128', '£128', '2022-01-04')
    ("'1091914", '£158,000', '£128', '£128', '1/14/15')
    ("'0648793", '£158,000', '£150', '£150', '2/14/20')
    ```

=== "Command line"

    ```bash
    whyqd source derive basildon.xlsx
    whyqd source show basildon.data --rows 2:6 --columns A,J,L,N,Q
    ```

    ```text
    Row  Index  A PlaceRef  J RateableVal  L MandRlf  N DiscRlf  Q LiabStart
    2    0      '0664302    £156,000       £80        £80        2018-08-01
    3    1      '1065061    £157,000       £88        £88        2023-06-03
    4    2      '1065061    £158,000       £128       £128       2022-01-04
    5    3      '1091914    £158,000       £128       £128       1/14/15
    6    4      '0648793    £158,000       £150       £150       2/14/20
    ```

=== "Agent"

    **Tell it** what you are collecting, and what you have noticed:

    > Use the whyqd command line. Read `whyqd guide` first, before you open any file.
    >
    > I'm collecting business rates data from every council, and basildon.xlsx is from Basildon. I need to know who
    > occupies each property and since when, whether it's empty, and which tax reliefs it has, with the amount of each.
    > All the money has a pound sign in it. Some of the dates look American, like 1/14/15, and others look normal. Tell
    > me what you find before you change anything.

    **It should report** 5,583 rows and 21 columns. It may already have a warning about the dates. The agent works at
    the command line, so ask it to show you what **whyqd** printed. It should look like the output in the **Command
    line** tab, here and at every step.

    Before a step that shows it cells of your data, it should tell you that they are sent to its model's provider, and
    [ask you first](../installation.md#through-an-agent).

    **Check** that it has not told you what the dates mean. It cannot know that yet, and neither can you.

These data are well-structured, but incredibly poor quality. `LiabStart`, which is when each ratepayer became liable, is
written in two ways in the first five rows.

The references begin with an apostrophe. Somebody put it there to stop Excel turning `0664302` into a number, and it has
been published as part of the reference. We'll leave it alone, but you would need to remove it before you match these
references to anyone else's.

## 2. Derive the source schema

Five of the columns are categorical. Four of them record a relief, and the last, `ChgType`, is `V` if the property is
vacant:

=== "Python"

    ```python
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    for name in ["MandRlfCd", "DiscRlfCd", "AddRlfCd", "SBRFlag", "ChgType"]:
        schema_source.fields.set_categories(name=name, terms=data)
    print(schema_source.fields.source_terms(name="SBRFlag", terms=data))
    ```

    ```text
    {'no': 3603, 'yes': 1980}
    ```

=== "Command line"

    ```bash
    whyqd schema derive basildon.data
    whyqd schema field basildon.schema MandRlfCd --categories-from basildon.data
    whyqd schema field basildon.schema DiscRlfCd --categories-from basildon.data
    whyqd schema field basildon.schema AddRlfCd --categories-from basildon.data
    whyqd schema field basildon.schema SBRFlag --categories-from basildon.data
    whyqd schema field basildon.schema ChgType --categories-from basildon.data
    whyqd source values basildon.data SBRFlag
    ```

    ```text
    SBRFlag: 2 distinct, 0 empty.
    Cells  Value
    3603   no
    1980   yes
    ```

=== "Agent"

    **Tell it** which columns are codes, and ask it for the codes in each:

    > MandRlfCd, DiscRlfCd, and AddRlfCd are codes for the type of relief. SBRFlag is whether it has small business
    > relief. In ChgType, V is vacant. List what's in each of them.

    **It should report** each code, and how many rows have it.

We've said nothing yet about the dates or the amounts. Everything is text.

## 3. Define the destination schema

This is the schema we developed in the [first tutorial](tutorial1.md#3-define-the-destination-schema), with one change:
`prop_ba_rates` is a `list` too. It contains the amount of each relief, in the same order as `occupation_state_reliefs`.

!!! abstract "Save the destination schema"
    Write this in a text editor. It is the same however you work:

    ```json title="occupation.json"
    {
      "formatVersion": "2.0",
      "name": "occupation",
      "title": "UK ratepayer data",
      "description": "Structural metadata target for messy data from the 348 local authorities in England & Wales.",
      "fields": [
        {
          "name": "la_code",
          "type": "string",
          "description": "Standard code for the local authority.",
          "constraints": {"required": true}
        },
        {
          "name": "ba_ref",
          "type": "string",
          "description": "The authority's reference for the property. There may be several rows, for its history.",
          "constraints": {"required": true}
        },
        {
          "name": "prop_ba_rates",
          "type": "list",
          "itemType": "number",
          "description": "The amount of each relief, in the order of occupation_state_reliefs.",
          "currency": "GBP"
        },
        {
          "name": "occupant_name",
          "type": "string",
          "description": "Name of the ratepayer."
        },
        {
          "name": "postcode",
          "type": "string",
          "description": "Full address or postcode of the property."
        },
        {
          "name": "occupation_state",
          "type": "boolean",
          "description": "True if occupied, false if vacant, and no value if the source does not state which."
        },
        {
          "name": "occupation_state_date",
          "type": "date",
          "description": "When the state started.",
          "constraints": {"required": true}
        },
        {
          "name": "occupation_state_reliefs",
          "type": "list",
          "description": "The reliefs and exemptions awarded.",
          "constraints": {
            "enum": [
              {"name": "small_business"},
              {"name": "rural"},
              {"name": "charity"},
              {"name": "enterprise_zone"},
              {"name": "vacancy"},
              {"name": "hardship"},
              {"name": "retail"},
              {"name": "discretionary"},
              {"name": "exempt"},
              {"name": "transitional"},
              {"name": "other"}
            ]
          }
        }
      ]
    }
    ```

## 4. Define the crosswalk, and align the lists

!!! abstract "Save the actions"
    Write these in a text editor too:

    ```text title="actions.txt"
    NEW > 'la_code' < ['E07000066']
    RENAME > 'ba_ref' < ['PlaceRef']
    RENAME > 'occupant_name' < ['FOIName']
    RENAME > 'occupation_state_date' < ['LiabStart']
    UNITE > 'postcode' < ', '::['PropAddress1', 'PropAddress2', 'PropAddress3', 'PropAddress4', 'PropAddress5', 'PropPostCode']
    CATEGORISE > 'occupation_state_reliefs'::'exempt' < 'MandRlfCd'::['CASC', 'EDUC80', 'MAND80', 'PCON', 'POSTO2']
    CATEGORISE > 'occupation_state_reliefs'::'discretionary' < 'DiscRlfCd'::['DIS100', 'DISC10', 'DISC15', 'DISC30', 'DISC40', 'DISC50', 'DISCXX', 'POSTOF']
    CATEGORISE > 'occupation_state_reliefs'::'retail' < 'AddRlfCd'::['RETDS3']
    CATEGORISE > 'occupation_state_reliefs'::'small_business' < 'SBRFlag'::['yes']
    CATEGORISE > 'occupation_state'::False < 'ChgType'::['V']
    COLLATE > 'prop_ba_rates' < ['MandRlf', 'DiscRlf', 'AdditionalRlf', ~]
    ```

Most of this should be self-explanatory from the previous tutorials, but here we must pay attention to the order of the
scripts. Four of the [`CATEGORISE`](../actions/categorise.md) scripts refer to the same `occupation_state_reliefs`
destination field, and each adds an item to its list. However, when you check the corresponding source data, you'll see
that we only have three relief value columns. There is no relief amount for the `small_business` category.

If we didn't recognise this, we'd end up with four values in the `occupation_state_reliefs` list for each row, and only
three in the `prop_ba_rates` list. [`COLLATE`](../actions/collate.md) needs a spacer, `~`, for the missing column.

Ask **whyqd** what each list contains, and confirm that they line up:

=== "Python"

    ```python
    from pathlib import Path

    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(schema_source=schema_source, schema_destination="occupation.json")
    crosswalk.actions.add_multi(terms=Path("actions.txt").read_text().splitlines())
    for finding in crosswalk.diagnose(data_source=datasource.get).findings:
        print(finding.message)
    ```

    ```text
    Field `occupation_state_reliefs` has 4 items: 1 from `MandRlfCd` (action 5), 2 from `DiscRlfCd` (6), 3 from `AddRlfCd` (7), and 4 from `SBRFlag` (8).
    Field `prop_ba_rates` has 4 items, from action 10: 1 `MandRlf`, 2 `DiscRlf`, 3 `AdditionalRlf`, and 4 empty.
    ```

=== "Command line"

    ```bash
    whyqd crosswalk new --source basildon.schema --destination occupation.json --output basildon.crosswalk
    whyqd crosswalk add basildon.crosswalk --file actions.txt
    whyqd crosswalk diagnose basildon.crosswalk --data basildon.data
    ```

    ```text
    Fact: Field `occupation_state_reliefs` has 4 items: 1 from `MandRlfCd` (action 5), 2 from `DiscRlfCd` (6), 3 from `AddRlfCd` (7), and 4 from `SBRFlag` (8). [whyqd:list-items]
    Fact: Field `prop_ba_rates` has 4 items, from action 10: 1 `MandRlf`, 2 `DiscRlf`, 3 `AdditionalRlf`, and 4 empty. [whyqd:list-items]
    ```

=== "Agent"

    **Tell it** what you need, what each group of codes means to you, and which column has its amount:

    > occupation.json describes what I need. The mandatory codes are all exemptions, the discretionary ones are
    > discretionary, and the additional one is retail. Each of those has its own column of money. Small business relief
    > doesn't have one. Keep each relief lined up with its amount, and show me that they line up before you go on.

    **It should report** two lists of four items, and what is at each position.

    **Check** each position, in both. If two are the wrong way round, every amount is assigned to the wrong relief, and
    no total will show it.

### List the terms, or assign by presence?

`AddRlfCd` has only one code. We could have ignored what it is, and assigned `retail` to every row that has one:

```text
CATEGORISE > 'occupation_state_reliefs'::'retail' < 'AddRlfCd'::[True]
```

This is assigning by **presence**. `True` is any value at all, and here the result would be the same. It is the better
choice where a column's values don't matter, such as a date that shows when a relief started. First, you would
[derive the field's categories](../workflow/source-schema.md#derive-the-categories) as `True` and `False`.

We list the codes instead, for two reasons:

- **The next file may have a new one.** If we list the codes, **whyqd** warns us of a code that is not among them. By
  presence, whatever it means, it becomes `retail`, and nobody is told.
- **A value is not always a yes.** `SBRFlag` contains `no` on 3,603 rows, and `no` is a value. By presence, every one of
  the 5,583 properties would be a small business.

You can assign by absence as well, with `[False]`, which is every row where the column is blank. Be careful with that. A
blank may only mean that nobody said.

## 5. Let it fail

We know that the dates and the amounts are odd. Rather than guess what to do about it, run the transform, and find out:

=== "Python"

    ```python
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    try:
        transform.process()
    except ValueError as error:
        print(error)
    for finding in transform.diagnose().findings:
        print(finding.kind, finding.code, finding.field)
    ```

    ```text
    `basildon.xlsx::basildon-e07000066` does not conform to `occupation`: 4 errors in 2 fields. Correct each error in the report, and run the transform again. [whyqd:transform-failed]
    error undeclared-character prop_ba_rates
    error undeclared-character prop_ba_rates
    error not-in-format occupation_state_date
    error not-in-format occupation_state_date
    warning stored-as-other-type PlaceRef
    warning stored-as-other-type PropAddress1
    warning dates-swapped LiabStart
    warning currency-read prop_ba_rates
    ```

=== "Command line"

    ```bash
    whyqd transform run basildon.crosswalk basildon.data --output basildon.parquet
    ```

    ```text
    Error: `basildon.xlsx::basildon-e07000066` does not conform to `occupation`: 4 errors in 2 fields. Correct each error in the report, and run the transform again. [whyqd:transform-failed]
      `prop_ba_rates`: 16098 cells, first at row 219 (undeclared-character: `,`)
      `occupation_state_date`: 1893 cells, first at row 5 (not-in-format)
    `whyqd transform diagnose` shows each, and prints cells of the data.
    ```

=== "Agent"

    **It should report** that the transform failed, on the dates and on the amounts, and stop. If it corrects them and
    carries on without telling you, ask what it specified, and why.

It fails, as it should, and nothing is saved. There are two things to specify:

- **The amounts.** `£850` has only one meaning, but `£1,234` is more than a thousand in London, and a little over one in
  Berlin. This is a British council, so the comma separates thousands.
- **The dates.** `1/14/15` is month first, and its year has only two digits. The oldest account here is from the 1990s,
  so a century that starts in 1950 is safe.

Specify both as a [policy](../strategies/reading.md#two-decisions), in the source schema, since they are about how this
publisher writes, and not about what you need:

=== "Python"

    ```python
    for name in ["MandRlf", "DiscRlf", "AdditionalRlf"]:
        schema_source.fields.update(
            term={
                "name": name,
                "type": "number",
                "policy": {"format": {"groupChar": ","}, "rules": {"currency": ["£"]}},
            }
        )
    schema_source.fields.update(
        term={
            "name": "LiabStart",
            "type": "date",
            "policy": {"format": "M/d/yy", "rules": {"yearStart": 1950}},
        }
    )
    ```

=== "Command line"

    ```bash
    whyqd schema field basildon.schema MandRlf --type number --group-char , --currency-mark £
    whyqd schema field basildon.schema DiscRlf --type number --group-char , --currency-mark £
    whyqd schema field basildon.schema AdditionalRlf --type number --group-char , --currency-mark £
    whyqd schema field basildon.schema LiabStart --type date --format M/d/yy --year-start 1950
    ```

=== "Agent"

    **Tell it** what you know about the publisher:

    > It's a British council, so the commas are thousands and it's all in pounds. The dates with slashes are American,
    > month first, and none of them should be before 1950.

    **It should report** which fields it changed, and that it left the spreadsheet alone.

## 6. Find the swapped dates

The transform would now run, and every date would be valid. **Thousands of them would also be wrong.** Ask again:

=== "Python"

    ```python
    crosswalk.set(schema_source=schema_source)
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    report = transform.diagnose(propose=True)
    for finding in report.findings:
        print(finding.kind, finding.code, finding.field)
    for proposal in report.proposals:
        print(proposal.field, *proposal.value.rules.cellFormats.values())
        print(proposal.evidence)
    ```

    ```text
    warning stored-as-other-type PlaceRef
    warning stored-as-other-type PropAddress1
    warning dates-swapped LiabStart
    LiabStart yyyy-dd-MM
    As type `date`, it coerces all 5583 dates, exchanging the day and month of the 3690 stored: each of its 1893 text dates has a day above 12, and none of its 3690 stored dates has.
    ```

=== "Command line"

    ```bash
    whyqd crosswalk set basildon.crosswalk --source basildon.schema
    whyqd transform diagnose basildon.crosswalk basildon.data --propose
    ```

    ```text
    ...
    Warning: Field `LiabStart`: each of its 1893 text dates has a day above 12, and none of its 3690 stored dates has, first at row 2: Excel may have exchanged the day and month of each stored date when the file was opened; check one with the publisher, and if it is swapped, specify `rules.cellFormats` as `{'d': 'yyyy-dd-MM'}`. [whyqd:dates-swapped]
    Proposed: `whyqd schema field SCHEMA LiabStart --type date --format "M/d/yy" --year-start 1950 --cell-format yyyy-dd-MM`. As type `date`, it coerces all 5583 dates, exchanging the day and month of the 3690 stored: each of its 1893 text dates has a day above 12, and none of its 3690 stored dates has.
    ```

=== "Agent"

    **It should report** that Excel may have swapped 3,690 of the dates, with its evidence, and ask you before it
    changes them.

    **Ask it** which day of the year most of the accounts start on, before and after.

This is the problem that is hard to see. If somebody opens a file of American dates on a computer set to British ones,
Excel takes `4/1/22`, which is 1 April, and stores it as 4 January. It can't do that to `1/14/15`, as there is no month
14, so it leaves that as text. The dates that look wrong are then right, and the ones that look right are wrong.
[Dates that Excel has swapped](../strategies/reading.md#dates-that-excel-has-swapped) describes how.

**This is evidence, and not proof.** The best way to be sure is to ask the publisher. Before that, ask whether the dates
make sense. The tax year for business rates starts on 1 April. In the dates as Excel stored them, 1,143 accounts start
on 4 January, and only 14 on 1 April. Exchange the day and the month, and those 1,143 start on 1 April.

So specify how the stored dates are written too, and run the transform:

=== "Python"

    ```python
    schema_source.fields.update(
        term={
            "name": "LiabStart",
            "type": "date",
            "policy": {
                "format": "M/d/yy",
                "rules": {"yearStart": 1950, "cellFormats": {"d": "yyyy-dd-MM"}},
            },
        }
    )
    schema_source.save(path="basildon.schema")
    crosswalk.set(schema_source=schema_source)
    crosswalk.save(path="basildon.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    transform.save(path="basildon.parquet")
    print(transform.data.shape)
    started = transform.data["occupation_state_date"]
    print(started.dt.strftime("%d %B").value_counts(sort=True).row(0))
    ```

    ```text
    (5583, 8)
    ('01 April', 1143)
    ```

=== "Command line"

    ```bash
    whyqd schema field basildon.schema LiabStart --type date --format M/d/yy --year-start 1950 --cell-format yyyy-dd-MM
    whyqd crosswalk set basildon.crosswalk --source basildon.schema
    whyqd transform run basildon.crosswalk basildon.data --output basildon.parquet
    ```

    ```text
    5583 rows, 8 columns.
    Field                     Type     Rows filled
    la_code                   string   5583
    ba_ref                    string   5583
    prop_ba_rates             list     5583
    occupant_name             string   4156
    postcode                  string   5583
    occupation_state          boolean  601
    occupation_state_date     date     5583
    occupation_state_reliefs  list     2904
    Warning: `stored-as-other-type` in 2 fields, 22 cells: `PlaceRef` and `PropAddress1`.
    `whyqd transform diagnose basildon.crosswalk basildon.data` describes each, and prints cells of the data.
    Wrote basildon.parquet.
    Wrote basildon.transform.
    ```

=== "Agent"

    **Tell it** whether you agree, and why, and to save your reason. If you have not asked the council, say so.

    **It should report** 5,583 rows, and that the most common date is now 1 April.

    **Check** a few dates yourself. The third row is stored as 4 January 2022, and should now be 1 April 2022. The
    fourth, `1/14/15`, should be 14 January 2015.

The [remaining warning](../codes/types.md#stored-as-other-type) is about a reference without its apostrophe, and some
house numbers.

We've saved this as Parquet. A CSV can't distinguish a missing list from an empty one, so
[don't use one for lists](../workflow/share.md#share-it).

## 7. Explode the lists

The objective of a **whyqd** transform isn't just archival data, but as an input in other research or applications.
These lists are very efficient for storage, but aren't particularly useful for anything else. We can quickly recover the
full long-form data structure using
[`explode`](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.explode.html), applied to
both lists at once:

=== "Python"

    ```python
    import polars as pl

    basildon = pl.read_parquet("basildon.parquet")
    lists = ["occupation_state_reliefs", "prop_ba_rates"]
    reliefs = basildon.explode(lists).drop_nulls("occupation_state_reliefs")
    print(len(reliefs), "reliefs,", reliefs["prop_ba_rates"].count(), "with an amount")
    noak_bridge = reliefs.filter(ba_ref="'0654079")
    for row in noak_bridge.select(lists).rows():
        print(row)
    ```

    ```text
    3107 reliefs, 1127 with an amount
    ('exempt', 5800.0)
    ('retail', 5800.0)
    ```

=== "Command line"

    **whyqd** has no command for this, as it is what you do with the data next, and depends on what you need. Most data
    software can do it. The **Python** tab uses [Polars](https://docs.pola.rs/).

=== "Agent"

    **Tell it** what you need the table to look like:

    > Now give me a row for each relief, with its amount, and leave out anything without a relief.

    **It should report** 3,107 reliefs, of which 1,127 have an amount.

    **Check** that the small business reliefs are still there. This is no longer **whyqd**, so there is no record of it
    unless you ask for one.

Noak Bridge Community Association, `'0654079`, has two reliefs, and now has a row for each.

The 1,980 without an amount are small business reliefs, which the source has no amounts for. It is easy to lose them
here, by removing every row with a blank in it. A missing amount is not a missing relief.

## 8. Validate, and share

=== "Python"

    ```python
    validated = qd.TransformDefinition()
    print(
        validated.validate(
            transform="basildon.transform",
            data_destination="basildon.parquet",
            mimetype_destination="parquet",
        )
    )
    ```

    ```text
    True
    ```

=== "Command line"

    ```bash
    whyqd transform validate basildon.transform
    ```

    ```text
    The source, the actions, and the output `basildon.parquet` are those recorded.
    ```

=== "Agent"

    **Ask it** to validate the transform, and to save what you decided about the dates, with the evidence.

    **It should report** that the source, the actions, and the output are those recorded.

This confirms that your output came from your source, by your actions. It would have confirmed the swapped dates just as
happily, had we not looked. [What validation does not mean](../workflow/share.md#validate-the-transform) is that you
were right, which is why your decisions are there for anyone to read.

## Extending the tutorial

The source has columns that we haven't used. `RenewableRV` and `RnwEn` seem to be about renewable energy, and
`RateableVal` is the value of the property, written in pounds like the rest. Add them to the destination schema, and
specify what each needs.
