---
title: Common gotchas
summary: Results that are wrong, or surprising, with no error to tell you so. Find yours by what you see.
authors:
  - Gavin Chait
tags: strategies, gotchas, troubleshooting, types, dates, rows, terms
---
# Common gotchas

If **whyqd** knows that something is wrong, it stops, or warns you. This page is for everything else: the output is
saved, the transform is valid, and the answer is not what you expected.

Most of these are not faults in **whyqd**, or in what you did. They are what happens when software and people disagree
about what some data mean, and neither says so. All of them have happened to somebody careful.

| You see | Look at |
|---|---|
| Every row has the term, when only some should | [Every row has the term](#every-row-has-the-term) |
| Some rows have no term, when they should | [Some rows have no term](#some-rows-have-no-term) |
| A row has one term, when it should have two | [A row has only one of its terms](#a-row-has-only-one-of-its-terms) |
| A reference is too short | [A reference has lost its zeros](#a-reference-has-lost-its-zeros) |
| An address, a gene, or a code is a date | [Something that was never a date is one](#something-that-was-never-a-date-is-one) |
| Dates are wrong, and there was no warning | [The dates are wrong](#the-dates-are-wrong) |
| A date is right, but from the wrong column | [The wrong column was selected](#the-wrong-column-was-selected) |
| A row is missing, or a title is still there | [The wrong rows were deleted](#the-wrong-rows-were-deleted) |
| There are still duplicates | [Duplicates were not removed](#duplicates-were-not-removed) |
| Words are cut short, or names have odd letters in them | [Text is damaged, or missing](#text-is-damaged-or-missing) |
| You changed a schema, and nothing happened | [A change has no effect](#a-change-has-no-effect) |
| A list is empty, when it should be missing | [A missing list is an empty one](#a-missing-list-is-an-empty-one) |
| A definition that worked yesterday is an error | [A definition stops working](#a-definition-stops-working) |

## Terms

### Every row has the term

You assigned a term wherever a column has a value, with `[True]` as the source term, and the column is text. In a text
field, `0`, `N`, and `-` are all values.

**Specify the column's type first**, as a `number`, a `date`, or a `boolean` with its format. A zero, or an `N`, is then
`False`. [Yes or no](reading.md#yes-or-no) describes how.

### Some rows have no term

A term in the source schema was never assigned to anything. **whyqd** assumes that this is on purpose, as it often is.
Nobody assigns the *no* in a column of *yes* and *no*.

It may also be a spelling. `Retail` and `retail` are two terms, and so are `Retail` and `Retail` with a space after it.

**Look at the list of categories** in the source schema, and not only at the actions, and assign every one that means
something. If you use a [correspondence](../workflow/correspondence.md), a term that you have not mapped is an error, so
this cannot happen.

### A row has only one of its terms

A property has small business relief, and charity relief. Each has an action, and both actions are right. The second
replaced the first, as a field has one value.

**Make the destination field a `list`**, and each action adds to it. Or, if your destination needs a row for each,
[pivot the columns](long-or-wide.md#from-wide-to-long). If only one of them matters, put its action last.

## Values

### A reference has lost its zeros

`0000130842` is now `130842`. There are two places this happens:

- **In your definitions.** The field is a `number`. [Make it a `string`](reading.md#two-decisions), as you will never add
  up two references.
- **In Excel.** Somebody opened the file, and it decided that the reference was a number. If you have a workbook, you
  are warned, with `stored-as-other-type`. If they saved it as a CSV, there is nothing left to find.

Ask the publisher how many characters a reference should have. If it is always the same number, the zeros can be
restored, by an [extension](extend.md).

### Something that was never a date is one

House numbers *2-4* are 2 April. The gene *SEPT2* is 2 September. Excel saw something that could be a date, and made it
one.

It cannot be undone by a setting. [What a spreadsheet shows, and what it
stores](files.md#what-a-spreadsheet-shows-and-what-it-stores) describes how to find them, so that you can ask for the
original.

### The dates are wrong

The day and the month have been exchanged. You are warned of this only if some of the column was left as text, as that is
the only evidence. If every date had a day of 12 or less, they were all exchanged, and the column looks perfect.

**Compare a few dates with another source**, such as an earlier file, or the publisher's website. Be suspicious of any
column whose days are never above 12, and of reliefs, contracts, or tax years that all begin on the fourth of January.
[Dates that Excel has swapped](reading.md#dates-that-excel-has-swapped) describes how to correct them.

### The wrong column was selected

[`SELECT`](../actions/select.md) uses the **last** of its fields that has a value, and not the first. Put the one you
prefer at the end.

If you want the newest or the oldest of several dates, whichever column it is in, use
[`SELECT_NEWEST`](../actions/select_newest.md) or [`SELECT_OLDEST`](../actions/select_oldest.md).

## Rows

### The wrong rows were deleted

There are two causes:

- **You used the numbers that your spreadsheet shows.** It counts from 1, and includes the header. A script counts from
  0, after it. [Define a crosswalk](../workflow/crosswalk.md#write-the-actions) describes how to convert them.
- **It is a new file.** [`DELETE_ROWS`](../actions/delete_rows.md) specifies positions, so if this release has one more
  line of notes at the top, every position is wrong by one.

**Look at those rows in every file**, before you use a crosswalk again.

### Duplicates were not removed

[`DEDUPE`](../actions/dedupe.md) compares every column in the **source**, including those that are not in your output. Two
rows that look the same to you may differ in a column that you do not use, or by a space at the end of a name.

If it is only the spaces, remove them as you import the file, with
[`trim`](../workflow/import.md#find-the-setting-for-what-you-see).

## Files and definitions

### Text is damaged, or missing

- `CafŽ`, or `Â£`, is an [encoding](files.md#text-that-looks-wrong). The first can be corrected, and the second cannot.
- A name that stops in the middle is usually from a [PDF](files.md#a-pdf-is-not-a-table). **Nothing warns you**, so check
  the longest value in each column.

### A change has no effect

You corrected a schema, ran the transform again, and the result is the same.

A crosswalk contains its **own copy** of both schemas, so that it always means what it meant when you wrote it. Update the
copy, with `crosswalk.set(schema_source=…)`, or `whyqd crosswalk set FILE --source SCHEMA`.

It is the same for a correspondence, or a term list. A definition references one version, so if you add to it, store the
new version, and [reference it again](reuse.md#the-next-file-from-the-same-publisher).

### A missing list is an empty one

A CSV contains only text, and has no way to write the difference between a list with nothing in it, and no list at all.
Save as Parquet or Feather, which do.

### A definition stops working

This one is an error, [`reference-missing`](../codes/terms.md#reference-missing), and it is here because it surprises
everyone once.

A schema that references a term list does not contain it, and neither does a crosswalk that references a correspondence.
Each needs the list **every time you import it**. Yesterday you had specified the list, or you were on another computer.

**Store a copy once**, and set `WHYQD_STORE` to the folder it is in, as
[Define a destination schema](../workflow/destination-schema.md#store-the-term-list) describes. If you send somebody the
schema, send the list too.

## Tell us about yours

This page grows with every problem that turns out to be in the data, and not in the software. If one has cost you an
afternoon, [tell us](https://github.com/whythawk/whyqd/issues) what you saw, and what it was. Please do not send the data.
