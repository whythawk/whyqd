---
title: Migrating from 1.x
summary: What still opens, what to check before you run a stored crosswalk again, and what to change in your code and expect in your output.
authors:
  - Gavin Chait
tags: migration, versions, crosswalks, checksums, pandas, upgrade
---
# Migrating from 1.x

2.0 opens definitions that **whyqd** 1.x saved, and crosswalk scripts are written the same way.

However, there are two major changes.

1. **Polars replaces pandas and Modin**: external use that relies on pandas outputs, or APIs that use some of
   **whyqd**'s internals, will need to change.
2. **Data validation reports inconsistency**: reused 1.x crosswalks that missed certain data will now either warn, or
   stop and report an error, when running transforms.

## Before you install

1. **Upgrade to Python 3.12 or later.** To stay with 1.x until you are ready, require `whyqd<2` in your project.
2. **Copy your saved definitions.** 1.x cannot open what 2.0 saves.
3. **Remove `WHYQD_MEMORY`, `WHYQD_CPUS`, and `WHYQD_SPILLWAY`** from any `.env` file. They were for Modin and Ray, and
   `import whyqd` fails while the file has them.
4. **Install the extras you need.** 1.x installed all of these, and they are now [optional](installation.md#extras):

| Your code | Install |
|---|---|
| Uses pandas dataframes | `whyqd[pandas]` |
| Saves an output as XLSX | `whyqd[excel]` |
| Validates a checksum that 1.x saved | `whyqd[verify-1x]` |

If your own code uses Modin, do not install `whyqd[pandas]` or `whyqd[verify-1x]` in the same environment. They need a
later version of pandas than Modin accepts.

## Check each crosswalk for missing terms

!!! warning "Your 1.x outputs may be missing data"
    1.x left out any source term that a crosswalk had no action for, and did not report it. If a publisher added a
    category after you wrote the crosswalk, every output since then is missing it.

**Check every crosswalk that you have used for more than one file**, against each of those files.

The example is a transform that 1.x saved, of business rates from Amber Valley Borough Council in September 2026.

!!! abstract "To follow the example"
    Save these in a new folder, as `stored.transform` and `amber_valley.xlsx`:

    - [The transform](https://github.com/whythawk/whyqd/blob/331a69a4cd459107fd6ebdde969be65e34f49c12/tests/data/sample/amber-valley/amber-valley.TRANSFORM),
      as 1.x saved it
    - [The source data](https://github.com/whythawk/whyqd/blob/986519b5f15957baf1d683640772a13dd1973e7e/tests/data/sample/amber-valley/amber-valley-extract.xlsx),
      with only the seven columns that its crosswalk uses

**1. Open the crosswalk.** If you saved only the transform, save its crosswalk from it, in Python:

```python
import whyqd as qd

stored = qd.TransformDefinition(transform="stored.transform")
crosswalk = qd.CrosswalkDefinition(crosswalk=stored.get.crosswalk)
crosswalk.save(path="amber.crosswalk")
```

If the crosswalk does not open, one of its actions has an error that 1.x did not report. Run `whyqd crosswalk diagnose`
to list them all, and [correct each one](codes/crosswalks.md).

**2. Import the source data, and list the terms that the crosswalk is missing:**

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="amber_valley.xlsx", mimetype="xlsx")
    datasource.save(path="amber.data")
    crosswalk = qd.CrosswalkDefinition(crosswalk="amber.crosswalk")
    print(crosswalk.unlisted(data_source=datasource.get))
    ```

    ```text
    {'Relief type': {'Pub & Live Music Venues Relief': 28, 'Supporting Small Businesses 26': 549}}
    ```

=== "Command line"

    ```bash
    whyqd source derive amber_valley.xlsx --output amber.data
    whyqd crosswalk diagnose amber.crosswalk --data amber.data
    ```

    ```text
    Warning: Field `Relief type` has source terms that its schema does not list, so no action can assign them: `Pub & Live Music Venues Relief` and `Supporting Small Businesses 26`, in 577 cells. Derive the field's categories again, and update the crosswalk's source schema. [whyqd:term-unlisted]
    ...
    ```

This crosswalk is missing two reliefs, on 577 rows. In the output, 554 of those rows have no relief at all.

**3. Add the missing terms.** Assign each one in the crosswalk, and update its source schema. [The next file from the
same publisher](strategies/reuse.md#the-next-file-from-the-same-publisher) shows how.

**4. If you will use the crosswalk again, move its terms to a
[correspondence](strategies/reuse.md#when-you-have-not-saved-a-correspondence).** A term missing from a script is a
warning, and the transform still runs. A term missing from a correspondence is an error, and stops it.

## Run each transform again

Run it, and read every warning:

=== "Python"

    ```python
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    transform.save(path="amber.parquet")
    for finding in transform.report.findings:
        print(finding.kind, finding.code, finding.field)
    ```

    ```text
    warning dates-swapped Emptyfrom
    warning date-order-read Emptyfrom
    warning stored-as-other-type Reference
    warning dates-swapped Exemption date
    warning stored-as-other-type Exemption date
    warning term-unlisted Relief type
    ```

=== "Command line"

    ```bash
    whyqd transform run amber.crosswalk amber.data --output amber.parquet
    ```

    ```text
    7372 rows, 8 columns.
    ...
    Warning: `date-order-read` in 1 field, 255 cells: `Emptyfrom`.
    Warning: `dates-swapped` in 2 fields, 491 cells: `Emptyfrom` and `Exemption date`.
    Warning: `stored-as-other-type` in 2 fields, 7595 cells: `Reference` and `Exemption date`.
    Warning: `term-unlisted` in 1 field, 577 cells: `Relief type`.
    ...
    ```

A warning does not stop the transform. An error does, and there is no output until you correct it. 1.x coerced what it
could, left the rest empty, and did not check most of the constraints in your destination schema.

These are the ones you are most likely to meet:

| Code | | What it means | What to do |
|---|---|---|---|
| [`term-unlisted`](codes/terms.md#term-unlisted) | Warning | The crosswalk is missing a source term | [Add it](#check-each-crosswalk-for-missing-terms) |
| [`dates-swapped`](strategies/reading.md#dates-that-excel-has-swapped) | Warning | Excel has probably exchanged the day and the month of some dates in the source | Confirm one with the publisher, and specify the correction in the source schema. If your own code already corrects them, remove one of the two corrections |
| [`two-readings`](codes/types.md#two-readings) | Error | Dates such as `01/02/2024` have two meanings. 1.x read them day first | [Specify the format](strategies/reading.md) in the source schema |
| [`undeclared-character`](codes/types.md#undeclared-character) | Error | Numbers such as `1,234` have two meanings. 1.x read the comma as a thousands mark | Specify the marks in the source schema |
| [`constraint-required`](codes/transforms.md#constraint-required) | Error | A required field has empty cells. 1.x checked only that the field existed | Correct the source or the crosswalk, or make the field optional |

## Validate what 1.x saved

2.0 validates 1.x's checksums only if you install `whyqd[verify-1x]`.

**To validate a source**, use the data source that 1.x saved:

```bash
whyqd source validate stored.data
```

**To stop needing the extra**, validate the data source in Python, and save it again. That adds the checksums that 2.0
uses:

```python
datasource = qd.DataSourceDefinition(source="stored.data")
datasource.validate()
datasource.save(path="stored.data")
```

**To validate a transform**, run `whyqd transform validate`. This performs the crosswalk again in 2.0, and compares the
result with your 1.x output. [`output-unreproduced`](codes/transforms.md#output-unreproduced) means that 2.0 produces a
different result, usually for one of the reasons in [Check your output](#check-your-output). Compare the two outputs,
and replace the old one if it is wrong.

## Change your code

| Replace | With |
|---|---|
| `derive_model(..., header=3)` | `derive_model(..., dialect={"skipRows": 3})` |
| `derive_model(..., header=None)` | `derive_model(..., dialect={"headerRowCount": 0})`, with `names` if you have them |
| `derive_model(..., sheet_name="Data")` | `derive_model(..., sheet="Data")` |
| `derive_model(..., sep="*")`, or any other pandas setting | A setting of the [dialect](workflow/import.md#find-the-setting-for-what-you-see), such as `{"delimiter": "*"}` |
| pandas code that reads `datasource.get_data()` or `transform.data` | Polars code, or add `.to_pandas()` |
| Code that relies on the types of source columns, or on their positions | Code that selects each column by name, and coerces it. Every source column is now text, after a first column, `__row__`, with the row numbers |
| `set_categories(..., terms=...)`, with a pandas dataframe | A Polars dataframe, as `get_data()` returns, or a list |
| `set_categories(..., has_array=True)` | `set_categories(..., has_list=True)` |
| `DataSourceParser().get(..., nrows=50)` | `DataSourceParser().get(...).head(50)` |
| `DataSourceParser().get(..., preserve=True)` | The same call without `preserve`, as every source column is now text |
| `DataSourceParser().coerce_to_schema(...)` | A transform whose crosswalk renames each field to itself, such as `RENAME > 'name' < ['name']` |
| `SchemaModel(**saved)`, or any other model, with JSON that 1.x saved | `SchemaDefinition(source=saved).get`, or that model's own definition, which converts it. The model does not |
| `model.checksum` | `model.get_checksum("bytes")`, or `"table-1x"` for the one that 1.x saved |
| `model.sheet_name` | `model.dialect.sheet` |
| `except AssertionError`, for a source that has changed | `except ValueError`. The message ends in a [code](codes/index.md), `[whyqd:source-changed]` |
| Any call to `whyqd.config.ray_init` | Nothing. Delete it |
| `from whyqd.parsers import DataSourceParser` | `from whyqd.sources.datasource import DataSourceParser`. Import nothing else from `whyqd.parsers`, which is internal |
| `transform.save(..., mimetype="xls")` | `transform.save(..., mimetype="xlsx")`. 2.0 does not save XLS |
| A search for an output ending in `.PARQUET` or `.CSV` | A search for `.parquet` or `.csv` |
| Code that reads every file in an output's folder | Code that skips `.csv-metadata.json`, which is saved beside each CSV |

**Crosswalks with `DELETE_ROWS`.** 2.0 removes the header, and every row above it, as it imports a file. Row 0 is the
first row after the header. If you import a file again, remove the action that deleted those rows, and renumber any other
action that specifies rows. If you use the data source that 1.x saved, change nothing.

## Check your output

These source data produce a different output in 2.0. Look for the ones that you have:

| In your source or crosswalk | 1.x output | 2.0 output | What to do |
|---|---|---|---|
| Cells that contain only spaces | Counted as a value | Empty | Expect fewer rows to be assigned a term by whether a cell has a value |
| `N/A`, `null`, or similar text | Empty | The text | Specify it as a [missing value](strategies/gaps.md) in the source schema |
| A CSV that is not UTF-8 | Lost characters: `£43.40` became `43.40` | The characters are correct, or there is a warning | If you are warned, [specify the encoding](strategies/files.md) |
| Blank lines in a CSV | Skipped | Numbered as rows | If you see [`rows-renumbered`](codes/load.md#rows-renumbered), correct each action that specifies rows |
| Fewer `names` than columns | Named the last columns | Names the first columns, with a warning | Name every column, and check each action that uses one |
| Negative currency, such as `(826.80)` or `£-826.80` | Positive | Negative | Remove any correction of your own |
| Dates such as `2024/04/01` | 4 January | No output, and an error, [`not-in-format`](codes/types.md#not-in-format) | Specify the format, `yyyy/MM/dd`, and replace the old output |
| Numbers such as `7.6`, in an `integer` field | Cut to `7` | Rounded to `8`, with a warning | Use a `number` field if you need the fraction |
| A column that `RENAME` or `SELECT_NEWEST` reads, and the source does not have | Its field was missing, unless it was required | No output, and an error, [`column-missing`](codes/crosswalks.md#column-missing) | Correct the crosswalk |
| `SEPARATE`, if no row contains the separator | Its fields were missing, unless they were required | The whole value, in the first field | Check that the separator is correct |
| A row of a `boolean` field that no action assigns | `True` | Empty | In a new crosswalk, specify a default if you need one. A crosswalk from 1.x already has it |
| `DEBLANK` before `PIVOT_LONGER` | Blank columns removed | Blank columns pivoted, giving rows with empty values | Expect more rows |
| `PIVOT_LONGER` | Ordered by source column | Ordered by source row | Sort the output if you rely on its order |
| `UNITE` of empty cells | `''` | Empty | Test for a null, not for `''` |
| `NEW` with a comma in its value, or a value that is also a column's name | Changed: `Smith, John` became `Smith,John`, and a column's name became an identifier | The value as written | Update anything that matches the old text |
| `year` fields | A pandas period | The last day of the year, as a date | Read the year from the date |
| Lists, in a CSV or XLSX | As Python prints them: `['a', None]` | Items separated by <code>&#124;</code> | Split each cell at <code>&#124;</code>. A `list` field reads both forms |

## Update code that reads saved definitions

**whyqd** converts a 1.x definition when it opens it. Change your code only if it reads the JSON itself:

- `formatVersion` is new, and is `"2.0"`. A file without it is from 1.x. `@context` is new too.
- `array` is now `list`.
- `usdate` is now `date`, with a month-first policy.
- `time` is now `duration`, for a length of time. In 2.0, `time` is a time of day.
- `checksum` is now `checksums`, a list. Each has its algorithm, and what it was calculated from.
- `index`, the number of rows, is only in the data source, and not in the schema.

## Share with someone who has 1.x

Save the schema or the crosswalk with `save(format="1.x")`. If it contains something that is new in 2.0, the error names
it.

A transform that has run in 2.0 cannot be validated by earlier versions. Send the crosswalk and the source instead.
