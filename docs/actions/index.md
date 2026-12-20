<!-- Rendered by `CatalogueParser.write` from the actions' own declarations: change an action, then write the pages again. -->
# Every action

A crosswalk is a series of actions, and each is a script that reads as a sentence: perform this **action**, to create this **destination field**, from these **source fields**. [Define a crosswalk](../workflow/crosswalk.md#read-a-script) describes how to read and write one.

The names are like those in R's [tidyr](https://tidyr.tidyverse.org/articles/tidy-data.html).

## What each does

| Action | Does |
|---|---|
| [`CALCULATE`](calculate.md) | Add and subtract the values of source fields, each coerced to a number, to produce a destination field; null where every source field is empty. |
| [`CATEGORISE`](categorise.md) | Assign terms of a source field to one term of a destination field; for a list field, each action adds one item to the list. |
| [`COLLATE`](collate.md) | Collate source fields, in order, into a list in a destination field, with a missing value as an empty item. |
| [`DEBLANK`](deblank.md) | Remove every blank row from a table. |
| [`DEDUPE`](dedupe.md) | Remove every duplicate row from a table, preserving the first of each. |
| [`DELETE_ROWS`](delete_rows.md) | Delete rows by their row indexes, in any order. |
| [`NEW`](new.md) | Create a destination field with the same value in every row. |
| [`PIVOT_CATEGORIES`](pivot_categories.md) | Pivot the rows of a field that contain category headings into a destination field, assigning each heading to the rows beneath it. |
| [`PIVOT_LONGER`](pivot_longer.md) | Pivot source fields into rows, from wide to long: their names into one destination field, their values into another. |
| [`RENAME`](rename.md) | Rename a source field as a destination field. |
| [`SELECT`](select.md) | Select the value for a destination field from the last of a list of source fields that has one. |
| [`SELECT_NEWEST`](select_newest.md) | Select the value with the newest date for a destination field, from pairs of source fields, each a value and its date. |
| [`SELECT_OLDEST`](select_oldest.md) | Select the value with the oldest date for a destination field, from pairs of source fields, each a value and its date. |
| [`SEPARATE`](separate.md) | Separate the text of one source field at a separator, with one part in each destination field. |
| [`UNITE`](unite.md) | Join the text of source fields into one destination field, with a separator. |

## What each script contains

The columns are in the order that you write them: `>` is before the destination, and `<` before the source.

| Action | `>` Field | `>` Term | `<` Text | `<` Field | `<` Terms | `<` Rows |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| [`CALCULATE`](calculate.md) | `X` |  |  | `[m X,]` |  |  |
| [`CATEGORISE`](categorise.md) | `X` | `X` |  | `X` | `[X,]` |  |
| [`COLLATE`](collate.md) | `X` |  |  | `[X, m,]` |  |  |
| [`DEBLANK`](deblank.md) |  |  |  |  |  |  |
| [`DEDUPE`](dedupe.md) |  |  |  |  |  |  |
| [`DELETE_ROWS`](delete_rows.md) |  |  |  |  |  | `[X,]` |
| [`NEW`](new.md) | `X` |  | `[X]` |  |  |  |
| [`PIVOT_CATEGORIES`](pivot_categories.md) | `X` |  |  | `X` |  | `[X,]` |
| [`PIVOT_LONGER`](pivot_longer.md) | `[X, X]` |  |  | `[X,]` |  |  |
| [`RENAME`](rename.md) | `X` |  |  | `[X]` |  |  |
| [`SELECT`](select.md) | `X` |  |  | `[X,]` |  |  |
| [`SELECT_NEWEST`](select_newest.md) | `X` |  |  | `[X m X,]` |  |  |
| [`SELECT_OLDEST`](select_oldest.md) | `X` |  |  | `[X m X,]` |  |  |
| [`SEPARATE`](separate.md) | `[X,]` |  | `X` | `[X]` |  |  |
| [`UNITE`](unite.md) | `X` |  | `X` | `[X,]` |  |  |

Here:

- `X` is one, such as `'field'`.
- `[X]` is one, inside square brackets.
- `[X, X]` is exactly two.
- `[X,]` is any number.
- `[m X,]` is any number, each with a modifier before it.
- `[X, m,]` is any number, with modifiers among them in any order.
- `[X m X,]` is any number of pairs, each joined by a modifier.

A **field** is in the source schema, or the destination schema. A **term** is one of a field's categories. **Text** joins or separates values, or is the value itself. **Rows** are row indexes, counted from 0 after the header.

## Modifiers

A modifier changes how a field is used, as in `CALCULATE > 'total' < [+ 'income', - 'expenses']`.

| Action | Modifier | Means |
|---|---|---|
| [`CALCULATE`](calculate.md) | `+` | Add |
| [`CALCULATE`](calculate.md) | `-` | Subtract |
| [`COLLATE`](collate.md) | `~` | Spacer |
| [`SELECT_NEWEST`](select_newest.md) | `+` | Links |
| [`SELECT_OLDEST`](select_oldest.md) | `+` | Links |
