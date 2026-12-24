---
title: Arranging data as long or wide
summary: Choose between a row for each value and a column for each, and know how to get from one to the other.
authors:
  - Gavin Chait
tags: strategies, schema, long data, wide data, pivot
---
# Arranging data as long or wide

Any data series consists of values, usually numbers, described by standardised terms: a time, an area, or a specific
description. There are two main ways of arranging them in a table. Which one you choose decides how easily you can add to
them, so make it a deliberate choice when you [define your destination schema](../workflow/destination-schema.md).

People tend towards one, and databases towards the other. We read data as we read text, across the page, so new data
become new columns. In a database, adding a row is far easier than adding a field.

**Wide data** have a column for each value, such as one for every year. New data go across the screen, from left to
right:

| Country Name | Country Code | 1960 | 1961 | 1962 |
|---|---|---:|---:|---:|
| Aruba | ABW | 27526 | 28141 | 28532 |
| Albania | ALB | 493982 | 513592 | 530766 |

**Long data** have one column for all of the values, and a row for each. New data go down the screen, from top to
bottom:

| country_name | country_code | year | population |
|---|---|---|---:|
| Aruba | ABW | 1960 | 27526 |
| Aruba | ABW | 1961 | 28141 |
| Aruba | ABW | 1962 | 28532 |
| Albania | ALB | 1960 | 493982 |

## How to recognise wide data

Look at the column names. If some of them are **values of something else**, the data are wide. `1960` is not a kind of
information. It is a year, and *year* is the field that is missing.

Years are the easiest to see. These are wide too:

- A column for each country, region, or branch
- A column for each type of something, such as a relief, with `1` or `0`, or an amount, in each
- The same group of columns, repeated and numbered, such as `Relief Type 1`, `Date Applied 1`, `Relief Type 2`,
  `Date Applied 2`

## Which to choose

| | Wide | Long |
|---|---|---|
| Suits | A chart, or a table for someone to read | An archive, a database, or any data that will be added to |
| Next year's data are | A new field, so a new schema | More rows |
| Data from another source fit | Only if they have the same years | Whatever years they have |
| A value's unit, source, or note | Has nowhere to go | Is another field, in the same row |

!!! tip "Strategy"
    Prefer **long** for a destination schema, unless you know why you need otherwise.

    A schema should not have to change because time has passed. If next year's data would need a new field, your schema
    describes one release of your data, and not your data.

Each row of long data is a row in a database, so adding new information is a matter of adding one. To add a year to wide
data, you must create a field, and then update every row, which can be an expensive operation in a large database. It
also makes it more challenging to write a program to query your data, as the fields change.

Getting from long to wide is straightforward in whatever software will use your data, when it needs a chart. A
destination is for reuse, and a chart is only one use.

## From wide to long

[`PIVOT_LONGER`](../actions/pivot_longer.md) does it in one action. The names of the columns become the values of one
field, and their cells the values of another:

```text
PIVOT_LONGER > ['year', 'population'] < ['1960', '1961', '1962']
```

[Tutorial 2](../tutorials/tutorial2.md) does this with 60 years of the World Bank's data, from the source to a validated
output. Two things to expect:

- **Every empty cell becomes a row**, whose value is empty. A country with no figure for 1960 has a row that says so.
- **The other columns are repeated** in each row, so the output has many more rows than the source.

If the source needs other work before it can be pivoted, do that first, with a [convenience schema](convenience.md).

!!! warning "If each column is a type of something"
    You may not need to pivot. To assign a term wherever a column has a value, use
    [`CATEGORISE`](../actions/categorise.md), with `[True]` as the source term, and
    [specify the column's type first](../workflow/source-schema.md#derive-the-categories). If a row can have several of
    the terms, make the destination field a `list`. Otherwise, the last action replaces the others.
