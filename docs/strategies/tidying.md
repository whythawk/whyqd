---
title: Tidying and preserving data
summary: Remove the rows that are not data, preserve every one that is, and leave choosing between them to whatever uses the output.
authors:
  - Gavin Chait
tags: strategies, rows, filter, crosswalk, validation
---
# Tidying and preserving data

Whether you take [one step or several](convenience.md), a source often has more rows than you want. Some are not data at
all, such as a title, a note, or a total. Others are perfectly good data that you have no use for. They need different
treatment:

!!! tip "Strategy"
    Remove the rows that are **not data**. Leave every row that is.

## Remove what is not data

A title, a blank row, a total, or a note about the survey describes the table, or repeats it. Such a row usually has no
value in a field that requires one, so your output would not be valid with it.

Four actions remove rows, and nothing else in **whyqd** does:

| Action | Removes |
|---|---|
| [`DEBLANK`](../actions/deblank.md) | Every row with no value in any column |
| [`DEDUPE`](../actions/dedupe.md) | Every row that repeats another in all of its columns, except the first |
| [`DELETE_ROWS`](../actions/delete_rows.md) | The rows you specify, by their row index |
| [`PIVOT_CATEGORIES`](../actions/pivot_categories.md) | The rows you specify as headings, once their text is a value in the rows beneath them |

Each is in your crosswalk, where anyone can see it.

!!! warning
    `DELETE_ROWS` specifies positions, not meanings. It is right for one release of a file. If the next has one more
    row of notes at the top, the same crosswalk deletes a row of data, and nothing looks wrong. Look at those rows in
    every new file, before you [use a crosswalk again](reuse.md).

Look at what makes a row a duplicate, too. `DEDUPE` compares every column of the source, so two rows that differ only in
a column you do not use are both preserved. Two rows that are the same in every column may still be two events. If a
person can visit twice on one day, ask the publisher before you remove either.

## Leave what is

You may need only the countries, and not the regions. Or only this year, or only the open accounts. **whyqd** has no
action for that, on purpose.

**A filter is a judgement about the data**, and belongs to a question that you are asking today. Somebody else, or you
next year, will ask another. A row that was never in the output cannot be looked for, and nobody using the output can
tell that it existed.

**It is also easier later.** Whatever receives your output, such as a database or an analysis, must validate what it is
given, and can choose its rows in one line. It then has all of them to choose from.

So do the part that only you can do, and make the choice easy:

- **Say what each row is.** The World Bank's data on urban population have rows for regions, such as *Arab World*, among
  the countries. [`CATEGORISE`](../actions/categorise.md) can assign each row to *country* or *region*, in a field of its
  own, and anyone can then choose.
- **Map what you do not need to nothing, on purpose.** In a
  [correspondence](../workflow/correspondence.md), a term mapped to `sssom:NoTermFound` leaves its rows in the output,
  with no term, and records your reason.

Both ways, next year's new region is something you are told about, and not a row that disappeared.

## If there are too many

Sometimes the rows you do not need are most of the file, or you are not permitted to keep them. Then filter the output,
in the next step of your work, and record that you did. Cite the **whyqd** transform as your source, so that the whole
table can still be found.
