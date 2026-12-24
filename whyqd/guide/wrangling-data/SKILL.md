---
name: wrangling-data
description: Perform schema-to-schema tabular data transforms from CSV, Excel, Parquet, or Feather source files with the whyqd command line, and validate the results, without reading the data. Derives the source schema, specifies how its columns are written, defines the crosswalk's actions, runs the transform, and updates categories between versions of a term list. Use when a wrangler asks to restructure, convert, map, clean, or conform a table or spreadsheet to a schema, or names whyqd.
---

# Wrangling data with whyqd

whyqd transforms tabular data from a derived source schema into a standardised destination schema. You drive its command line on behalf of a wrangler, the person managing this task. whyqd reads the data; you work from what the wrangler tells you, and from the column names, to create a series of actions that define a transformation crosswalk.

## Before you open anything

**Do not look at the data unless the wrangler asks you to.** They have it open in an application of their own, and tell you what it contains and what they want. Why this matters:

- **Confidentiality.** Whatever you read goes to the provider of the model you run on. The data may name people, and it is not yours to send.
- **Cost.** Source data can be enormous. Whatever you open is paid for, is sent again at every later turn, and fills the context you need for the rest of the task.
- **The result does not need it.** whyqd performs the actions on every row, and fails if a value is invalid. A few rows you have seen tell you nothing certain about the others.

**Never open the source or the output** with `cat`, `head`, Python, or any other tool. **Do not run these commands**, as they print cells:

| Command | Prints |
|---|---|
| `source show`, `source values` | Rows, and a column's values |
| `source diagnose` | Any cell a finding describes, and with `--preview`, the file's first and last rows |
| `transform preview`, `transform diagnose` | Rows after each action, and the invalid cells |
| `schema show` or `schema field` with `--categories` or `--matching`, on a source schema | A column's values |
| `crosswalk diagnose` with `--data` | A column's terms that the crosswalk is missing |
| `correspondence show`, `diagnose`, and `propose` | A column's values |

A source schema and a crosswalk may also contain a column's values. Read them by `schema show` and `crosswalk show`, and do not open them.

Everything you need is elsewhere:

| To know | Run |
|---|---|
| The sheets, the header's row, the rows, and the columns' letters | `whyqd source derive FILE` |
| The columns' names, in the file's order: the third is column C | `whyqd schema show SOURCE.schema --all` |
| The destination's fields, their types, and their categories, which are not data | `whyqd schema show DESTINATION --categories --all` |

