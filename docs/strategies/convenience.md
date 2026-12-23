---
title: Using a convenience schema
summary: Use a convenience schema to separate tidying a source from restructuring it, so that each crosswalk can be read.
authors:
  - Gavin Chait
tags: strategies, schema, convenience schema, interim data, crosswalk, spreadsheets
---
# Using a convenience schema

You have chosen [how your destination is arranged](long-or-wide.md). Sometimes your source data are a very long way from
it.

![UNDP Human Development Index 2007-2008](../images/undp-hdi-2007-8.jpg)

*UNDP Human Development Index 2007-2008: a beautiful example of messy data.*

The 2007-8 report was listed as a series of about 50 spreadsheets, each aligned with the objectives of the
[Millennium Development Goals](https://www.un.org/millenniumgoals/). Analysis required rebuilding these spreadsheets into
a single database, aligned to a common schema.

With a monster that big, you don't fight it all at once.

Design a [**convenience schema**](../concepts/schemas.md#the-convenience-schema) to come between the source and the
destination, and write two crosswalks. The first takes the source to the convenience schema, and its output is your
interim data. The second takes the interim data to the destination. Each crosswalk is short enough to read, and does one
kind of work.

## When you need one

Most sources do not. Try to write the crosswalk first, and look for these signs:

| What you find | Why one crosswalk is difficult |
|---|---|
| The data are [wide](long-or-wide.md), and untidy as well: headings inside the data, notes in the columns, values that are joined | `PIVOT_LONGER` replaces the columns it reads, so no later action can use them. Everything else has to happen first |
| You need the result of one action as the source of another, again and again | The order of the actions matters more than what they say, and nobody can review it |
| The field you want to categorise exists only after a pivot | Its terms were column names, so your source schema does not list them |
| You cannot explain the crosswalk to somebody in one sentence | It is doing two jobs |

## Choose what it is for

Here, the convenience schema should describe **the structure the source has already**, without the mess. If the source is
wide, the convenience schema is wide too.

For the table above:

1. **The first crosswalk tidies.** It removes the rows that are titles and notes, turns the headings inside the data into
   a field, and names every column. Its output is still wide, with a row for each country.
2. **The second crosswalk restructures.** It pivots the columns into rows, with a field for the indicator, and one for the
   year.

Only the first depends on where things are in that one spreadsheet. If next year's report has a different title and four
more rows of notes, you write the first one again, and reuse the second.

!!! tip "Strategy"
    Keep the convenience schema simple. Let its fields be text unless an action needs something else, and constrain nothing.
    Save the types and the constraints for the destination schema, which is where the data must be right.

## Use the output as a source

There is nothing new to learn. The output of the first transform is the source of the second. Import it as you would any
other file, and you can use the convenience schema as its source schema, as you have already defined it:

| Step | Source schema | Destination schema | Saves |
|---|---|---|---|
| 1 | Derived from the spreadsheet | Convenience | `interim.parquet`, `interim.transform` |
| 2 | Convenience | Final | `final.parquet`, `final.transform` |

Save the interim data as Parquet, which preserves the type of each field.

**Keep both transforms.** The second validates that your output came from the interim data, and the first that the interim
data came from the publisher. Someone who has only the second cannot get back to the source.

[Tutorial 3](../tutorials/tutorial3.md) does all of this, with the spreadsheet above.

!!! danger "Ethics"
    You will be tempted to tidy the spreadsheet by hand instead, as it might take only ten minutes. It would work, once,
    and nobody could confirm what you did. A convenience schema takes a little longer, and is a record of every change.
