# Reading a cell as a type

Found as a cell is read as its field's type: a policy as it is declared or proposed, a cell refused, and what a transform warns of a reading.

## `policy-ambiguous`

Each of several declarations, named, reads every cell, but differently.

## `policy-mixed`

No one declaration reads every cell.

## `policy-language`

A month-name pattern reads every cell by the names of several languages, named, and no cell says which the publisher wrote.

## `policy-conflict`

The field's type cannot use this part of its policy, `rules.cellFormats` on anything but a date cell of a date, time, or period field among them; change the type or remove the part.

## `policy-year-start`

`yy` and `rules.yearStart` go together; declare both, or neither.

## `policy-names`

Names in a pattern need `rules.language`; the language is unknown, or added names do not fit their slots.

## `policy-pattern`

The pattern holds a field whyqd cannot read for this type, or lacks one it needs; correct it.

## `policy-two-readings`

One cell could fit two declared patterns and read differently; keep the one the file uses.

## `policy-zone`

The zone is no IANA name; use one such as `Europe/London`.

## `policy-negative-form`

A negative form has no single `x` for its number.

## `policy-on-action`

The action builds no text, or takes one policy where it was given many, or the reverse.

## `constraint-zero-as-true`

`zeroAsTrue` on a field whose type holds no zero; remove it, or change the type.

## `no-number`

Holds no number; declare it missing.

## `two-numbers`

Holds two numbers; split it with a crosswalk action.

## `number-form-character`

Holds a character such as `¹` or `½`; correct the file, or delete the row.

## `mixed-digits`

Mixes digits of different scripts; correct the file, or delete the row.

## `undeclared-character`

Holds something undeclared, naming it; declare it in the field's `policy`.

## `undeclared-sign`

An undeclared negative form; declare it in `rules.negative`.

## `undeclared-exponent`

An undeclared exponent; set `rules.exponent`, if it is a number.

## `undeclared-non-finite`

`NaN` or `INF`; set `rules.nonFinite`, or declare it missing.

## `grouping-mismatch`

Does not fit the declared marks; correct `format`'s `decimalChar` and `groupChar`.

## `too-many-digits`

More digits than the type holds, 38 for an exact decimal or 18 for an integer; use a `string` field. Under `Float64`'s digits, a cell reads as an exact decimal and warns.

## `not-in-format`

Does not fit the format; correct `format`, or add to `rules.alternateFormats`. Where the cells are digits alone, set `rules.serial` if they are Excel date serials.

## `two-readings`

Could be read two ways; declare `format`. The page holds the cases: two declared patterns, keeping the one the file uses; or, undeclared, two orders (`01/02/2024`) or a name meaning two months, `rules.language` settling the name.

## `no-zone`

States no offset, beside cells that do; declare `rules.zone`.

## `impossible-date`

Names no such date or time; correct `format`, or delete the row.

## `error-cell`

A workbook's error cell; declare it missing, or delete the row.

## `stored-as-other-type`

Warning: a workbook stores these cells, which the crosswalk uses as text, as another type, which Excel may have converted when the file was opened; check them with the publisher.

## `dates-swapped`

Warning, in a load's report and a transform's: each of a column's text dates has a day above 12 and none of its stored dates has, with both counts and the first stored row; check one with the publisher, and if it is swapped, specify `rules.cellFormats`. Silent once that is declared.

## `several-currencies`

Warning: the amounts are in several currencies, with each mark's count; split them before summing.

## `year-below-1000`

Warning: these read as a year before 1000; declare `yy` if the year is shortened.

## `time-dropped`

Warning: a date does not keep a time; use `datetime` if it matters.

## `repeated-hour`

Warning: the clocks went back, so these read as the earlier time.

## `unread-invalid`

Warning: no action reads this field, so its refusals stop nothing; correct its declaration or remove it.

## `currency-read`

Warning: a currency mark was read past; declare it in `rules.currency` to confirm.

## `sign-read`

Warning: a negative form such as `(x)` was read as negative; declare it in `rules.negative` to confirm.

## `percent-read`

Warning: a percent read as a fraction, `5%` as 0.05; declare `rules.percent` to confirm.

## `marks-read`

Warning: which mark is the decimal was settled by the cell itself; declare `format` to confirm.

## `exponent-read`

Warning: an exponent was read, `1e3` as 1000; set `rules.exponent`, or a `string` field if it is a reference.

## `exact-decimal`

Warning: more digits than a `Float64` holds, so read as an exact decimal; declare `base` as `decimal` to confirm.

## `integer-rounded`

Warning: a fraction rounded half away from zero, `5.5` to 6; use a `number` field to keep it.

## `serial-read`

Warning: a bare number read as a date serial, text by the 1900 system; declare `rules.serial` to confirm.

## `month-name-read`

Warning: a month name read with no language declared; declare `rules.language` to confirm.

## `date-order-read`

Warning: a date's order was settled by the cell itself, as `13/04/2024`; declare `format` to confirm.

## `boolean-as-number`

Warning: a boolean read as a number, `true` as 1 and `false` as 0; check the destination wants a number.

## `number-as-boolean`

Warning: a number read as a boolean, 1 as `true` and 0 as `false`; check the destination wants a boolean.
