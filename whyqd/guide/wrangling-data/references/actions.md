# Writing actions

An action is `ACTION > destination < source`. Names are in single quotes, exactly as `schema show` prints them, and a list of names is in square brackets. `whyqd crosswalk actions NAME` gives an action's form and examples.

## Which action

| To | Use |
|---|---|
| Take a column as it is | `RENAME > 'species' < ['Common name']` |
| Put one value on every row | `NEW > 'city' < ['Leeds']` |
| Turn a column's codes into a category | `CATEGORISE > 'health'::'good' < 'Condition'::['G', 'F']` |
| Join the text of several columns | `UNITE > 'location' < ', '::['Street', 'Ward']` |
| Split one column's text into several fields | `SEPARATE > ['street', 'ward'] < ', '::['Place']` |
| Fill a field from the last of several columns that holds a value | `SELECT > 'girth' < ['Girth 2022', 'Girth 2023']` |
| Take the value with the newest date beside it, or the oldest | `SELECT_NEWEST > 'girth' < ['Girth A' + 'Date A', 'Girth B' + 'Date B']`, or `SELECT_OLDEST` |
| Take the later of two dates | `SELECT_NEWEST`, each date beside itself: `['Planted' + 'Planted', 'Moved' + 'Moved']` |
| Add and subtract columns | `CALCULATE > 'total' < [+ 'Pruning cost', - 'Grant']` |
| Keep several columns side by side, as a list | `COLLATE > 'works_cost' < ['Pruning cost', 'Staking cost']` |
| Turn columns into rows, wide to long | `PIVOT_LONGER`, [below](#rows-and-columns) |
| Turn heading rows into a field of the rows beneath them | `PIVOT_CATEGORIES`, [below](#rows-and-columns) |
| Delete rows by number | `DELETE_ROWS`, [below](#rows-and-columns) |
| Remove blank rows, or repeated ones | `DEBLANK`, or `DEDUPE` |

**An action names fields of the two schemas and no others.** It writes destination fields, and reads the source's columns, or a destination field that an earlier action built, as a pivot's names can then be split by `SEPARATE`. `CATEGORISE` reads the source's columns alone, and a name in both schemas means the source's. A destination field with no action is left out of the output.

## A file of actions

Write the actions in a file and add them by `whyqd crosswalk add FILE.crosswalk --file actions.txt`. It is one command in place of many, and a blank line, or one starting with `#`, is passed over.

**Always use a file for an action naming a column that holds `` ` ``, `$`, `"`, or `%`.** A shell changes those inside quotes, and may run what a backtick holds. A column's name was written by whoever made the file, so never put such a name in a command.

## Rows and columns

An action naming many rows or columns is written up to them, and they are named after it, as a spreadsheet numbers and letters them. The command that adds the action then needs `--data`. This is `girths.txt`:

```
DELETE_ROWS --rows 4
PIVOT_LONGER > ['measured', 'girth'] --columns B:D
RENAME > 'tree_id' < ['Tree No']
```

It is for a sheet with the trees in column A and a year in each of B to D, whose fourth row is a note:

```
whyqd source derive trees.xlsx --sheet Girths --output girths.data
whyqd schema derive girths.data
whyqd crosswalk new --source girths.schema --destination girths.json --output girths.crosswalk
whyqd crosswalk add girths.crosswalk --file girths.txt --data girths.data
whyqd transform run girths.crosswalk girths.data --output girths.parquet
```

- **`--rows`** takes the numbers a spreadsheet shows, as `--rows 2:9,40`, whatever was skipped above the header or deleted by an earlier action.
- **`--columns`** takes letters, as `--columns B:D`, in place of a list of names in the action.
- **`PIVOT_LONGER`** names two destinations: the first takes the columns' names, the second their cells. No later action can read a column it pivots.
- **`PIVOT_CATEGORIES > 'district' < 'Tree No' --rows 2,18,33`** gives each heading to the rows beneath it, up to the next, and removes the heading rows.

## Categories

- **A source column needs its categories first**: `whyqd schema field trees.schema Condition --categories-from trees.data`, then `crosswalk set --source` if the crosswalk is already made.
- **Write a source's terms as the wrangler gave them**, every letter and capital. One that the column does not hold is an error, and the nearest that it does are named.
- **The destination's term** is one `schema show --categories` lists for the field, in quotes. A boolean's is `True` or `False`, without quotes: `CATEGORISE > 'standing'::False < 'Condition'::['D']`.
- **A term no action names leaves the field empty**, as does an empty cell.

## Lists

A list field holds several values on each row. If the destination's field is not a list and the wrangler wants one, change a copy of the schema:

```
whyqd schema field works.json works --type list --output works-lists.json
whyqd schema field works-lists.json works_cost --type list --item-type number
```

`--item-type` says what the items are, and is text if not given. This is `works.txt`, for each tree's works and their costs side by side:

```
RENAME > 'tree_id' < ['Tree No']
CATEGORISE > 'works'::'pruned' < 'Pruned'::['Y']
CATEGORISE > 'works'::'staked' < 'Staked'::['Y']
COLLATE > 'works_cost' < ['Pruning cost', 'Staking cost']
```

- **Each `CATEGORISE` action on a list fills the next place**, and leaves that place empty on a row it does not match. So every row's list has a place for each action, in the actions' order.
- **`COLLATE` keeps its columns' order**, an empty cell an empty place. `~` is a place with no column, as `['Pruning cost', ~]`, so two lists can be kept in action.

The columns are declared before the crosswalk is made, as any others are:

```
whyqd schema field trees.schema Pruned --categories-from trees.data
whyqd schema field trees.schema Staked --categories-from trees.data
whyqd schema field trees.schema "Pruning cost" --type number --decimal-char ,
whyqd schema field trees.schema "Staking cost" --type number --decimal-char ,
whyqd crosswalk new --source trees.schema --destination works-lists.json --output works.crosswalk
whyqd crosswalk add works.crosswalk --file works.txt
whyqd transform run works.crosswalk trees.data --output works.parquet
```

## Changing actions

`whyqd crosswalk show FILE` lists them, each by its place from 0. `crosswalk remove FILE 3` takes one out, and those after it move up one. `crosswalk add --before 3` puts one ahead of the action now at 3; without it, an action goes last.
