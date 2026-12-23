<!-- Written by `python -m tools.command_pages` from each command's help: change the help, then run it again. -->
# `whyqd schema`

Define the fields of a source or destination schema, and how their values are coerced.

## `schema derive`

Derive a source schema from DATA, a saved data source, with a text field for each column.

The schema is saved as DATA's name ending in `.schema`, unless `--output` specifies another.

```text
whyqd schema derive [OPTIONS] DATA
```

| Option | |
|---|---|
| `--name TEXT` | The schema's name. Its file's name by default. |
| `--output FILE` | The file to save, exactly as named. |
| `--replace` | Overwrite an existing file. |

## `schema set`

Specify the missing values of FILE, a saved schema, such as `N/A`, or its title or description, or specify an
extension type its fields will use.

```text
whyqd schema set [OPTIONS] FILE
```

| Option | |
|---|---|
| `--title TEXT` | A human-readable title. |
| `--description TEXT` | What the schema describes. |
| `--missing-value TEXT` | Text that means there is no value, such as `..`. Replaces any specified before. Repeat the option for each. |
| `--extension NAME` | An extension type a field names, such as `ext_postcode`, to specify from the installed package that provides it, accepting its installed version up to the next major one. Specify it before you use it. Repeat the option for each. |
| `--output FILE` | Save the changed schema to this file, and leave FILE unchanged. |
| `--replace` | Overwrite an existing file. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `schema show`

List the fields of FILE, a saved schema: the type of each, whether it is required, its categories, and its
policy; then the schema's missing values, if it has any.

A long name or list of categories is cut, unless you add `--all`. To find a category among many, use `schema field
FILE NAME --matching TEXT`.

```text
whyqd schema show [OPTIONS] FILE
```

| Option | |
|---|---|
| `--categories` | Also list each category. Those derived from a source are cells of its data. |
| `--all` | Show each name and policy whole, and, with `--categories`, each category on a line of its own. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `schema field`

Show the field NAME of FILE, a saved schema, change it by the options specified, or add it by `--add`.

Only what you specify is changed. The whole schema is validated before it is saved, so a change with an error leaves
FILE unchanged. To preserve FILE, save the changed schema to another file by `--output`.

A field is text until `--type` specifies another type. Its policy then defines how its text is coerced to that type:
`--format` specifies a date's pattern, `--decimal-char` and `--group-char` a number's marks, and the other options
anything else a cell may contain. Missing values, such as `N/A`, are specified for the whole schema, by `schema set
--missing-value`.

```text
whyqd schema field [OPTIONS] FILE NAME
```

| Option | |
|---|---|
| `--add` | Add the field to the schema, after its other fields. |
| `--type TYPE` | The field's type: string, number, integer, boolean, list, time, duration, usdate, date, datetime, month, quarter, year, any; or an extension's, named `ext_…`. |
| `--item-type [boolean|date|datetime|integer|number|string|time]` | The type of the items in a `list` field. Text by default. |
| `--title TEXT` | A human-readable title. |
| `--description TEXT` | What the field contains. |
| `--currency TEXT` | The currency of the field's amounts, by its ISO 4217 code, such as `GBP`, on a `number` or `integer` field or a `list` of either. It describes what the values mean, and does not convert or coerce them. |
| `--required / --not-required` | Whether the field must have a value in every row. |
| `--format TEXT` | How the text is written: a date's pattern, such as `dd/MM/yyyy`, or a boolean's pair, such as `Y|N`. |
| `--base TEXT` | The datatype to which the text is coerced: the field's type, or `decimal` for an exact number. |
| `--decimal-char TEXT` | The decimal mark, such as `.` or `,`. |
| `--group-char TEXT` | The grouping mark, such as `,` in `1,000`. |
| `--number-pattern TEXT` | A number pattern using the specified marks, such as `#,##0.00`. Its commas specify the group sizes, so `#,##,##0` is lakh grouping. |
| `--currency-mark TEXT` | The currency marks a number may have, such as `£`, `CHF`, or `¬£`. By default, any mark in Unicode's currency category, or `¬£`, is accepted with a warning. If any is specified, every other is invalid. Repeat the option for each. |
| `--mark TEXT` | Other marks a number may have, such as `#`, which have no meaning and are ignored. Repeat the option for each. |
| `--negative TEXT` | Forms of a negative number other than a leading `-`, with `x` for the number: `(x)`, `x-`, or `x CR`. By default, `(x)` and `x-` are accepted with a warning. If any is specified, every other is invalid, and never coerced to a positive number. Repeat the option for each. |
| `--percent TEXT` | The percent mark, such as `٪`. `5%` is coerced to 0.05, with a warning if no mark is specified. |
| `--per-mille TEXT` | The per mille mark, such as `‰`. `5‰` is coerced to 0.005. |
| `--exponent / --no-exponent` | Whether a number may have an exponent, such as `1E3`. By default, it is accepted with a warning. If `false`, it is invalid, so that a reference such as `12E4` is not coerced to a number. |
| `--non-finite / --no-non-finite` | Whether `NaN`, `INF`, and `-INF` are coerced to numbers. |
| `--alternate-format TEXT` | Further date patterns or boolean pairs, if no cell could match two: `yyyy-MM-dd` beside `dd/MM/yyyy`, or `Yes|No` beside `Y|N`. Repeat the option for each. |
| `--year-start INTEGER` | The first of the 100 years a `yy` pattern may mean: with `1950`, `49` is 2049 and `50` is 1950. |
| `--language TEXT` | The language of month and weekday names, by its tag, such as `de`. Any spelling and any case are accepted. |
| `--zone TEXT` | The IANA time zone of a datetime that has no offset, such as `Europe/London`. |
| `--serial [excel-1900|excel-1904|unix]` | Coerce a bare number to a date, as a serial number in Excel's `excel-1900` or `excel-1904` system, or as `unix` seconds, as well as any patterns: `45295` is 2024-01-04 under `excel-1900`. By default, a bare number is coerced by `excel-1900`, with a warning. |
| `--cell-format PATTERN` | The pattern by which a workbook's stored dates are coerced, if it differs from the text's: `yyyy-dd-MM` for a column in which Excel exchanged the day and month of each date it stored. |
| `--policy FILENAME` | A JSON file containing the field's whole policy, to replace its existing one. Any other option is added to it. |
| `--clear-policy` | Remove the field's policy, before any other option is applied. |
| `--categories-from FILE` | Derive the field's categories from its column in this saved data source, without printing them. |
| `--categories-as-boolean` | Define the field's categories as `True`, for any value, and `False`, for a blank, so that `CATEGORISE` can assign a term to any value without listing them. In a number field, a zero is `False`. |
| `--term-list FILE` | Derive the field's categories from this saved term list, and reference it. |
| `--term-list-source PATH` | The term list's location, for its reference. Its IRI by default, or the file of a private list. |
| `--term-value [iri|code|label]` | What a cell categorised from the field's `termList` contains: the term's `iri`, its `code`, or its `label`; `iri` by default. |
| `--categories` | Also list each category. Those derived from a source are cells of its data. |
| `--matching TEXT` | List only the categories containing this text, in upper or lower case. |
| `--output FILE` | Save the changed schema to this file, and leave FILE unchanged. |
| `--replace` | Overwrite an existing file. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |
