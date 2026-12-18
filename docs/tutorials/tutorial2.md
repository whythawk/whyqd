---
title: Tutorial 2 - Pivoting wide-format data into archival long-format
summary: Transform a World Bank time-series, with a column for each year, into one row for each country and year.
authors:
  - Gavin Chait
tags: wrangling, crosswalks, curation, tutorial
---
# Tutorial 2: Pivoting wide-format data into archival long-format

**whyqd** (/wɪkɪd/) helps with what is a frequent tension in data communication. The way we archive data is different
from the way people need to see or use it.

!!! abstract "Learning outcomes"
    - Develop a sense of the difference between archival and presentation data
    - Define a destination schema
    - Perform a pivot-based crosswalk, and validate a schema-compliant output

    The source data are the World Bank's
    [urban population time-series](https://databank.worldbank.org/reports.aspx?source=2&type=metadata&series=SP.URB.TOTL).
    Save [this copy](https://github.com/whythawk/whyqd/blob/da561b243ad1c112ad88b1cf6f137d7154fcabe6/tests/data/working_test_world_bank_data.xlsx)
    in a folder of its own, as `world_bank.xlsx`.

## Strategy

!!! tip "Strategy"
    Curation is about recognising contextual requirements. Updating rows in a database is far easier than adding in new
    columns. Yet people find it easier to "read" data like text: in the direction of travel, right-to-left or
    left-to-right, depending on language.

    This often means you need to
    [pivot data from wide- to long- formats](../strategies/curation.md#long-vs-wide-data-formats-for-archival-and-presentation),
    and vice versa.

One of the most obvious uses for wide-format data is for visualisation. Libraries like [D3.js](https://d3js.org/) expect
data-series in lists. The World Bank has gotten into the habit of making their open time-series data wide. Which is
fine, but every year it gets wider.

For archival, that's a problem. Instead of adding a few new rows, you would need to update your entire database: first
add a new year as a field, and then update every row with data for it. That's fraught with risk for destructive change.

Instead, we will pivot the source data, so that each row is one country in one year:

| indicator_code | indicator_name   | country_code | country_name | year | values |
|:---------------|:-----------------|:-------------|:-------------|:-----|-------:|
| SP.URB.TOTL    | Urban population | ABW          | Aruba        | 1960 |  27526 |
| SP.URB.TOTL    | Urban population | ABW          | Aruba        | 1961 |  28141 |
| SP.URB.TOTL    | Urban population | ABW          | Aruba        | 1962 |  28532 |

## 1. Import the source data

![Semi-structured World Bank source data](../images/world-bank-urban-population.jpg)

The header is on row 4, under a title, and there are two other sheets of contextual metadata, which we don't need here.
[Import source data](../workflow/import.md) describes how to find that out.

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(
        source="world_bank.xlsx", mimetype="xlsx", sheet="Data", dialect={"skipRows": 3}
    )
    datasource.save(path="world_bank.data")
    print(datasource.get.index, "rows,", len(datasource.get.columns), "columns")
    ```

    ```text
    264 rows, 64 columns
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

    **Tell it** about the project, what you need at the end, and what is difficult about this file:

    > Use the whyqd command line. Read `whyqd guide` first, before you open any file.
    >
    > I'm archiving the World Bank's urban population figures. They're in world_bank.xlsx, with a column for every year,
    > and I need a row for each country in each year, so that next year is only more rows. The figures are on the first
    > sheet. There's a title above the headings, which are on row 4. Let's start with the import, and then work out the
    > destination schema together.

    **It should report** the sheet it opened, the row of its header, and how many rows and columns it found. The agent
    works at the command line, so ask it to show you what **whyqd** printed. It should look like the output in the
    **Command line** tab, here and at every step.

    **Check** those against the spreadsheet: 264 rows, in columns A to BL. If the agent says that the headings are not
    where you told it, look again. You may be the one who is wrong.

    It may also do the next step or two, and ask you about the destination schema, before you come to them here. That is
    fine. Answer what you can, and say so when you don't know.

## 2. Derive the source schema

The [source schema](../workflow/source-schema.md) has a field for each column. Every field is text until you define it as
something else, and nothing here needs it: the pivot moves the values as they are, and the destination schema defines
what they must be.

=== "Python"

    ```python
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    schema_source.save(path="world_bank.schema")
    ```

=== "Command line"

    ```bash
    whyqd schema derive world_bank.data
    ```

    ```text
    64 fields, each text.
    Wrote world_bank.schema.
    ```

=== "Agent"

    The agent does this without being asked, as every crosswalk needs it.

    **Tell it** anything about how the values are written that the file does not show, such as a code that means there is
    no value, or dates written in an unusual order. This file has neither.

## 3. Define the destination schema

A schema is a choice. These are the types of data we need:

- `string`: any text.
- `number`: any number, including integers and floats.
- `year`: any year, formatted as `YYYY`.

Each can also have constraints. `required` means that every row must have a value. Here that is true of every field but
`values`, since some countries reported nothing in some years, and that is worth knowing.

=== "Python"

    ```python
    schema_destination = qd.SchemaDefinition()
    schema_destination.set(
        schema={
            "name": "urban_population",
            "title": "Urban population",
            "description": "People living in urban areas, as defined by national statistical offices.",
        }
    )
    required = {"required": True}
    schema_destination.fields.add_multi(
        terms=[
            {"name": "indicator_code", "type": "string", "constraints": required},
            {"name": "indicator_name", "type": "string", "constraints": required},
            {"name": "country_code", "type": "string", "constraints": required},
            {"name": "country_name", "type": "string", "constraints": required},
            {"name": "year", "type": "year", "constraints": required},
            {"name": "values", "type": "number"},
        ]
    )
    schema_destination.save(path="urban_population.json")
    ```

=== "Command line"

    A destination schema is a JSON file. Write this one in a text editor:

    ```json title="urban_population.json"
    {
      "formatVersion": "2.0",
      "name": "urban_population",
      "title": "Urban population",
      "description": "People living in urban areas, as defined by national statistical offices.",
      "fields": [
        {"name": "indicator_code", "type": "string", "constraints": {"required": true}},
        {"name": "indicator_name", "type": "string", "constraints": {"required": true}},
        {"name": "country_code", "type": "string", "constraints": {"required": true}},
        {"name": "country_name", "type": "string", "constraints": {"required": true}},
        {"name": "year", "type": "year", "constraints": {"required": true}},
        {"name": "values", "type": "number"}
      ]
    }
    ```

    Then confirm that it is as you intended:

    ```bash
    whyqd schema show urban_population.json
    ```

    ```text
    Field           Type    Required  Categories  Policy
    indicator_code  string  yes
    indicator_name  string  yes
    country_code    string  yes
    country_name    string  yes
    year            year    yes
    values          number
    ```

=== "Agent"

    If you have a destination schema already, name its file. If not, work it out together, in your own terms.

    **Tell it** what each field means, and what must always be there:

    > Each row is one country's urban population in one year. I need the World Bank's code and name for the indicator,
    > the country's code and name, the year, and the number of people. Some countries didn't report in some years. Keep
    > those rows, as I need to see the gaps, but everything else must always have a value.

    **It should report** a schema for you to review, with its reasons for anything you did not say.

    **Check** that a field is required only if you said so. If you told it that every country has a figure for every
    year, the transform fails, and reports how many do not. That is how you find out, so correct what you said, and
    carry on. If you are unsure of a choice, such as whether to leave those rows out, ask what it would cost you.

!!! tip "Strategy"
    There is an almost perverse number of ways of spelling country names. *Côte d'Ivoire* can be *Cote d'Ivoire*,
    *Republic of Côte d'Ivoire*, or, if people are feeling extra churlish, *Ivory Coast*. Countries can decide to change
    their names too: *Turkey* is now known as *Türkiye*.

    **Good practice** is to treat country names as categorical data, as [the first tutorial](tutorial1.md) does with its
    own categories. We won't do that here, merely to keep the tutorial shorter: `country_code` keeps things ordered, so
    `country_name` is mostly a human aid.

## 4. Define the crosswalk

Four of the columns become a field as they are. The other sixty, from `1960` to `2019`, are the pivot:

=== "Python"

    ```python
    years = [column.name for column in datasource.get.columns][4:]
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(schema_source=schema_source, schema_destination=schema_destination)
    crosswalk.actions.add_multi(
        terms=[
            "RENAME > 'indicator_code' < ['Indicator Code']",
            "RENAME > 'indicator_name' < ['Indicator Name']",
            "RENAME > 'country_code' < ['Country Code']",
            "RENAME > 'country_name' < ['Country Name']",
            f"PIVOT_LONGER > ['year', 'values'] < {years}",
        ]
    )
    crosswalk.save(path="urban.crosswalk")
    print(crosswalk.validate())
    ```

    ```text
    True
    ```

=== "Command line"

    Choose the columns to pivot by their letters, as the spreadsheet shows them:

    ```bash
    whyqd crosswalk new --source world_bank.schema --destination urban_population.json --output urban.crosswalk
    whyqd crosswalk add urban.crosswalk "RENAME > 'indicator_code' < ['Indicator Code']"
    whyqd crosswalk add urban.crosswalk "RENAME > 'indicator_name' < ['Indicator Name']"
    whyqd crosswalk add urban.crosswalk "RENAME > 'country_code' < ['Country Code']"
    whyqd crosswalk add urban.crosswalk "RENAME > 'country_name' < ['Country Name']"
    whyqd crosswalk add urban.crosswalk "PIVOT_LONGER > ['year', 'values']" --columns E:BL --data world_bank.data
    whyqd crosswalk validate urban.crosswalk --data world_bank.data
    ```

    ```text
    `urban` is valid: 5 actions.
    ```

=== "Agent"

    **Tell it** what goes where, and what you are not sure of. Its guide describes the actions, so you need not name
    them:

    > The first four columns are the country and the indicator. Everything from 1960 onwards is a year. Show me the
    > crosswalk before you run it.

    **It should report** five actions.

    **Check** each one as a sentence, from left to right: *perform this action, to create this destination field, from
    these source fields*. This is the part that only you can judge. **whyqd** validates that the actions are possible,
    not that they are what you meant.

[`RENAME`](../actions/rename.md) assigns one source field to one destination field.
[`PIVOT_LONGER`](../actions/pivot_longer.md) turns columns into rows: each column's name becomes a term in the first of
its two destination fields, `year`, and the value beneath it goes in the second, `values`.

## 5. Transform the source data

=== "Python"

    ```python
    import polars as pl

    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    transform.save(path="urban.parquet")
    urban = pl.read_parquet("urban.parquet")
    print(len(urban), "rows,", urban["values"].count(), "with a value")
    ```

    ```text
    15840 rows, 15291 with a value
    ```

=== "Command line"

    ```bash
    whyqd transform run urban.crosswalk world_bank.data --output urban.parquet
    ```

    ```text
    15840 rows, 6 columns.
    Field           Type    Rows filled
    indicator_code  string  15840
    indicator_name  string  15840
    country_code    string  15840
    country_name    string  15840
    year            year    15840
    values          number  15291
    Wrote urban.parquet.
    Wrote urban.transform.
    ```

=== "Agent"

    **Tell it** to go ahead, once you agree with the crosswalk.

    **It should report** the rows in the output, how many have a value in each field, and any warning.

    **Check** the numbers against what you know. There are 264 countries and regions over 60 years, so 15,840 rows is
    right. If the total surprises you, say so, and ask why before you change anything.

The 549 rows with no value are the years a country did not report.

## 6. Validate, and share

=== "Python"

    ```python
    validated = qd.TransformDefinition()
    print(
        validated.validate(
            transform="urban.transform", data_destination="urban.parquet", mimetype_destination="parquet"
        )
    )
    ```

    ```text
    True
    ```

=== "Command line"

    ```bash
    whyqd transform validate urban.transform
    ```

    ```text
    The source, the actions, and the output `urban.parquet` are those recorded.
    ```

=== "Agent"

    **Ask it** to validate the transform. The agent may have misunderstood you, but this does not depend on the agent:
    **whyqd** performs the crosswalk again, and confirms that it produces the same output.

    **Save what you decided**, and do not rely on the agent to remember it. What an agent recalls of an earlier
    conversation depends on the agent, and you cannot check it. The definitions are a record that you, or any other
    agent, can start from next year. [Pick up where you left off](../installation.md#pick-up-where-you-left-off)
    describes what else to save.

Your data are ready for archival. Share `urban.parquet` and `urban.transform` with the source, and anyone can confirm
that one came from the other.

## Extending the tutorial

Derive the country names as categorical terms, so that your crosswalk supports future variations or changes. This is
left to you as an exercise.
