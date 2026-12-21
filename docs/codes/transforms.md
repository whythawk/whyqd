---
title: Running a transform
summary: The codes whyqd reports as a transform runs its crosswalk on a data source, saves its output, and is validated later.
authors:
  - Gavin Chait
tags: codes, errors, warnings, transform, output, constraints, validate
---
# Running a transform

These codes are reported as a transform performs its crosswalk on a data source, by `process` in Python or `whyqd
transform run`; as it saves its output; and as it is validated later. `diagnose`, or `whyqd transform diagnose`,
reports every one a run would meet, and saves nothing. How a transform is run: [Transform your
data](../workflow/transform.md). How a cell is coerced to its type, and its codes: [Reading a cell as a
type](types.md).

## The run

### `transform-unready`

The transform has no crosswalk, or no data source, so it cannot run. Add whichever the message names.

### `transform-failed`

The source data do not conform to the destination schema. The message counts the errors and the fields they are in,
and the report lists each, with its own code: a cell that cannot be coerced ([Reading a cell as a type](types.md)),
a constraint not met (below), or a term the schema does not list ([Term lists and correspondences](terms.md)).
Correct each, and run the transform again. Nothing is saved from a run that fails. [Find out what to
specify](../workflow/transform.md#find-out-what-to-specify).

### `transform-warned`

The transform ran, with warnings, each in the report with its own code. The output is complete, but each warning is
something to check: most are readings to confirm ([A reading to confirm](types.md#a-reading-to-confirm)).

### `type-conflict`

A source field's type cannot be coerced to its destination field's, such as a `date` mapped to a `number`. It is
found before any cell is read. Change one of the two types.

### `policy-on-destination`

A destination field has a `format` or `rules`, which specify how a publisher wrote its values. A destination schema
is shared by every source, so it cannot know how each wrote them. Move the `format` and `rules` to the source field,
or to the action that produces the destination field.

## Constraints

A destination field's constraints are checked after every action has run. Each of these is an error, reported with
how many cells fail it and the first row. Ask first whether the source is wrong, or the constraint is: [What counts
as valid](../strategies/gaps.md#what-counts-as-valid).

### `constraint-required`

The destination field requires a value, and these rows have none. The source may lack it for these rows, which is
for its publisher; or a `CATEGORISE` assigns no term to some of the source's terms; or the rows are not data, such as
totals or notes, which `DELETE_ROWS` removes. If the field cannot always have a value, it should not be required.

### `constraint-unique`

The destination field's values must be unique, and these are repeated. Rows may be repeated in the source, which
[`DEDUPE`](../actions/dedupe.md) removes, or the field is not the identifier it was assumed to be.

### `constraint-minimum`

These values are below the destination field's minimum.

### `constraint-maximum`

These values are above the destination field's maximum.

### `constraint-min-length`

These texts have fewer characters than the destination field allows. A reference that has lost its leading zeros is
the most common case: [A reference has lost its zeros](../strategies/gotchas.md#a-reference-has-lost-its-zeros).

### `constraint-max-length`

These texts have more characters than the destination field allows.

## An action as it runs

These are found only as an action runs on the data, as they depend on what the rows contain.

### `pivot-header-missing`

A `PIVOT_CATEGORIES` action names a row index as a header, but an earlier action has removed that row. Name a row
that no earlier action removes, or move the action before the one that removes it.

### `pivot-header-null`

A `PIVOT_CATEGORIES` action names a row index as a header, but the row's cell in its column is empty. Name a row
that contains a category. Look at the rows again, by `whyqd source show`, as a dialect setting may have moved them.

### `separate-parts`

`SEPARATE` splits a column into more parts than the action has destination fields: the message reports the most
parts in any row. Write a destination field for each part.

### `action-absent`

There is no action at the place named. Actions are counted from 0; the message reports how many the crosswalk has.

### `action-reads`

The source fields of an action are specified twice: in the script, after `<`, and apart from it. Specify them once.

## The output

### `output-ending`

The output's name does not end as its format's files do, such as a Parquet file named `.csv`. Rename it to match, or
specify the format meant.

### `format-unwritable`

**whyqd** cannot save its output in that format. It saves `csv`, `xlsx`, `parquet`, and `feather`.

### `list-separator`

The output is a text format, such as CSV, and a list field has an item containing `|`, which a text format uses to
separate a list's items. The message names the column and the row. Save as Parquet or Feather, which preserve lists.

### `transform-unbuilt`

The transform has no output yet, to save or to validate. Run it first, and save its output.

## Validating the output

A transform records the checksums of its data source, its crosswalk, and its output, so that anyone can validate
that they belong together: [Validate the transform](../workflow/share.md#validate-the-transform). The command line
exits with 4 for each of these.

### `output-changed`

The output given is not the file the transform saved: some value differs. Validate the file it saved, or, if this
output is meant to replace it, run the transform again.

### `output-unreproduced`

Performing the crosswalk again on the data source does not produce the output saved. If an extension the transform
used has changed version, or its data, since, the message names it, as the likely cause. Otherwise, find what
changed: the data source, the crosswalk, or the schemas.
