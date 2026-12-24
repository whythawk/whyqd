---
title: Change log
summary: What changed in each version of whyqd, and what to change when you upgrade.
authors:
  - Gavin Chait
tags: wrangling, crosswalks, versions, upgrading
---
# Change log

## Version 2.0.0 (unreleased)

Version 2.0.0 rebuilds **whyqd** on Polars. It adds a command line, and reports what 1.x guessed or left out. It opens
the definitions that 1.x saved, and crosswalk scripts are written the same way. Code written for 1.x needs the breaking
changes below, and an output from 1.x may be wrong in ways that 1.x did not report: read
[Migrating from 1.x](migration.md) before you upgrade.

### Breaking changes

- Python 3.12 or later is required. Remove `WHYQD_MEMORY`, `WHYQD_CPUS`, and `WHYQD_SPILLWAY` from any `.env` file, as
  **whyqd** cannot be imported while the file has them ([before you install](migration.md#before-you-install)).
- `get_data()` and `transform.data` return Polars dataframes, which `.to_pandas()` converts. The first column of source
  data is now `__row__`, the row index ([change your code](migration.md#change-your-code)).
- pandas, saving XLSX, and validating a checksum that 1.x saved each need an [extra](installation.md#extras).
- `derive_model` accepts `dialect`, `names`, and `sheet`, instead of `header`, `sheet_name`, and pandas' settings
  ([find the setting](workflow/import.md#find-the-setting-for-what-you-see)).
- The header, and every row above it, are no longer in the source data. If you import a file again, renumber any action
  that specifies rows ([change your code](migration.md#change-your-code)).
- A transform fails, with a report, if a value cannot be coerced, has two meanings, or does not meet a constraint. 1.x
  guessed, or left it empty: it read `2024/04/01` as 4 January
  ([run each transform again](migration.md#run-each-transform-again)).
- A crosswalk's errors are reported, where 1.x ignored some of them: a term that its action does not use, a category that
  its field does not have, or a column that its source does not have
  ([validate a crosswalk](workflow/crosswalk.md#validate-it)).
- 1.x cannot open what 2.0 saves, unless you save a schema or a crosswalk with `format="1.x"`. The type `array` is now
  `list`, `time` is now `duration`, and `usdate` is now a `date` with a policy
  ([share with someone who has 1.x](migration.md#share-with-someone-who-has-1x)).
- A source that has changed raises `ValueError`, not `AssertionError`. Replace `model.checksum` with
  `model.get_checksum("bytes")` ([change your code](migration.md#change-your-code)).
- An output's ending is in lower case, such as `.parquet`. Each CSV has a `.csv-metadata.json` file saved beside it, and
  XLS is no longer saved ([change your code](migration.md#change-your-code)).
- `whyqd.parsers` is internal. `DataSourceParser` is now in `whyqd.sources.datasource`, without `coerce_to_schema`
  ([change your code](migration.md#change-your-code)).

### New

- A command line, `whyqd`, for the whole workflow ([every command](commands/index.md)).
- An agent guide, `whyqd guide`, with which an agent can do the work with you
  ([why work with an agent](agents/index.md)).
- `diagnose` lists the errors and warnings in a file, a crosswalk, or a transform
  ([ask what would correct it](workflow/import.md#ask-what-would-correct-it)). Each has a [code](codes/index.md), which
  the documentation explains.
- Source terms that a crosswalk is missing are reported. 1.x left them out, and reported nothing
  ([check each crosswalk](migration.md#check-each-crosswalk-for-missing-terms)).
- A field's policy specifies how its dates and numbers are written, and dates that Excel has swapped are found
  ([specifying data types](strategies/reading.md)).
- `preview` shows what each action does to the first rows
  ([preview each action](workflow/transform.md#preview-each-action)).
- A term list defines a field's terms, derived from an ontology or a table, at a recorded version
  ([define the terms](workflow/destination-schema.md#define-the-terms)).
- A correspondence maps source terms, or column names, once, for reuse in any crosswalk
  ([prepare a correspondence](workflow/correspondence.md)).
- Definitions are linked data, as JSON-LD. A transform's provenance is exported as PROV-O, and a CSV is described by CSV
  on the Web ([share it](workflow/share.md#share-it)).
- Extensions add your own types and actions ([extending **whyqd**](strategies/extend.md)).
- Tables in a PDF can be opened, though this is experimental
  ([a PDF is not a table](strategies/files.md#a-pdf-is-not-a-table)).
- The items of a list can have a type, and a field can have a currency
  ([types](workflow/destination-schema.md#types)).
- The documentation is rewritten, with a quick start, the whole workflow, eight tutorials, and five case studies
  ([**whyqd**](index.md)).

### Your output

[Check your output](migration.md#check-your-output) has every difference, and what to do about each.

- Negative currency amounts, such as `£-826.80`, remain negative.
- The characters of a CSV that is not UTF-8, such as `£`, are preserved, or you are warned. 1.x removed them.
- Text such as `N/A` is preserved, unless you specify it as a missing value. 1.x left it empty.
- A cell that contains only spaces no longer counts as a value.
- A row of a `boolean` field that no action assigns is empty, not `True`.
- A list in a CSV or XLSX is written `small|retail`. A `list` field reads that, and the form that 1.x wrote.
- A `year` is the date of its last day, not a pandas period.
- `PIVOT_LONGER` orders its rows by source row, not by source column.

## Version 1.2.8 (2026-04-19)

- Null guard on `parse_string` to prevent accidentical coercion of `pd.NA` to `'<NA>'`.

## Version 1.2.7 (2026-04-16)

- Fixed brittle reference to `WHYQD_SPILLWAY` temporary directory to be more robust.

## Version 1.2.6 (2026-04-16)

- Fixed brittle reference to `WHYQD_SPILLWAY` temporary directory to be more robust.

## Version 1.2.5 (2025-09-30)

- Fixed date parser error when date is an int POSIX timestamp.

## Version 1.2.4 (2025-09-29)

- Fixed date parser error when date is an int POSIX timestamp.

## Version 1.2.3 (2025-09-12)

- Minor change in Ray dependency.

## Version 1.2.2 (2025-09-11)

- Fix to ISO date conversion where string is already in ISO-format.
- Ray dependency fix where checking for location of temporary directory.

## Version 1.2.1 (2025-07-19)

- Minor change in Ray dependency.

## Version 1.2.0 (2025-03-13)

- Upgrading Pydantic from version 1 to 2. This is not backwardly compatible.
- Upgrading Modine and Ray.
- No functional or API changes.

## Version 1.1.3 (2024-03-08)

- Continuing to improve exception error messages to be more helpful.

## Version 1.1.2 (2024-03-08)

- Improved `CATEGORISE` action parser to handle greater variety of text edge cases (especially comma-separated terms).
- More helpful error messages for `TypeError` coercion problems where a specified type mismatch occurs.

## Version 1.1.1 (2024-02-12)

- Fixes for where source field names include special characters (newlines / tabs) or characters used in scripts. As whyqd is used for more this may need thorough review.

## Version 1.1.0 (2023-12-12)

- Fixes to tests

## Version 1.0.9 (2023-12-12)

- Added in new `usdate` data type which supports automatic date type coersion from US date formats (`MM-DD-YYYY`).
- New `COLLATE` action permitting scripts which collate a column-wise list of fields into an ordered `array` data type.
- Updated all dependencies, which necessitated a bump to the minimum supported Python version being 3.9.
- New tutorial to demonstrate the `COLLATE` and `usdate` features.
- Ray settings for initialisation will now be more forgiving. You don't need to provide default values.

## Version 1.0.8 (2023-08-10)

- CategoryModel terms now use StrictBool to avoid Pydantic's liberal interpretation of booleans.

## Version 1.0.7 (2023-08-09)

- Minor fix.

## Version 1.0.6 (2023-08-09)

- Minor fix.

## Version 1.0.5 (2023-08-09)

- Additional ambiguity checks for category term edge case where source or destination fields can share category names.

## Version 1.0.4 (2023-08-08)

- Ambiguity checks for string blank space. If source data includes, should not be removed to preserve original structure.

## Version 1.0.3 (2023-08-07)

- Disambiguation where schema subject and object field categories have the same name.

## Version 1.0.2 (2023-07-05)

- Dependency updates.

## Version 1.0.1 (2023-07-05)

- Permitting `nrow` limit on Parquet files.

## Version 1.0.0 (2023-05-10)

This version shares some features with the previous version, but is a complete refactoring and conceptual redesign. It is
not backwardly compatible. Future versions will maintain compatability with this one.

- Separated data models from schema models so that crosswalks are schema-to-schema.
- Complete revision of the API into four discrete `Definition` classes, `SchemaDefinition`, `DataSourceDefinition`,
  `CrosswalkDefinition` and `TransformDefinition`.
- Removed `filters` and `actions` that are no longer relevant (including `REBASE`, and `MERGE`).
- Simplified `CATEGORISE` since it no longer requires deriving terms as part of the crosswalk.
- Crosswalks are designed to support continuous integration.
- Pydantic models are more transparent via each `Definition`'s `.get` property.
- Refactored Pandas to support Modin and Ray for data >1 million rows.
- Mime type support for data sources in `Parquet` and `Feather`.
- Rewrote documentation in MKDocs from Sphinx.
- Revised all tutorials and documentation.

## Legacy version history

- 0.6.2: Fix for parsing ambiguity errors, plus Excel row-count exceeded on save.
- 0.6.1: Minor correction for row count.
- 0.6.0: Ensuring consistent optional column 'name' change for header row, plus new row-count in input and working data.
- 0.5.0: Breaking API changes, including a complete rebuild to support Pydantic and type annotations.
- 0.3.1: Minor documentation corrections & updated Manifest.
- 0.3.0: Introduced `Morph` table restructuring functions.
- 0.2.0: Refactored `Action` wrangling functions to support new drop-in actions.
- 0.1.1: Minor bug fixes.
- 0.1.0: Initial release.