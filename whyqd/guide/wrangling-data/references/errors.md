# Errors and warnings

A command that fails changes nothing. Its message describes what to do, and ends with a code, as `[whyqd:category-unknown]`. `transform run` is the exception: it reports its errors only by their codes, which are listed here.

| Exit code | Means |
|---|---|
| 0 | The command succeeded, though it may have warnings |
| 1 | The data, a definition, or an action has an error |
| 2 | The command is not written correctly. Read its `--help` |
| 3 | Part of whyqd is not installed. Tell the wrangler which part, from the message, so that they can install it |
| 4 | A file is not the one recorded, as it has changed since. Tell the wrangler |

Your host may refuse a command before whyqd receives it, because of how it is written. If so, run the whyqd command on its own.

## A transform that fails: `transform-failed`

The message reports each field with an error, how many of its cells are invalid, the first row, and one or more of these codes. The usual cause is that the source schema does not specify how the column is written. Correct the source schema, as `whyqd guide types` describes, update the crosswalk by `crosswalk set --source`, and run the transform again.

| Code | Means | Do |
|---|---|---|
| `not-in-format` | The values do not match the date's pattern | Correct `--format`, or add `--alternate-format` |
| `two-readings` | The values have two possible meanings, as `01/02/2024` | Specify `--format` |
| `grouping-mismatch` | The values do not match the number's marks | Correct `--decimal-char` and `--group-char` |
| `undeclared-character` | The values contain something that is not part of a number | Specify `--currency-mark` for a currency, or `schema set --missing-value` for text that means there is no value. If the message names `,` or `.`, ask the wrangler whether it marks the decimal or groups the digits, and specify `--decimal-char` and `--group-char` |
| `missing-spaces` | The values are one of the schema's missing values with spaces around it | Import the file again with `source derive --trim both` and `--replace`, or specify `schema set --missing-value` with the spaces |
| `no-number` | The values contain no number | Specify `schema set --missing-value`, if the text means there is no value |
| `impossible-date` | The values are dates that do not exist | Tell the wrangler, with the first row |
| `constraint-required`, `constraint-unique`, and others | The values do not meet a constraint of the destination schema | Tell the wrangler, with the first row |
| `type-conflict` | The source field's type cannot be coerced to the destination field's | Correct the source field's `--type` |

If what the wrangler told you does not resolve the error, **do not look at the data, and do not guess**. Tell them the field, how many cells are invalid, and the first row, which they can find in the file, and ask how the values are written.

## A column that is missing: `column-missing`

An action reads a column that the file does not have, usually because the publisher has renamed or removed it. The message names the column and the action.

1. **Derive a source schema from the new file**, and list its columns by `schema show --all`.
2. **Ask the wrangler which column to use**, even if one looks the same. If the names look nothing like those in the file, the header is on another row: correct the settings of `source derive` instead.
3. **Specify the new schema's fields as the last one's were**: types, formats, missing values, and categories.
4. **Remove each action that reads the old name**, by `crosswalk remove`. Start with the last, as removing an action changes the places of those after it.
5. **Update the crosswalk by `crosswalk set --source`**. It fails while an action still reads the old name.
6. **Add each action again**, with the new name, by `crosswalk add --before` its old place. Start with the first.

## An output with warnings

The output is saved, and conforms to the destination schema. `transform run` prints each warning's code, how many fields and cells have it, and the first few fields. Include them in your report to the wrangler.

