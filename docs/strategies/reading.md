---
title: Specifying data types
summary: Decide what each column contains, specify how its publisher wrote it, and know what whyqd will coerce, warn you about, or stop for.
authors:
  - Gavin Chait
tags: strategies, types, policy, dates, numbers, booleans, spreadsheets
---
# Specifying data types

Once you know that a [source can support your destination](resolution.md), decide what each of its values is. Everything
in a source is text until you do.

Most software decides for you. Open a CSV in a spreadsheet, and a reference loses its leading zeros, a gene becomes a
date, and a date becomes a different date, depending on the settings of whoever opened it. Nobody is told.

**whyqd** does not guess what a column contains. You specify its **type**, and then whyqd **coerces** each value to it:
it converts the text to a number, a date, or whatever you said it was. The same text is coerced in the same way on any
computer, in any country, next year.

## Two decisions

| Decide | Where | For example |
|---|---|---|
| **What a value is** | The field's `type`, in your [destination schema](../workflow/destination-schema.md#types) | The start date is a `date` |
| **How its publisher wrote it** | The field's `policy`, in your [source schema](../workflow/source-schema.md#specify-how-values-are-written) | In this file, dates are day first |

Keep them apart. Your destination schema is for every source, and cannot know how each publisher writes a date. A source
field can stay as text until you find that it needs a policy, as its values are coerced when they reach the destination.

!!! tip "Strategy"
    Ask what you will **do** with a value, and not what it looks like.

    - If you will add it up, or compare its size, it is a `number`.
    - If it only looks like a number, it is a `string`. References, telephone numbers, and codes are text. As a number,
      `0000130842` is 130842, and nothing can bring back its zeros.
    - If it answers yes or no, it is a `boolean`.
    - If you cannot describe the column in one sentence, it is a `string`, until you can.

## What whyqd does with each value

