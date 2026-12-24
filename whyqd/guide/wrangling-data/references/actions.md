# Writing actions

Most actions have a similar structure: `ACTION > destination_field < source_field`. The three that remove rows, `DELETE_ROWS`, `DEBLANK`, and `DEDUPE`, have no destination or source field. Write names in single quotes, exactly as `schema show --all` prints them, and a list of names in square brackets. `whyqd crosswalk actions NAME` describes an action, with its script template and examples.

## Which action

| To | Use |
|---|---|
| Rename a column, with its values unchanged | `RENAME > 'species' < ['Common name']` |
| Create a field with the same value in every row | `NEW > 'city' < ['Leeds']` |
| Assign a column's terms to a destination term | `CATEGORISE > 'health'::'good' < 'Condition'::['G', 'F']` |
| Assign a term wherever a column has any value, such as a date, or an amount that is not zero | `CATEGORISE > 'works'::'staked' < 'Staking cost'::[True]`, [below](#categories) |
| Join the text of several columns | `UNITE > 'location' < ', '::['Street', 'Ward']` |
| Separate one column's text into several fields | `SEPARATE > ['street', 'ward'] < ', '::['Place']` |
| Select the value from the last of several columns that has one | `SELECT > 'girth' < ['Girth 2022', 'Girth 2023']` |
| Select the value with the newest associated date, or the oldest | `SELECT_NEWEST > 'girth' < ['Girth A' + 'Date A', 'Girth B' + 'Date B']`, or `SELECT_OLDEST` |
| Select the later of two dates | `SELECT_NEWEST`, with each date associated with itself: `['Planted' + 'Planted', 'Moved' + 'Moved']` |
| Add and subtract columns | `CALCULATE > 'total' < [+ 'Pruning cost', - 'Grant']` |
| Collate several columns into a list | `COLLATE > 'works_cost' < ['Pruning cost', 'Staking cost']` |
| Pivot columns into rows, from wide to long | `PIVOT_LONGER`, [below](#rows-and-columns) |
| Pivot heading rows into a field of the rows beneath them | `PIVOT_CATEGORIES`, [below](#rows-and-columns) |
| Delete rows by number | `DELETE_ROWS`, [below](#rows-and-columns) |
| Remove blank rows, or duplicate rows | `DEBLANK`, or `DEDUPE` |

**An action refers only to fields in the two schemas.** It writes destination fields. It reads source fields, or a destination field that an earlier action produced: `SEPARATE` can read the names a pivot produced, for example. `CATEGORISE` reads only source fields. A name in both schemas refers to the source field. A destination field with no action is left out of the output.

**`SEPARATE` does not report a row without the separator.** The row's whole value goes in the first field, and the others are empty. The separator must match exactly, spaces included, and `source derive --trim both` strips the space from the start of a cell. Separate at the mark alone: `' ('` separates `12 (estimated)`, but not `(estimated)`, and `'('` separates both. Then strip the spaces left at the ends of the parts by importing the output with `--trim both`.

## A file of actions

Write the actions in a file and add them by `whyqd crosswalk add FILE.crosswalk --file actions.txt`. One command then adds them all. Blank lines, and lines starting with `#`, are ignored.

**Always use a file for an action if a column's name contains `` ` ``, `$`, `"`, or `%`.** A shell interprets these inside quotes, and may run the text between backticks. The publisher chose the column's name, so never write such a name in a command.

## Rows and columns

For an action that reads many rows or columns, write the script without them, and specify them after it, by the row numbers and column letters a spreadsheet shows. The command that adds the action then needs `--data`. This is `girths.txt`:

```
DELETE_ROWS --rows 4
PIVOT_LONGER > ['measured', 'girth'] --columns B:D
RENAME > 'tree_id' < ['Tree No']
```

It is for a sheet with the trees in column A, a year in each of columns B to D, and a note on row 4:

```
whyqd source derive trees.xlsx --sheet Girths --output girths.data
whyqd schema derive girths.data
whyqd crosswalk new --source girths.schema --destination girths.json --output girths.crosswalk
whyqd crosswalk add girths.crosswalk --file girths.txt --data girths.data
whyqd transform run girths.crosswalk girths.data --output girths.parquet
```

- **`--rows`** specifies row numbers as a spreadsheet shows them, as `--rows 2:9,40`. Rows skipped above the header, or deleted by an earlier action, do not change them.
- **`--columns`** specifies column letters, as `--columns B:D`, instead of a list of names in the script.
- **`PIVOT_LONGER`** has two destination fields: the first for the columns' names, and the second for their values. No later action can read a column it pivots.
- **`PIVOT_CATEGORIES > 'district' < 'Tree No' --rows 2,18,33`** assigns each heading to the rows beneath it, up to the next heading, and removes the heading rows.

## Two crosswalks

**Try one crosswalk first.** It is enough for most sources, column names included: `PIVOT_LONGER` writes them as they are, `source derive --name` corrects them as you import the file, and `CATEGORISE` assigns a term wherever a column has a value.

If you cannot get from the source to the destination in one, because an action must read what an earlier one produced and cannot, use two. Between them is a **convenience schema**, which you design to make the transform easier. The output of the first crosswalk is the source of the second.

For example, the sheet Wards has a row for each ward, and the number of trees in the columns Young oaks, Old oaks, and Elms. The destination has a row for each number, and its `kind` is `oak` or `elm`. Two columns are the same kind, so their names must be mapped after the pivot, and `CATEGORISE` reads only source fields.

Write the convenience schema as a JSON file, with every field a `string` and no constraints. This is `tidy.json`:

```
{
  "name": "tidy",
  "fields": [
    {"name": "ward", "type": "string"},
    {"name": "column", "type": "string"},
    {"name": "trees", "type": "string"}
  ]
}
```

The first crosswalk pivots the sheet:

```
whyqd source derive trees.xlsx --sheet Wards --output wards.data
whyqd schema derive wards.data
whyqd crosswalk new --source wards.schema --destination tidy.json --output tidy.crosswalk
whyqd crosswalk add tidy.crosswalk "PIVOT_LONGER > ['column', 'trees']" --columns B:D --data wards.data
whyqd crosswalk add tidy.crosswalk "RENAME > 'ward' < ['Ward']"
whyqd transform run tidy.crosswalk wards.data --output tidy.parquet
```

`tidy.parquet` is now a source, and `tidy.json` is its source schema. The second crosswalk maps the names:

```
whyqd source derive tidy.parquet
whyqd schema field tidy.json column --categories-from tidy.data
whyqd crosswalk new --source tidy.json --destination kinds.json --output kinds.crosswalk
whyqd crosswalk add kinds.crosswalk "RENAME > 'ward' < ['ward']"
whyqd crosswalk add kinds.crosswalk "RENAME > 'trees' < ['trees']"
whyqd crosswalk add kinds.crosswalk "CATEGORISE > 'kind'::'oak' < 'column'::['Young oaks', 'Old oaks']"
whyqd crosswalk add kinds.crosswalk "CATEGORISE > 'kind'::'elm' < 'column'::['Elms']"
whyqd transform run kinds.crosswalk tidy.data --output kinds.parquet
```

Validate both transforms, and tell the wrangler to keep the files of both. The second validates the output from `tidy.parquet`, and only the first validates `tidy.parquet` from the source.

## Categories

- **Derive a source field's categories first**: `whyqd schema field trees.schema Condition --categories-from trees.data`, then `crosswalk set --source` if the crosswalk exists already.
- **To assign a term wherever a column has any value, do not list its values.** Specify `--categories-as-boolean` for the source field instead of `--categories-from`, and write the source term as `[True]`, without quotes. `[False]` is every row where the column is blank. Specify the column's `--type` too: `number` for an amount or a `1` and `0`, `date` for a date, or `boolean` with its `--format`, such as `Y|N`. In a text field, anything but a blank is a value: `0`, `N`, and `-` are all `[True]`, with no warning.
- **Write source terms exactly as the wrangler wrote them**, including capitals. A term that is not in the column is an error, which lists the nearest that are.
- **Write a destination term as `schema show --categories --all` lists it**, in quotes. For a boolean field, write `True` or `False`, without quotes: `CATEGORISE > 'standing'::False < 'Condition'::['D']`.
- **A source term that no action assigns leaves the destination field empty**, as does an empty cell.

## Lists

A list field contains several values in each row. If the destination field is not a list, and the wrangler wants one, change a copy of the schema:

```
whyqd schema field works.json works --type list --output works-lists.json
whyqd schema field works-lists.json works_cost --type list --item-type number
```

`--item-type` specifies the type of the items, which is text by default. Here, a tree was pruned where Pruned is Y, and staked wherever its Staking cost is not zero. This is `works.txt`, for a list of each tree's works, and a list of their costs in the same order:

```
RENAME > 'tree_id' < ['Tree No']
CATEGORISE > 'works'::'pruned' < 'Pruned'::['Y']
CATEGORISE > 'works'::'staked' < 'Staking cost'::[True]
COLLATE > 'works_cost' < ['Pruning cost', 'Staking cost']
```

- **Each `CATEGORISE` action adds one item to the list**, in the order of the actions. The item is empty in a row whose source term the action does not assign. Every row's list has the same number of items.
- **`COLLATE` adds one item for each column**, in the order you write them. An empty cell is an empty item. `~` adds an empty item with no column, as `['Pruning cost', ~]`, so that the items of two lists correspond.

Define the source fields before you create the crosswalk, as for any other:

```
whyqd schema field trees.schema Pruned --categories-from trees.data
whyqd schema field trees.schema "Pruning cost" --type number --decimal-char ,
whyqd schema field trees.schema "Staking cost" --type number --decimal-char , --categories-as-boolean
whyqd crosswalk new --source trees.schema --destination works-lists.json --output works.crosswalk
whyqd crosswalk add works.crosswalk --file works.txt
whyqd transform run works.crosswalk trees.data --output works.parquet
```

## Changing actions

`whyqd crosswalk show FILE` lists the actions, each with its place, counted from 0. `crosswalk remove FILE 3` removes the action at 3, and those after it move up one place. `crosswalk add --before 3` adds an action before the one at 3. Without `--before`, an action is added last.