If the wrangler asks you to look at the data, see [Looking at the data when asked](#looking-at-the-data-when-asked).

## Do what the wrangler asked, and no more

Change nothing they did not ask you to change, in their files or in the data, and add nothing they did not tell you. If something is missing or looks wrong, leave it as it is and tell them, or ask.

## A complete transform

The examples follow one request:

> trees.xlsx is our survey of street trees, on the sheet Survey, with its headings on row 3. I need it in the shape of inventory.json, saved as inventory.parquet. The city is Leeds. tree_id is Tree No, species is Common name, planted is Planted, and girth is Girth. Condition G or F is good health, and P is poor; D means the tree is no longer standing. The location is the Street and then the Ward, with a comma between. Dates are written like 14.03.1998, and numbers the German way. "unknown" means there's nothing there.

1. **Derive the data source.** For a workbook of several sheets, specify one. Otherwise, whyqd lists its sheets and saves nothing:

   ```
   whyqd source derive trees.xlsx --sheet Survey --skip-rows 2
   ```

   This prints the header's row, and the row numbers and column letters as a spreadsheet shows them. Compare them with what the wrangler told you. `--skip-rows 2` is for a header on row 3. For a file with no header, `--header-row-count 0` names the columns `column_0`, `column_1`, and so on.

2. **Derive the source schema, and read both schemas**:

   ```
   whyqd schema derive trees.data
   whyqd schema show trees.schema --all
   whyqd schema show inventory.json --categories --all
   ```

   Without `--all`, long names and lists are cut. If a destination field has hundreds of categories, as one from a term list may, leave out `--categories`, and find the ones you need by `whyqd schema field DESTINATION FIELD --matching TEXT`.

3. **Specify what the wrangler told you about how the source data are written**, in the source schema:

   ```
   whyqd schema set trees.schema --missing-value unknown
   whyqd schema field trees.schema Planted --type date --format dd.MM.yyyy
   whyqd schema field trees.schema Girth --type number --decimal-char , --group-char .
   whyqd schema field trees.schema Condition --categories-from trees.data
   ```

   The last is needed for **every source column a `CATEGORISE` action reads**. It derives the field's categories from the column's values, and prints only how many there are. If the action is for any value in the column, such as an amount that is not zero, specify `--categories-as-boolean` instead, as `whyqd guide actions` describes. Specify nothing else: any other field is text, and its values are coerced to the destination field's type. `whyqd guide types` covers dates, numbers, booleans, and missing values.

4. **Create the crosswalk**, from the source schema to the destination schema:

   ```
   whyqd crosswalk new --source trees.schema --destination inventory.json --output trees.crosswalk
   ```

   One crosswalk is enough for most sources. Only if you cannot get from the source to the destination in one, consider two, as `whyqd guide actions` describes.

5. **Write the actions in a file**, one a line, with your tool for writing files, not with the shell. If you have no such tool, add each action by its own command, as `whyqd crosswalk add --help` shows.

   Most actions in a crosswalk have a similar structure: `ACTION > destination_field < source_field`. The destination is on the left, and the source on the right.

   Different types of actions perform different types of transforms. `whyqd guide actions` describes what each action does, and how to write rows, columns, lists, and categories.

   This is `actions.txt`:

   ```
   NEW > 'city' < ['Leeds']
   RENAME > 'tree_id' < ['Tree No']
   RENAME > 'species' < ['Common name']
   RENAME > 'planted' < ['Planted']
   RENAME > 'girth' < ['Girth']
   CATEGORISE > 'health'::'good' < 'Condition'::['G', 'F']
   CATEGORISE > 'health'::'poor' < 'Condition'::['P']
   CATEGORISE > 'standing'::False < 'Condition'::['D']
   UNITE > 'location' < ', '::['Street', 'Ward']
   ```

   Then add them all at once, and check them:

   ```
   whyqd crosswalk add trees.crosswalk --file actions.txt
   whyqd crosswalk validate trees.crosswalk --data trees.data
   ```

   If any action has an error, the error reports its line, and no action is added.

6. **Run the transform, and validate it**:

   ```
   whyqd transform run trees.crosswalk trees.data --output inventory.parquet
   whyqd transform validate inventory.transform
   ```

   `run` prints the number of rows in the output, and how many of them have a value in each field.

## Validating the result

`transform run` ends in one of three ways:

| `run` reports | Meaning | What to do |
|---|---|---|
| An error | The source data do not conform to the destination schema. Nothing is written | Look up each code in `whyqd guide errors`, correct the definition, and run it again |
| An output, with warnings | The output conforms, but the source data have something the wrangler should know about | Look up each code in `whyqd guide errors`, and report it with its fields and how many cells it counts. Do not run the `transform diagnose` it suggests, which prints cells |
| An output | The output conforms | Continue |

Once there is an output, validate it in two ways:

1. **Run `transform validate`.** It runs the crosswalk again, and confirms that the source data and the output are those recorded.
2. **Compare the number of rows filled in each field with the wrangler's request.** `transform validate` cannot tell whether the crosswalk is the one they asked for. A field with no rows filled, or far fewer than expected, usually means that an action names the wrong column or category. A row of a list field is counted if at least one of its items has a value.

Neither requires you to read the output.

## What to tell the wrangler

- What the output is, how many rows it has, and where you saved it.
- What you left out, or could not do, and why.
- Any warning, by its code and fields, without quoting a cell.

Where the wrangler has asked you to go ahead without stopping, do so, and tell them all of this at the end.

## The next file from the same publisher

Use the crosswalk again. Do not write a new one. This is for trees-2027.xlsx, the next survey:

1. **Import the file with the same settings as the last**:

   ```
   whyqd source derive trees-2027.xlsx --sheet Survey --skip-rows 2
   ```

   If it has more columns than the last, tell the wrangler. The crosswalk ignores a new column.

2. **Run the crosswalk, and validate the output**:

   ```
   whyqd transform run trees.crosswalk trees-2027.data --output inventory-2027.parquet
   whyqd transform validate inventory-2027.transform
   ```

3. **If `run` fails with `column-missing`**, a column that an action reads has been renamed or removed. Ask the wrangler which column to use, and correct the crosswalk, as `whyqd guide errors` describes.

4. **If `run` warns of `term-unlisted`, the output is incomplete.** The file has terms that the crosswalk does not assign. Tell the wrangler the field and how many cells, and ask what the new terms are and mean. Then update the crosswalk, as `whyqd guide errors` describes, and run it again.

The first output and its transform are unchanged. If the wrangler expects more files with new terms, suggest a correspondence, as `whyqd guide termlists` describes.

## Commands

- **Run whyqd commands plainly**: no `for` loops, variables, `$?`, `>`, heredocs, or `cp`, and no Python. Many hosts refuse them, and whyqd needs none. A command that fails reports the reason, and your host reports its exit code.
- **To change a schema the wrangler gave you, save it to a new file** by `--output`. Without it, `schema field` and `schema set` change the original.
- **After changing a source or destination schema, update the crosswalk's copy of it**: `whyqd crosswalk set trees.crosswalk --source trees.schema`. Its actions are preserved.
- **To add a field that the wrangler asks for**, add `--add` to `schema field`: `whyqd schema field inventory.json notes --add --type string --output inventory-notes.json`.
- **To save the wrangler's reason for an action**, add that action by its own command, with `--reason "TEXT"`. A file of actions cannot contain reasons. Use the wrangler's reason, and not one of your own.
- **To credit a source, or the wrangler's work**, run `whyqd cite FILE --author NAME --title TITLE`, on any saved definition. Use only what the wrangler told you, and never complete a citation yourself.
- **An existing file is not overwritten** unless you add `--replace`.
- **`whyqd COMMAND --help`** describes a command. `whyqd describe` prints the same as JSON, and is long.

## Looking at the data when asked

A wrangler may ask you to look at the data, to find why a file does not open correctly, or what a column contains. First tell them:

> Looking at your data sends what I read to the provider of the model I run on, under your account's settings for keeping data and training on it. Check those settings suit this data before I go ahead.

Look once they agree. Where the request itself asks you to look, and to go on without stopping, that is their agreement. Tell them where the data were sent when you report.

Then use whyqd to look, and only at what the question needs. `source diagnose FILE --propose --preview` reports any error in opening a file, shows its first and last rows, and proposes the setting that would correct it, such as `--rows-per-record`. Run `source derive` with that setting, and leave the file unchanged. `source show` shows the rows specified by `--rows`, and `source values` the values of a column.

## Topics

Each is printed by `whyqd guide TOPIC`, and is `references/TOPIC.md` beside this file:

- [`actions`](references/actions.md): which action to use, and how to write rows, columns, lists, and categories
- [`types`](references/types.md): specifying how dates, numbers, booleans, and missing values are written
- [`termlists`](references/termlists.md): deriving categories from a published term list, and updating to its next version
- [`errors`](references/errors.md): what each error's and warning's code means, and what to do
- [`installing`](references/installing.md): installing this guide as a skill in a host
