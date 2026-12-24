---
title: Reading a cell as a type
summary: The codes whyqd reports as a field's policy is specified or proposed, as a cell cannot be coerced to its field's type, and as a transform warns of how it coerced one.
authors:
  - Gavin Chait
tags: codes, errors, warnings, types, policy, dates, numbers
---
# Reading a cell as a type

Every value is imported as the text in the file. A field is text until you specify its type in the source schema, and
its **policy** then specifies how its text is coerced to that type: a date's pattern, a number's marks, and anything
else a cell may contain. These codes are reported as a policy is specified or proposed, and as `diagnose` and a
transform coerce each cell. Why **whyqd** asks rather than guesses: [Specifying data types](../strategies/reading.md).

A policy's settings are keys of `policy` in Python, and options of `whyqd schema field` at the command line:
`format` is `--format`, `rules.negative` is `--negative`, and so on. Missing values, such as `N/A`, are specified for
the whole schema, as `missingValues`, or by `whyqd schema set --missing-value`.

## A policy as it is specified

A policy is checked against its field's type as it is specified, before any cell is read.

### `policy-conflict`

The policy contains settings the field's type cannot use, such as a date's pattern on a `number` field. The message
names them. Remove them, or change the field's type. A policy is often left from a type the field had before.

### `policy-pattern`

A date's pattern contains a part its type cannot use, or lacks one it needs: a `date` needs a year, a month, and a
day, and a `month` a year and a month. The message names what is needed. Correct the pattern, or specify the field as
`string` if its values are not dates.

### `policy-year-start`

A pattern with a two-digit year, `yy`, needs `rules.yearStart` (`--year-start`), as `yy` alone does not specify the
century: with `1950`, `49` is 2049 and `50` is 1950. `rules.yearStart` without a `yy` pattern is an error too. Specify
both, or neither.

### `policy-names`

A pattern with month or weekday names, such as `dd MMMM yyyy`, needs the names' language, `rules.language`
(`--language de`); or the language specified is one **whyqd** has no names for; or `rules.monthNames` or
`rules.dayPeriods` has the wrong number of entries, or a name in two of them. Specify a language by its tag, or list
the names, one entry for each month or period, in order.

### `policy-two-readings`

Two of the field's patterns, `format` and one of `rules.alternateFormats`, could each match one cell with different
meanings, as `dd/MM/yyyy` and `MM/dd/yyyy` both match `01/02/2024`. Specify only the one the file uses. Patterns that
never match the same cell, such as `yyyy-MM-dd` beside `dd/MM/yyyy`, may be specified together.

### `policy-zone`

`rules.zone` is not an IANA time zone. Specify one such as `Europe/London`.

### `policy-negative-form`

A negative form in `rules.negative` does not have a single `x` for its number. Write it as `(x)`, `x-`, or `x CR`.

### `policy-on-action`

A crosswalk's action has a `policy` it cannot use: either the action produces no text, so its policy belongs on the
source field it reads; or it writes one output where the policy is given for each destination field, or the reverse.
Move the policy to the field, or specify it as the action needs.

### `constraint-zero-as-true`

`zeroAsTrue` is set on a field whose type has no zero, such as a date. It applies only to numbers. Remove it, or
change the field's type.

## A policy proposed

`diagnose` with `--propose`, at the command line, or `propose_model` in Python, proposes a policy for a column from its
cells. Each of these is a fact: no single policy can be proposed, and the decision is yours.

### `policy-mixed`

No single policy is valid for every cell of the column. It may contain values written in two ways, such as dates in two
patterns, or values that are not of the type at all. Look at its values (`whyqd source values`), then specify a
policy with an alternate format, or a missing value for what is not a value.

### `policy-ambiguous`

Several policies are each valid for every cell, but coerce them to different values. The message names them. This is
most often dates whose day is never above 12, which are valid as day-first and month-first alike, or numbers whose only
mark could be a decimal or a group. Ask the publisher, or look at another of their files, and specify the one meant.

### `policy-language`

A pattern with month names is valid for every cell in more than one language, and no cell shows which, as `mars` is
French and Swedish alike. The message names the languages. Specify the file's language, `rules.language`.

## A cell that cannot be read

