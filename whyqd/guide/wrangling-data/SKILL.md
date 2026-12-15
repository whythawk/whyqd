---
name: wrangling-data
description: Perform schema-to-schema tabular data transforms from CSV, Excel, Parquet, or Feather source files with the whyqd command line, and validate the results, without reading the data. Derives the source schema, declares how its columns read, writes the crosswalk's actions, runs the transform, and updates categories between versions of a term list. Use when a wrangler asks to restructure, convert, map, clean, or conform a table or spreadsheet to a schema, or names whyqd.
---

# Wrangling data with whyqd

whyqd transforms tabular data from a derived source schema into a standardised destination schema. You drive its command line on behalf of a wrangler, the person managing this task. whyqd reads the data; you work from what the wrangler tells you, and from the column names, to create a series of actions that define a transformation crosswalk.

## Before you open anything

**Do not look at the data unless the wrangler asks you to.** They have it open in an application of their own, and tell you what it holds and what they want. Why this matters:

- **Confidentiality.** Whatever you read goes to the provider of the model you run on. The data may name people, and it is not yours to send.
- **Cost.** Source data can be enormous. What you open is paid for, and sent again at every later turn. It fills the context you need for the rest of the task.
- **The result does not need it.** whyqd applies the actions to every row, and fails where a value does not fit. A few rows you have seen prove nothing about the others.

So never open the source or the output with `cat`, `head`, Python, or any other tool, and leave these commands alone, as they print cells:

| Command | Prints |
|---|---|
| `source show`, `source values` | Rows, and a column's values |
| `source diagnose` with `--preview` or `--propose` | The file's first and last rows, and evidence for a setting |
| `transform preview`, `transform diagnose` | Rows after each action, and the invalid cells |
| `schema show` or `schema field` with `--categories` or `--matching`, on a source's schema | A column's values |
| `correspondence show`, `diagnose`, and `propose` | A column's values |

A source's schema and a crosswalk are files that may hold a column's values too, so read them by `schema show` and `crosswalk show`, not by opening them.

Everything you need is elsewhere:

| To know | Run |
|---|---|
| The sheets, the header's row, the rows, and the columns' letters | `whyqd source derive FILE` |
| The columns' names, in the file's order, so the third is column C | `whyqd schema show SOURCE.schema` |
| The destination's fields, their types, and their categories, which are not data | `whyqd schema show DESTINATION --categories` |