If a value has one sensible meaning, it is coerced. If that took any interpretation, you get a warning. If it has two
meanings, or none, it is an error, and the [transform](../workflow/transform.md#find-out-what-to-specify) stops.

| In the source | Type | Result | |
|---|---|---|---|
| `1234.50`, `2024-04-13`, `true` | `number`, `date`, `boolean` | The value | Nothing to report |
| `£43.40`, `(5)`, `5%` | `number` | 43.4, -5, 0.05 | Warning |
| `13/04/2024`, `1 April 2024` | `date` | 2024-04-13, 2024-04-01 | Warning |
| `01/02/2024` | `date` | 1 February, or 2 January? | Error |
| `1,234` | `number` | More than a thousand, or a little over one? | Error |
| `<5`, `10 - 20`, `TBC` | `number` | There is no number to find | Error |

**No value decides for another.** `13/04/2024` can only be day first, but it does not settle the `01/02/2024` beneath it.
It is rare, but a spreadsheet that several people update, each with different regional settings, may contain both, and
[Excel can do worse](#dates-that-excel-has-swapped). If you know that a column is written in only one way, say so, by
specifying a policy. If you do not know, ask the publisher, as a policy applies to every value in the column, including
any that were written in the other.

A **policy** has two effects. It supplies what the text cannot tell you, and it confirms what whyqd worked out for
itself, so that the warning stops. It also makes the field stricter. If you specify that its currency is `€`, then `£5`
is an error, as you have said what the file contains.

You do not need to work out a policy by yourself. Run the transform, and ask
[what to specify](../workflow/transform.md#find-out-what-to-specify). If there is evidence for one policy, **whyqd**
proposes it, and you decide.

## Numbers

| In the source | Without a policy | To specify it |
|---|---|---|
| `1,234.50`, `1.234,50`, `1,234,567`, `43,40` | Coerced, with a warning, as each has only one meaning | `format`, with `decimalChar` and `groupChar` |
| `1,234` | Error. It means one thing in London, and another in Berlin | The same |
| `1 234,50` | Error, as a space may also separate two numbers | `groupChar` as a space |
| `£5`, `€5` | Coerced, with a warning. Any currency symbol is accepted | `rules.currency` |
| `CHF 5` | Error, as a currency in letters must be specified | `rules.currency` |
| `(5)`, `5-` | -5, with a warning | `rules.negative` |
| `5 CR` | Error, as other negative forms must be specified | `rules.negative`, as `x CR` |
| `5%` | 0.05, with a warning | `rules.percent` |
| `1e3` | 1000, with a warning. If `12E4` is a reference, its field should be text | `rules.exponent` |
| `#5` | Error | `rules.marks` |

**A sign is never dropped**, so `<5` and `~5` are never 5. If your column has values like those,
[do not force them](gaps.md).

**An `integer` field rounds.** `5.5` is 6, and `-5.5` is -6, with a warning, as Excel's `ROUND` does. If the fraction
matters, the field is a `number`.

**Long numbers keep their digits.** A number with more digits than a computer usually stores, such as
`12345678901234567890`, makes its column exact decimals, with a warning. If exact values matter, such as for money,
specify `"base": "decimal"`.

**A number does not have a currency.** Once `£5` is 5, nothing in the output says what it was in. If a column contains
more than one currency, you get a warning that counts each, so that nobody adds them up by accident. Record the currency
in the field's [`currency`](../workflow/destination-schema.md#define-the-fields).

## Dates and times

Write a pattern in whichever way you know: as Excel does, as Python does, or in the
[Unicode standard](https://www.unicode.org/reports/tr35/tr35-dates.html#Date_Field_Symbol_Table). **whyqd** saves it as
the standard writes it, so you can see how it was understood:

| You write | Saved as |
|---|---|
| `dd/mm/yyyy`, `DD/MM/YYYY`, `%d/%m/%Y` | `dd/MM/yyyy` |
| `dd/mm/yyyy hh:mm` | `dd/MM/yyyy HH:mm` |
| `M/d/yyyy h:mm AM/PM` | `M/d/yyyy h:mm a` |

In yours, `m` is minutes if it is beside an hour or a second, and a month if it is not, which is Excel's own rule.

| In the source | Without a policy | To specify it |
|---|---|---|
| `2024-04-13` | Coerced. This is the standard form | Nothing |
| `13/04/2024`, `31.12.2024`, `20240413` | Coerced, with a warning, as only one order is possible | `format` |
| `01/02/2024` | Error | `format` |
| `13/04/24` | Error, as it may be in any century | `format` as `dd/MM/yy`, and `rules.yearStart` |
| `2024/04/13` | Error, as only `2024-04-13` is standard | `format` |
| `1 April 2024`, `Dec 31, 2024` | Coerced, with a warning | `rules.language` |
| `1 listopad 2024` | Error. It is October in Croatian, and November in Czech | `rules.language` |
| `45295` | 2024-01-04, with a warning. This is how Excel stores a date | `rules.serial` |

**A two-digit year needs a century.** `yearStart` is the first of the hundred years that it may be in. With `1950`, `50`
is 1950, and `49` is 2049.

**A month's name needs only its language.** With `"language": "de"`, every German spelling is accepted, long or short, in
capitals or not, with or without a full stop. Without it, a name is accepted only if it means the same month in every
language that **whyqd** knows. Even `Jan` is an error, as it is June in Southern Sotho. Add any spelling of your
publisher's own in `rules.monthNames`.

**A period is the day it ends on.** In a `month` field, `2024-04` is 2024-04-30. In a `year` field, `2024` is 2024-12-31.

**Times are on a 24-hour clock**, such as `21:30`, unless you specify otherwise, as `h:mm AM/PM`. A time with an offset,
such as `12:45:00+01:00`, is converted to UTC. If it has none, specify where the clock was in `rules.zone`, such as
`Europe/London`.

**Once you specify a pattern, only that pattern is accepted.** Add any others the column has in `rules.alternateFormats`.
The exception is a number alone, such as `45295`, which is still treated as Excel's, with a warning.

## Dates that Excel has swapped

Some dates are wrong before you ever see them. If somebody opens a file of day-first dates on a computer set to month
first, Excel turns `04/01/1997` into 1 April. It cannot do the same to `13/04/2024`, as there is no month 13, so it
leaves that one as text. Then the file is saved, and passed on. It can happen
[wherever a file is opened on its way to you](../case-studies/stockport.md#the-chain-of-custody), or when you open it.
American dates, opened on a computer set to day first, are swapped in the same way.

One cell cannot show you that it was swapped, but a column can. If none of its stored dates has a day above 12, and every
date left as text has, something has divided them.

Our copy of Stockport Council's list of business rates has such a column:

!!! abstract "To follow the examples"
    Save this file in a new folder, as `stockport.xlsx`:

    - [Business rates in Stockport](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/sample/stockport/2026-09-04-stockport-original.XLSX),
      from Stockport Metropolitan Borough Council

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    (report,) = datasource.diagnose(source="stockport.xlsx", mimetype="xlsx", propose=True)
    for proposal in report.proposals:
        print(proposal.field, proposal.type, proposal.value.format)
        print(proposal.evidence)
    ```

    ```text
    LiabStart date dd/MM/yyyy
    As type `date`, it coerces all 6614 dates, exchanging the day and month of the 4232 stored: each of its 2382 text dates has a day above 12, and none of its 4232 stored dates has.
    ```

=== "Command line"

    ```bash
    whyqd source diagnose stockport.xlsx --propose
    ```

    ```text
    ...
    Proposed: `whyqd schema field SCHEMA LiabStart --type date --format "dd/MM/yyyy" --cell-format yyyy-dd-MM`. As type `date`, it coerces all 6614 dates, exchanging the day and month of the 4232 stored: each of its 2382 text dates has a day above 12, and none of its 4232 stored dates has.
    ```

=== "Agent"

    **Tell it** what you have noticed:

    > The LiabStart column in stockport.xlsx looks strange. Some of the dates are on the left of the cell and some are on
    > the right, and nothing on the right is ever later than the 12th of the month.

    **It should report** that Excel may have swapped 4,232 dates, with its evidence, and ask you to confirm it.

    **Check** one of those dates with the council, before you agree to anything.

**This is evidence, and not proof, so whyqd corrects nothing until you tell it to.** Check one of the stored dates with
the publisher. If it is swapped, they all are, and the dates left as text are right. Then specify both: how the text is
written, and how the stored dates are.

=== "Python"

    ```python
    datasource.derive_model(source="stockport.xlsx", mimetype="xlsx")
    datasource.save(path="stockport.data")
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    schema_source.set(schema={"name": "stockport"})
    schema_source.fields.update(
        term={
            "name": "LiabStart",
            "type": "date",
            "policy": {"format": "dd/MM/yyyy", "rules": {"cellFormats": {"d": "yyyy-dd-MM"}}},
        }
    )
    schema_source.save(path="stockport.schema")
    ```

=== "Command line"

    ```bash
    whyqd source derive stockport.xlsx
    whyqd schema derive stockport.data
    whyqd schema field stockport.schema LiabStart --type date --format dd/MM/yyyy --cell-format yyyy-dd-MM
    ```

=== "Agent"

    **Tell it** what the council said. If you have not asked, say so, and leave the dates as they are.

    **It should report** that it changed one field, `LiabStart`, and left the spreadsheet alone.

The first row's date, which the workbook stores as 4 January 1990, is now 1 April 1990.

!!! warning "What whyqd cannot find"
    - **A column where every date was swapped**, because none had a day above 12. There is no text beside them to show
      it, and the column may be right.
    - **A column whose text dates are written in both orders**, some day first and others month first.
    - **A correction that somebody has already made.** If another application corrects these dates after you do, it swaps
      them back.

## Yes or no

A `boolean` field accepts `true` and `false`, in any case, and `1` and `0`. Any other pair is an error until you specify
it, as `"format": "Y|N"`, with the word that means yes first. After that, nothing but the pair is accepted.

**A blank is blank, and never `false`.** Nobody said no.

Often the answer is not in a column of its own. A property has a relief if there is a date in the column for when it
started. To assign a term wherever a column has a value, derive `True` and `False` as the field's categories, as
[Derive a source schema](../workflow/source-schema.md#derive-the-categories) describes. Specify the field's type first.
In a date field, `TBC` is then an error, and not a yes. In a number field, zero is a no, unless you specify
`zero_as_true`.

## What you are warned about

A warning stops nothing. Each is in the transform's report, with the number of cells and the first row, because you may
want to check them. Specify the policy that confirms it, and the warning stops:

| Warning | What happened | Confirm it with |
|---|---|---|
| `currency-read` | A currency symbol was ignored | `rules.currency` |
| `sign-read` | `(5)` or `5-` was coerced to a negative number | `rules.negative` |
| `percent-read` | `5%` was coerced to 0.05 | `rules.percent` |
| `marks-read` | The number itself showed which mark is the decimal | `format` |
| `exponent-read` | `1e3` was coerced to 1000 | `rules.exponent` |
| `exact-decimal` | The column was coerced to exact decimals, so as not to lose digits | `"base": "decimal"` |
| `integer-rounded` | A fraction was rounded | Use a `number` field to preserve it |
| `serial-read` | A number alone was coerced to a date, as Excel stores them | `rules.serial` |
| `month-name-read` | A month's name was coerced, with no language specified | `rules.language` |
| `date-order-read` | The date itself showed which number is the day | `format` |
| `year-below-1000` | `01/04/24` was coerced to the year 24, by the pattern `dd/MM/y` | `yy`, and `rules.yearStart` |
| `time-dropped` | A time was removed from a date | Use a `datetime` field to preserve it |
| `repeated-hour` | The clocks went back, so this time happened twice. It was coerced to the earlier | |
| `boolean-as-number` | `true` was coerced to 1, and `false` to 0 | |
| `number-as-boolean` | 1 was coerced to `true`, and 0 to `false` | |

These are about a whole column:

| Warning | What was found | What to do |
|---|---|---|
| `dates-swapped` | Excel may have exchanged the day and month of every date it stored | [Check one with the publisher](#dates-that-excel-has-swapped) |
| `several-currencies` | A column of numbers has more than one currency | Separate them before anybody adds them up |
| `stored-as-other-type` | You are using some cells as text that the workbook stores as numbers or dates | Ask the publisher whether anything was lost, such as a leading zero |
| `value-unlisted` | A destination field contains values that are none of its categories | Assign its terms with `CATEGORISE`, or correct the action that copied them |
| `term-unlisted` | A source field has terms that its schema does not list, so they have no destination term | [Update the source schema](reuse.md#the-next-file-from-the-same-publisher) |

If there must be nothing left to check, run the transform with `strict=True`, or `--strict` at the command line. Every
warning is then an error.

## If nothing fits

**A field does not have to have a type.** In a `string` field, every value is preserved exactly as it was written, and
none is an error. That is the right answer for `c. 1850`, for `1st April 2024`, and for any column that you cannot yet
describe. You can divide the column with a crosswalk action, or leave it to whoever uses your output.

If only some values do not fit, they may be [telling you something](gaps.md).

If you work with a specialist type that **whyqd** does not have, you can write your own, as an [extension](extend.md).

## If this gets in your way

Some of these rules are **whyqd**'s own, and others depart from a standard. Only use will show whether one is wrong.
**Please [open an issue](https://github.com/whythawk/whyqd/issues) with the text that caused you trouble.** These are the
choices we are watching:

| Choice | Why |
|---|---|
| You can write a date's pattern in several ways, and it is saved in one | So that you need not learn the standard, where `mm` is minutes |
| `yy` needs a `yearStart`, which is a fixed year | So that the same file gives the same dates next year |
| Month names are from a fixed copy of Unicode's [CLDR](https://cldr.unicode.org/) | So that updating some other software cannot change your data |
| A month's name with no language is accepted only if every language agrees | You may know that a file is in English. The file does not say so |
| A value with one sensible meaning is coerced, with a warning, and is not an error | You have said what the field is. Stopping for `£5` in a number field would only make you work around it |
| `1,234` is an error until you specify what it means | Guessing would be right in one country, and wrong by a thousand times in another |
| A number alone in a date field is a date, as Excel counts from 1900 | Nearly every workbook does. Some older ones, from a Mac, count from 1904, and are four years different |
| An `integer` rounds a half away from zero | Excel does |
| One very long number makes its whole column exact decimals | A column has one type, and losing the digits would be silent |
| A length of time uses the same letters as a time of day, so `H:mm` coerces `100:30` | There is no standard pattern for one. Years and months have no fixed length, so neither is accepted |
| A weekday is ignored, and not compared with its date | A wrong weekday may be a wrong date, but **whyqd** cannot tell which |