Each of these is an error, which stops a transform that reads the field. A cell is never coerced to a value it might
not mean. `diagnose` groups the cells by their **shape**, each digit shown as 9, and reports how many cells each
group has and the first row: `Field population: 3 cells of shape 99.9.99, first at row 14, each of which …`. Look at
those rows, then correct the policy, or, if the error is in the file, raise it with its publisher. [If nothing
fits](../strategies/reading.md#if-nothing-fits).

### `no-number`

The cells contain no number, such as `..`, `-`, or `n/a`. If each means there is no value, specify it as a missing
value: `missingValues`, or `whyqd schema set --missing-value ..`.

### `missing-spaces`

The cells are one of your missing values with spaces around it, such as `.. ` where you specified `..`. A missing value
matches a whole cell exactly, spaces included. Either strip the spaces from every cell as you import the file, with
[`trim`](../workflow/import.md#find-the-setting-for-what-you-see) (`whyqd source derive --trim both`), or specify the
value again with its spaces (`whyqd schema set --missing-value ".. "`).

### `two-numbers`

Each cell contains two numbers, such as `12-15` or `3 (2019)`. They are two values, so separate them into two columns
with a crosswalk action, [`SEPARATE`](../actions/separate.md), and type each.

### `number-form-character`

The cells contain a character that is a number's form but not its digits, such as `¹` or `½`. No policy reads it.
Correct the file, with its publisher, or delete the rows.

### `mixed-digits`

A cell's digits are from different scripts, such as Arabic-Indic and Latin digits in one number. Correct the file,
or delete the rows.

### `undeclared-character`

The cells contain something the policy does not specify, such as `#` or a unit. If it has no meaning, specify it as a
mark, `rules.marks` (`--mark "#"`); if it is a currency, as a currency mark (`--currency-mark`); if it is a date's
separator or word, in its pattern.

If it is `,` or `.`, the number has two meanings: `1,234` could be 1234, or 1.234. Find out which the publisher means,
and specify the marks, `decimalChar` and `groupChar` (`--decimal-char`, `--group-char`).

`whyqd transform run` names what it found only if that has no letters or digits, such as `,`
or `<`. Anything else could be text from the data, which `whyqd transform diagnose` shows.

### `undeclared-sign`

A negative form the policy does not specify, such as `(5)` or `5-`, where the policy specifies others. Add it to
`rules.negative` (`--negative "(x)"`).

### `undeclared-exponent`

A number with an exponent, such as `1E3`, where the policy does not accept one. If it is a number, set
`rules.exponent` (`--exponent`). If it is a reference, such as `12E4`, the field should be `string`.

### `undeclared-non-finite`

`NaN` or `INF`, where the policy does not accept them. Set `rules.nonFinite` (`--non-finite`) if they are numbers, or
specify them as missing values if they mean there is none.

### `grouping-mismatch`

The cells do not match the marks specified: `1.234,5` where the decimal mark is `.`. Correct the marks,
`decimalChar` and `groupChar` (`--decimal-char`, `--group-char`).

### `too-many-digits`

The cells have more digits than the field's type can store, as a 25-digit reference in an `integer` field. A value of
that length is an identifier, not a quantity: specify the field as `string`.

### `not-in-format`

The cells do not match the date's pattern. Correct `format`, or add the second pattern the file uses to
`rules.alternateFormats` (`--alternate-format`). Where every such cell is a bare number, such as `45295`, they are
most likely Excel's date serials, and the message advises setting `rules.serial` (`--serial excel-1900`).

### `two-readings`

The cells could be read by the policy in two ways with different meanings. Specify `format`, the one pattern the file
uses.

### `no-zone`

Times with no offset, in a field where others have one. Specify the zone the file's times are in, `rules.zone`
(`--zone Europe/London`).

### `impossible-date`

A date or time that does not exist, such as `31/02/2024` or `25:00`. The pattern may be wrong, with day and month
exchanged; correct `format`. If the date itself is wrong, it is one for the publisher, or delete the row.

### `error-cell`

A workbook's error cell, such as `#N/A` or `#DIV/0!`, in a field of another type. If it means there is no value,
specify it as a missing value; otherwise delete the row.

### `list-form`

Text in a `list` field that starts with `[`, but is not a list, such as `[small and retail]`. A list's text is its items
separated by `|`, as `small|retail`, or a list as Python prints it, as `['small', 'retail']`. Correct the file.

## A reading to confirm

Each of these is a warning from a transform, which coerced cells in a way the policy did not specify. The values are
coerced, and the transform continues, but whether they mean what was read is for you to confirm. Specifying the setting
named confirms it, and the warning stops. [What you are warned
about](../strategies/reading.md#what-you-are-warned-about).

### `currency-read`

Numbers with a currency mark, such as `£1,200`, were coerced to numbers. Specify the mark, `rules.currency`
(`--currency-mark £`), and every other mark becomes an error.

### `sign-read`

A negative form other than `-`, such as `(5)` or `5-`, was coerced to a negative number. Specify it, `rules.negative`
(`--negative "(x)"`), to confirm it. An accountant's brackets are negative; in other files they may not be.

### `percent-read`

Percentages were coerced to fractions, `5%` to 0.05. Specify the mark, `rules.percent` (`--percent %`), to confirm it.

### `marks-read`

The cells themselves decided which mark is the decimal, as every value had only one. Specify the marks, `format`'s
`decimalChar` and `groupChar`, to confirm them: `1,234` is a thousand and more in one file and one and a fraction in
another.

### `exponent-read`

Numbers with an exponent were read, `1e3` as 1000. Set `rules.exponent` (`--exponent`) to confirm it. If the column
contains references, such as `12E4`, specify the field as `string`, or each is coerced to a number.

### `exact-decimal`

The values have more digits than a floating-point number can store, so they were coerced to exact decimals. Specify
`base` as `decimal` (`--base decimal`) to confirm it.

### `integer-rounded`

Numbers with a fraction were rounded to integers, `5.5` to 6, as the field is an `integer`. Specify it as a `number`
to preserve the fraction.

### `serial-read`

Bare numbers were coerced to dates, as serial numbers in Excel's 1900 system, which is how a workbook stores a date it
shows formatted. Specify `rules.serial` (`--serial excel-1900`, or `excel-1904` for a workbook from an older Mac) to
confirm it.

### `month-name-read`

Month names were read with no language specified. Specify `rules.language` (`--language en`) to confirm it.

### `date-order-read`

The cells themselves decided the order of day and month, as some had a day above 12, as `13/04/2024`. Specify
`format` to confirm it.

### `year-below-1000`

Values were coerced to years before 1000, most often a year written with two digits matched by a four-digit pattern. If the
year is shortened, specify `yy` in the pattern, and `rules.yearStart`.

### `time-dropped`

The times were removed from dates, as the field is a `date`. Specify it as a `datetime` to preserve them.

### `repeated-hour`

These times fall in the hour the clocks went back, so each occurred twice, and was coerced to the earlier. Check them if
the hour matters.

### `boolean-as-number`

Booleans were coerced to numbers for a destination field that is a number, `true` to 1 and `false` to 0. Check that
the destination field should be a number.

### `number-as-boolean`

Numbers were coerced to booleans for a destination field that is a boolean, 1 to `true` and 0 to `false`. Check that
the destination field should be a boolean.

## Other warnings on reading

### `dates-swapped`

Each of a column's dates entered as text has a day above 12, and none of the dates the workbook stores has. Excel
divides a column so when it opens day-first dates as month-first, or month-first dates as day-first: each date it could
store, it stored with its day and month exchanged, and those it could not, it left as text. Check one stored date with
the publisher; if it is swapped, specify `rules.cellFormats` (`--cell-format yyyy-dd-MM`), and the stored dates are read
correctly.
[Dates that Excel has swapped](../strategies/reading.md#dates-that-excel-has-swapped).

### `stored-as-other-type`

A workbook stores cells, which the crosswalk uses as text, as another type: a reference stored as a number, or a code
stored as a date. Excel may have converted them as the file was opened, and the original text is then lost: a
reference loses its leading zeros. Check them with the publisher. [What a spreadsheet shows, and what it
stores](../strategies/files.md#what-a-spreadsheet-shows-and-what-it-stores).

### `several-currencies`

A number field's amounts are in more than one currency, which the numbers alone do not show. Separate them with a
crosswalk action before you calculate a total.

### `unread-invalid`

A field's cells could not be read, but no action reads the field, so the transform continues. Correct its type or
policy, so that the schema describes the file, or remove the field.