| Code | Means |
|---|---|
| `stored-as-other-type` | The crosswalk uses some cells as text that the workbook stores as numbers or dates, as Excel does with a reference that looks like a number. A date becomes text in the form `2025-04-01`, never a serial number. The publisher can confirm whether anything was lost, such as a leading zero |
| `currency-read`, `sign-read`, `percent-read`, `marks-read` | A number was coerced although it has a mark that the source schema does not specify. Specify the mark to confirm it |
| `date-order-read`, `month-name-read`, `serial-read` | A date was coerced although the source schema does not specify how it is written. Specify it to confirm it |
| `integer-rounded` | A number with a fraction was rounded to an integer |
| `time-dropped` | A time was removed from a date |
| `several-currencies` | The amounts are in more than one currency |
| `term-deprecated` | An action assigns a term that its term list has retired. See `whyqd guide termlists` |
| `dates-swapped` | Excel may have exchanged the day and month of every date that the column stores. See [Dates that Excel may have swapped](#dates-that-excel-may-have-swapped-dates-swapped) |
| `value-unlisted` | The destination field contains values that are none of its categories, because an action copied them from the source. If the action names the wrong column or field, correct it. Otherwise, ask the wrangler which category each value belongs to |
| `term-unlisted` | A source field that `CATEGORISE` reads contains terms that its schema does not list, usually because the crosswalk was written for an earlier source. Those cells have no term in the output. Tell the wrangler how many there are, and ask what the new terms are and mean. `crosswalk diagnose --data` lists them, for the wrangler to run, as they are cells of the data. Then derive the field's categories again with `schema field --categories-from`, update the crosswalk by `crosswalk set --source`, and add an action for each term |

## What `crosswalk diagnose` and `crosswalk derive` report

Neither is an error, and the crosswalk is still valid. Tell the wrangler each one, and change nothing until they decide.

| Code | Means | Do |
|---|---|---|
| `presence-text` | An action assigns a term wherever a text field has a value, so `0` and `N` count as values | Ask how the values are written, and specify the field's type, as `whyqd guide types` describes |
| `terms-together` | One source term, or one column, is assigned several terms in a list field, so each such row has them all | Ask whether every row should |
| `category-overwritten` | Several actions assign a term to a field of one value, so where several apply, the last replaces the others | Ask which term wins, or whether the field should be a list |
| `list-items` | What fills each item of a list field, item by item | Check that each list you will read side by side, such as terms and their amounts, has its items in the same order |
| `column-term` | A column's name is a term that a correspondence maps | Ask the wrangler which field is meant, as `whyqd guide termlists` describes |
| `mapping-unreviewed` | A proposed mapping is not yet accepted, so no action is derived from it | Show it to the wrangler. Accept it by `correspondence review` if they confirm it |
| `mapping-categorised` | A column maps to a field with categories | Assign its terms with `CATEGORISE` |
| `mapping-several`, `mapping-in-use` | A column or field has several mappings, or an action already uses it | Tell the wrangler |

## Dates that Excel may have swapped: `dates-swapped`

When Excel opens dates written day first, such as `01/04/2024`, with settings for month first, it stores 1 April as 4 January. It cannot read `13/04/2024`, so it leaves that as text. It does the same to dates written month first, such as `04/13/2024`, with settings for day first. The warning is for a column that an action reads, divided in this way: none of its stored dates has a day above 12, and every date left as text has. Its count is the number of stored dates, in all the columns it names.

If Excel did this to a column, it did it to every date the column stores, and the dates left as text are right. A wrangler who says that "some" of a column's dates are swapped means the stored ones. The correction changes all of those, and none of the text.

**This is evidence, not proof. Do not correct the dates unless the wrangler tells you to.** Tell them:

- the columns, and how many stored dates they have in all
- that the output has those dates as Excel stored them, and may have the wrong day and month
- that they can check one of them with the publisher, or against the original data
- that whyqd can correct them all, if they are swapped

If they tell you to, specify the pattern of the stored dates for each column in the source schema, update the crosswalk, and run the transform again:

```
whyqd schema field trees.schema Planted --type date --format dd.MM.yyyy --cell-format yyyy-dd-MM
whyqd crosswalk set trees.crosswalk --source trees.schema
whyqd transform run trees.crosswalk trees.data --output inventory.parquet --replace
```

`--format` is how the dates left as text are written. `--cell-format` is always `yyyy-dd-MM`, whatever the text's pattern. If `transform run` still prints the warning, the dates are not corrected. Once they are, tell the wrangler that the dates were corrected, as any application that corrects them again would reverse it.
