---
title: Writing a crosswalk
summary: The codes whyqd reports as a crosswalk's actions are written, as the crosswalk is validated as a whole, and as diagnose reports how its CATEGORISE actions combine.
authors:
  - Gavin Chait
tags: codes, errors, warnings, facts, crosswalk, actions, scripts
---
# Writing a crosswalk

These codes are reported as an action is added to a crosswalk, by `add` in Python or `whyqd crosswalk add`; as the
crosswalk is validated as a whole; and as `diagnose` reports how its actions combine. Each action is checked as it is
written, so an action with an error is never saved. How a crosswalk is written: [Define a
crosswalk](../workflow/crosswalk.md).

## A script's form

A script follows its action's template, which `whyqd crosswalk actions NAME`, or the action's own page, shows:
`ACTION > 'destination_field' < ['source_field']`.

### `action-unknown`

The script's first word is not an action, or it has no `>` or `<`, so it is not a script at all. `whyqd crosswalk
actions` lists every action. An action an extension provides is named `ext_…`, and its extension must be specified on
the crosswalk first, by `--extension` ([Extending whyqd](../strategies/extend.md)).

### `field-unknown`

A field the script names is not one of the schema's: of the source schema after `<`, of the destination schema after
`>`. The message names the field as written, and the schema. Field names are case-sensitive and must be spelt
exactly, spaces included. At the command line, a shell may also have changed a name containing `$` or `!` before
**whyqd** saw it; if the name is right as you typed it, add the action from a file, by `--file`.

### `category-unknown`

A `CATEGORISE` or `PIVOT_CATEGORIES` script names a term that the field's categories do not contain. The message
lists the field's terms, or, where there are many, the nearest in spelling. If the term is in the data but not in the
source schema, derive the field's categories again, `whyqd schema field SCHEMA FIELD --categories-from DATA`, then
update the crosswalk's copy of the schema, `whyqd crosswalk set CROSSWALK --source SCHEMA`.

### `script-form`

A part of a `CATEGORISE` or `PIVOT_CATEGORIES` script is missing or malformed: no source field, no source terms in
brackets, no destination term, no `<` before the source, or header rows that are not whole numbers. The message
shows the form the part takes, such as `> 'field'::'term' < 'field'::['term']`. A `CATEGORISE` that references a
correspondence names only its two fields: `CATEGORISE > 'destination' < 'source'`.

### `action-structure`

The script does not have the parts its action takes: a source for an action that takes none, none for one that
takes one, more destination fields than the action writes, several source fields for `RENAME`, more than one value for
`NEW`, or text outside the brackets of a list. The message names what is wrong. Write the script as the action's
template shows.

### `nesting-invalid`

A script inside another is not one that can be nested. Only an action that produces a column, such as `CALCULATE`,
can be nested, inside `[` and `]`, and it names no destination of its own. Run any other action as its own script.
Also reported where an action's name appears in a source term without brackets, so that it names no field.

## The crosswalk as a whole

These are checked as the crosswalk is validated, and `diagnose` reports each with the place of the action concerned.
[Validate it](../workflow/crosswalk.md#validate-it).

### `crosswalk-schemas`

The crosswalk has no source schema or no destination schema. Set both before you add an action: every script is read
against them.

### `name-reserved`

A field's name begins with `__destination__` or `__nested__`, which **whyqd** reserves for the columns it creates as
a crosswalk runs. Rename the field.

### `crosswalk-required`

No action produces the destination fields that the destination schema requires. Add an action for each, or, if the
source has nothing for one, ask whether it should be required.

### `field-unbuilt`

An action reads a destination field before any action has produced it. Actions run in order, so move the action after
the one that produces the field, or have it read a source field instead.

### `field-pivoted`

An action reads fields after a `PIVOT_LONGER` has pivoted them into rows, so they are no longer columns. Move the
action before the pivot. [From wide to long](../strategies/long-or-wide.md#from-wide-to-long).

### `column-missing`

An action reads a column that the data source does not have. This is most often because the publisher has renamed or
removed it since the crosswalk was written, or a setting has changed how the file's header was read. Look at the data
source's columns (`whyqd source derive`, then `whyqd schema derive` and `whyqd schema show`):

- If the column has another name, remove each action that reads it, update the crosswalk with a source schema that has
  the new name, and add the actions again. The crosswalk does not accept the schema while an action reads the old name.
- If the publisher has removed it, remove the action, or change it to read what is left.
- If the names are not those in the file, correct the [setting](../workflow/import.md#find-the-setting-for-what-you-see),
  and derive the data source again.

A column that no action reads may be missing, and is not reported.

### `row-past-end`

An action names row indexes past the end of the data source, whose row count the message reports. This is most often a
`DELETE_ROWS`, or a `PIVOT_CATEGORIES` header row, written for another file of the same publisher's, or for this file
before a dialect setting changed its rows. Look at the rows again (`whyqd source show`), and correct the indexes.

### `rows-uncounted`

The crosswalk names rows, but the data source records no row count to check them against, as one written or edited
by hand may not. Derive the data source again.

## How `CATEGORISE` actions combine

`diagnose` reports these from the actions as a whole, as no single action is wrong. A crosswalk with them is valid,
and `validate` reports none. Each shows what the actions will do, for you to confirm. [Common
gotchas](../strategies/gotchas.md#terms).

### `presence-text`

A warning. Actions assign terms by whether a column has a value (`::[True]` or `::[False]`), but the column is text,
so `0`, `N`, and `-` each count as a value. Given the data source, the message counts the cells with a value, names
the most frequent, and reports how many would be zero or empty as a number. Specify the column's type, as a `number`, a
`date`, or a `boolean`, and a zero or an `N` is then no value. [Every row has the
term](../strategies/gotchas.md#every-row-has-the-term).

### `category-overwritten`

A warning. Several actions assign terms to a destination field that contains one value, from several source fields,
or several terms from one source term, so where more than one applies, the last action's replaces the others. Given
the data source, it is reported only if such rows exist. Specify the destination field as a `list`, so that each
action adds its term; or pivot the columns into rows. [A row has only one of its
terms](../strategies/gotchas.md#a-row-has-only-one-of-its-terms).

### `terms-together`

A fact. Actions assign several terms to a list field from one source term, or wherever one column has a value, so
every such row has all of them. It may be meant, as where one kind of relief counts as two; check that every such row
should.

### `list-items`

A fact, for each list field: what fills each of its items, in order. Lists read side by side, such as a list of terms
and a list of their amounts by `COLLATE`, must have their items in the same order, or each term is paired with
another's amount. Check that they do. A `CATEGORISE` that references a correspondence fills one item for each term
the correspondence maps, the same for every source, so that a crosswalk reused for the next file preserves its order.
