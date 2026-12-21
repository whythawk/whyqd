# Running a transform

Found as a transform runs and saves its output: what fails it, what it warns of, and what its record shows.

## `transform-failed`

The source cannot conform to the destination, with how many problems in how many fields; resolve what its report lists, and run again. Raised as `ConformanceError`, which carries the report; under `strict=True` each warning is a fault.

## `transform-warned`

The source read with things to check, which its report lists.

## `output-ending`

`TransformDefinition.save`: a `path` whose ending is not its format's, such as `.prq`; name it with the format's own.

## `action-absent`

`CRUDAction.absent`, for `add`'s `before` and `crosswalk remove`: no action at that place; those there are given.

## `action-reads`

`ScriptParser.sourced`: a script already lists what it reads, and is given it again; name it once. `ScriptLine.written` in `whyqd.cli`: an action's rows or columns named more than one way, or by the file's numbers with no data source to find them in.

## `transform-unready`

`TransformDefinition.ready`, run by `process` and `diagnose`: the transform has no data source, no crosswalk, or neither, each named; add it first.

## `transform-unbuilt`

`TransformDefinition.save` before a run has built an output, or after one halted; run it, and save once it builds. `validate` on a transform that records no saved output; run it, and save what it builds.

## `list-separator`

`DataSourceParser.as_text`, run by `set` for CSV and XLSX: a list's item holds `\|`, which a text format separates items by, with the column and first row; save as Parquet or Feather, which keep lists.

## `output-changed`

`TransformDefinition.validate`: the output given is not the file the transform saved, by its byte hash, else its cells, or, for an output 1.x saved, its `table-1x`; validate the file it saved. The finding `DataSourceParser.verify` made is its cause.

## `output-unreproduced`

`TransformDefinition.validate`: the crosswalk run again on the source builds another output, Parquet and Feather compared typed, CSV and `.xlsx` by their cells, a 1.x output by `table-1x`; find what changed since it was saved. Names no term list: a list differing from its citation is refused as the transform loads (`reference-changed`).

## `format-unwritable`

`TransformDefinition.save`, and `DataSourceParser.set` and `writable`: a format whyqd does not write an output as, a PDF or `.xls`, refused before anything is saved; save as one of those named, which `DataSourceParser.WRITES` holds.

## `policy-on-destination`

A destination field declares how a publisher wrote it, which a shared schema cannot know; move it to the source field or the action.

## `type-conflict`

A source field's type cannot map to its destination's; change one.

## `constraint-required`

Cells that fail a constraint, with the count and first row; loosen it, or decide about the source.

## `constraint-unique`

Cells that fail a constraint, with the count and first row; loosen it, or decide about the source.

## `constraint-minimum`

Cells that fail a constraint, with the count and first row; loosen it, or decide about the source.

## `constraint-maximum`

Cells that fail a constraint, with the count and first row; loosen it, or decide about the source.

## `constraint-min-length`

Cells that fail a constraint, with the count and first row; loosen it, or decide about the source.

## `constraint-max-length`

Cells that fail a constraint, with the count and first row; loosen it, or decide about the source.

## `pivot-header-null`

`PIVOT_CATEGORIES` (its `transform`) names a header row whose source cell is empty, with the row; name a row that holds a category.

## `pivot-header-missing`

`PIVOT_CATEGORIES` (its `transform`) names a header row an earlier step removed, with the row; name a row the steps before it keep.

## `separate-parts`

`SEPARATE` (its `transform`) splits its source into more or fewer parts than it names destinations, with the most parts and the separator; name one destination for each part.
