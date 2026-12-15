# Errors, and things to check

A command that fails changes nothing, and its message says what to do, ending with a code, as `[whyqd:category-unknown]`. A run that fails is the exception: it names its errors by code alone, and they are listed here.

| Exit code | Means |
|---|---|
| 0 | Done, though there may be something to check |
| 1 | The data, a definition, or an action has an error |
| 2 | The command was written wrongly: read its `--help` |
| 3 | Part of whyqd is not installed. Tell the wrangler which the message names; they install it |
| 4 | A file is not the one recorded. Tell the wrangler: something changed after it was made |

A host may refuse a command before whyqd sees it, for how it is written and not for what it does: run the whyqd command alone.

## A run that fails: `transform-failed`

It names each field with an error, how many cells, the first row, and these codes. The cause is nearly always how the source is written, and the cure a declaration in its schema: `whyqd guide types`. Then `crosswalk set --source`, and run again.

| Code | Means | Do |
|---|---|---|
| `not-in-format` | Cells do not fit the date's pattern | Correct `--format`, or add `--alternate-format` |
| `two-readings` | Cells could be read two ways, as `01/02/2024` | Declare `--format` |
| `grouping-mismatch` | Cells do not fit the number's marks | Correct `--decimal-char` and `--group-char` |
| `undeclared-character` | Cells hold something that is not part of a number | `--currency-mark` for a currency, or `schema set --missing-value` for text that means nothing |
| `no-number` | Cells hold no number | `schema set --missing-value`, if that text means nothing |
| `impossible-date` | Cells name a day there is not | Tell the wrangler, with the first row |
| `constraint-required`, `constraint-unique`, and others | Cells break a rule of the destination's schema | Tell the wrangler, with the first row |
| `type-conflict` | The source's type cannot become the destination's | Correct the source field's `--type` |

Where what the wrangler told you does not settle it, **do not look, and do not guess**: tell them the field, how many cells, and the first row, which they can find in the file, and ask how it is written.

## A run with something to check

The output is written, and conforms. Pass these on to the wrangler.

| Code | Means |
|---|---|
| `stored-as-other-type` | The workbook stores some cells as numbers or dates in a column of text, as Excel does to a reference that looks like a number. Whoever made the file can say whether it lost anything, such as a leading zero |
| `currency-read`, `sign-read`, `percent-read`, `marks-read` | A number was read past a mark nobody declared. Declaring it confirms the reading |
| `date-order-read`, `month-name-read`, `serial-read` | A date was read without its form being declared. Declaring it confirms the reading |
| `integer-rounded` | A fraction was rounded to fit a whole number |
| `time-dropped` | A date does not keep the time beside it |
| `several-currencies` | The amounts are in more than one currency |
| `term-deprecated` | An action uses a term its list has retired: `whyqd guide termlists` |
