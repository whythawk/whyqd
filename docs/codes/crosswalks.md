# Writing a crosswalk

Found as a crosswalk's actions are written and checked: a script's form, the order of its steps, and how `CATEGORISE` actions combine.

## `row-past-end`

A step, by its place, names rows past the end of the data source's file, a `PIVOT_CATEGORIES` header row among them.

## `rows-uncounted`

A step names rows, but the data source has no row count to check them by; derive it again.

## `action-structure`

`SEPARATE` (its `validate`, as the action is written) gives no separator, or reads more than one field, with its sources; write a separator, or name a single source. `SchemaPairParser.counted` finds more or fewer destination fields than the action's `destinations`, with both counts and its template. `RENAME` (its `validate`) has several source fields; write an action for each. `ActionParser.parse` finds any number of values but one for `NEW`, no source for an action that takes one, text outside the source's brackets, or a source for one that takes none; `BaseSchemaAction.validate` finds a term not of the kind its place in the structure takes, with the term; write the source as the action's template shows. `COLLATE` (its `validate`) finds a list where it takes a field, a nested script, or `~`; write each term on its own. `MorphParser.parse` finds anything after `<` for a morph that takes nothing, fields named for one that takes none, or none for one that takes them, or no rows, or rows that are not whole numbers, for one that takes them, with the action; remove them, or write them as its template shows.

## `script-form`

`CATEGORISE` and `PIVOT_CATEGORIES` (their `parse`) name no source, no source terms, no destination, no destination term, or no header rows, or header rows that are not whole numbers; `CategoryParser.hexed_by_part` finds no `<`, or `get_assigned_uniques` source terms not in brackets; write the part, its form shown. The script is not quoted, since the action reads it with its names as hexes.

## `field-unknown`

`CategoryParser.hexed_by_part` and `get_category_field`: a category script names a field its schema lacks, with the action and the schema; name one of its fields. `ScriptParser.get_schema_field`, for every other parser: a term is a field of neither schema, or not of the one schema searched, with the term as written, each field's hex given back its name; name a field of it.

## `action-unknown`

`ScriptParser.get_action_from_script`: a script's first term names no action, with the term; start the step with one the action catalogue lists. Or the script has no `>` or `<`, so its first term runs on, with the script; write it as `ACTION > destination < source`.

## `list-items`

What fills each item of a list field, numbered: each `CATEGORISE`'s source field and action, grouped where consecutive; a cited one's correspondence, release, action, and terms; and a `COLLATE`'s source fields, `empty` for `~`. A field another action writes, or a `COLLATE` fills from a list, is left out.

## `presence-text`

Actions read a text field by whether it has a value, so `0`, `N`, and `-` each count as one; specify its type as a number, a date, or a boolean. With a data source, the cells with a value, the most frequent values, and how many a number would read as zero or empty.

## `terms-together`

Actions assign several terms to a list field from one source term, or wherever a field has a value, so every such row has them all; the actions, terms, and source terms named.

## `category-overwritten`

Actions assign terms to a field of one value from several source fields, or from one source term, so where several apply only the last is kept; make the field a list, or pivot the columns into rows. With a data source, the rows where several apply, and no finding where there are none.

## `crosswalk-schemas`

The crosswalk, or a step, has no source and destination schemas; set both before its steps.

## `nesting-invalid`

A nested script is not a schema action, or names a destination, with the action; run it as its own step, or remove its destination. Or a source term opens with an action's name but has no brackets, so names no field; write the nested step inside `[` and `]`. Or a list inside the one flat list a morph or a category action reads, with the action; write its terms as a single list.

## `name-reserved`

A field's name begins with a prefix whyqd keeps for columns it builds (`__destination__`, `__nested__`), with the field, its schema, and the prefix; rename the field.

## `crosswalk-required`

No step builds required destination fields, each named; add a step for each.

## `field-unbuilt`

A step, by its place, reads destination fields no earlier step built, each named; move it after the step that builds them, or name a source field.

## `field-pivoted`

A step, by its place, reads fields an earlier `PIVOT_LONGER` turned into rows, each named with the action; move it before that step.

## `category-unknown`

A category step names a term its source or destination field lacks, the field's terms listed where there are no more than `Settings.REPORT_TERMS`, 10, and of more the nearest in spelling, at most that many, with how many there are; name one of them. A stored crosswalk holding one is found by `CrosswalkDefinition.diagnose`.