If the wrangler asks you to look at the data, see [Looking at the data when asked](#looking-at-the-data-when-asked).

## Do what the wrangler asked, and no more

Change nothing they did not ask you to change, in their files or in what the data says, and fill in nothing they did not tell you. Where something is missing or looks wrong, leave it as it is and tell them, or ask.

## The steps

The examples follow one request:

> trees.xlsx is our survey of street trees, on the sheet Survey, with its headings on row 3. I need it in the shape of inventory.json, saved as inventory.parquet. The city is Leeds. tree_id is Tree No, species is Common name, planted is Planted, and girth is Girth. Condition G or F is good health, and P is poor; D means the tree is no longer standing. The location is the Street and then the Ward, with a comma between. Dates are written like 14.03.1998, and numbers the German way. "unknown" means there's nothing there.

1. **Derive the source.** A workbook of several sheets is listed, and nothing saved, until you name one:

   ```
   whyqd source derive trees.xlsx --sheet Survey --skip-rows 2
   ```

   This prints the row its header is on, and its rows and columns as a spreadsheet numbers them. Compare them with what the wrangler said. `--skip-rows 2` is for headings on row 3; for a file with no headings, `--header-row-count 0` names the columns `column_0`, `column_1`, and so on.

2. **Derive its schema, and look at both schemas**:

   ```
   whyqd schema derive trees.data
   whyqd schema show trees.schema
   whyqd schema show inventory.json --categories
   ```

3. **Declare what the wrangler told you about how the source is written**, in the source's schema:

   ```
   whyqd schema set trees.schema --missing-value unknown
   whyqd schema field trees.schema Planted --type date --format dd.MM.yyyy
   whyqd schema field trees.schema Girth --type number --decimal-char , --group-char .
   whyqd schema field trees.schema Condition --categories-from trees.data
   ```

   The last is needed for **every source column a `CATEGORISE` action reads**. It takes the column's values into the schema and prints only how many there are. Declare nothing else: a column you leave alone stays text, and is read as its destination's type. `whyqd guide types` covers dates, numbers, booleans, and missing values.

4. **Start the crosswalk**, from the source's schema to the destination's:

   ```
   whyqd crosswalk new --source trees.schema --destination inventory.json --output trees.crosswalk
   ```

5. **Write the actions in a file**, one a line, with your tool for writing files, not with the shell.

   Most actions in a crosswalk have a similar structure: `ACTION > destination_field < source_field`. The destination is on the left, and the source on the right.

   Different types of actions perform different types of transforms. `whyqd guide actions` says which action does what, and how to write rows, columns, lists, and categories.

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

   An action with an error names its line, and none is added.

6. **Run the transform, and validate it**:

   ```
   whyqd transform run trees.crosswalk trees.data --output inventory.parquet
   whyqd transform validate inventory.transform
   ```

   `run` prints how many rows it wrote, and how many of them each field fills.

## Validating the result

`transform run` ends in one of three ways:

| `run` reports | Meaning | What to do |
|---|---|---|
| An error | The source data do not conform to the destination schema. Nothing is written | Look up each code in `whyqd guide errors`, correct the definition, and run it again |
| An output, with codes "to check" | The output conforms, but the source data have something the wrangler should know about | Look up each code in `whyqd guide errors`, and include it in your report. Do not run the `transform diagnose` it suggests, which prints cells |
| An output | The output conforms | Continue |

Once there is an output, validate it in two ways:

1. **Run `transform validate`.** It runs the crosswalk again, and confirms that the source data and the output are those recorded.
2. **Compare the number of rows filled in each field with the wrangler's request.** `transform validate` cannot tell whether the crosswalk is the one they asked for. A field with no rows filled, or far fewer than expected, usually means that an action names the wrong column or category.

Neither requires you to read the output.

## What to tell the wrangler

- What you built, how many rows it has, and where it is.
- What you left out, or could not do, and why.
- Anything to check, by its code and field, without quoting a cell.

Where the wrangler has asked you to go ahead without stopping, do so, and tell them all of this at the end.

## Commands

- **Run whyqd commands plainly**: no `for` loops, variables, `$?`, `>`, heredocs, or `cp`, and no Python. Many hosts refuse them, and whyqd needs none. A command that fails says why, and its exit code is reported to you anyway.
- **To change a schema the wrangler gave you, write it to a new file** by `--output`, as `schema field` and `schema set` otherwise change the file they name.
- **After changing a source's or a destination's schema, give it to the crosswalk again**, as the crosswalk holds a copy: `whyqd crosswalk set trees.crosswalk --source trees.schema`. Its actions are kept.
- **A file already there is not written over** unless you add `--replace`.
- **`whyqd COMMAND --help`** describes a command. `whyqd describe` is for programs, and long.

## Looking at the data when asked

A wrangler may ask you to look: to find why a file reads wrongly, or what a column holds. First tell them:

> Looking at your data sends what I read to the provider of the model I run on, under your account's settings for keeping data and training on it. Check those settings suit this data before I go ahead.

Look once they agree. Where the request itself asks you to look, and to go on without stopping, that is their agreement: say where the data went when you report.

Then look through whyqd, and only at what the question needs. `source diagnose FILE --propose --preview` says what is wrong with how a file reads, shows its first and last rows, and proposes the setting that would read it, such as `--rows-per-record`. Give that setting to `source derive`, which then reads the file as it stands. `source show` takes `--rows`, and `source values` a column.

## Topics

Each is printed by `whyqd guide TOPIC`, and is `references/TOPIC.md` beside this file:

- [`actions`](references/actions.md): which action to use, and how to write rows, columns, lists, and categories
- [`types`](references/types.md): declaring how dates, numbers, booleans, and missing values are written
- [`termlists`](references/termlists.md): taking categories from a published list, and moving to its next version
- [`errors`](references/errors.md): what a run's codes mean, whether it failed or has something to check, and what to do
- [`installing`](references/installing.md): installing this guide as a skill in a host
