---
title: Crosswalks
summary: Why whyqd transforms schemas and not data, and why a crosswalk is written to be read.
authors:
  - Gavin Chait
tags: concepts, crosswalks, actions, transformation, reuse
---
# Crosswalks

!!! quote "Definition"
    Crosswalks are mappings of the relationships between fields defined in different metadata [schemas](schemas.md).
    Ideally, these are one-to-one, where a field in one has an exact match in the other. In practice, it's more
    complicated than that.

Everyone who restructures data performs a crosswalk. Most people do it in their heads, or in a spreadsheet, or in a few
hundred lines of code that made sense at the time. **whyqd** makes it a document.

## Transform schemas, not data

Two different jobs are usually done at once:

1. Restructuring: source columns and types become destination columns and types.
2. Correction: individual values are changed so that they are valid.

Most tools for tidying data put you in front of the data, and you change what you see. The result is a script that
does both jobs, with corrections for particular rows and cells. It transforms that one file. It is sensitive to the
smallest change in the next one, and difficult for anyone else to review. Complex data have been traded for a complex
script.

**whyqd** separates them:

!!! tip "Strategy"
    Transformations are performed on schemas, not source data.

A crosswalk maps the fields of one schema to the fields of another. Ultimately, data are transformed, but the objective
is that *any* data that conform to the source schema can be restructured by the same crosswalk. Corrections are left to
you, or to whatever receives the data, where they can be made on purpose.

## Explicit is better than implicit

!!! tip "Strategy"
    Don't leave transformation steps out.

A crosswalk is a series of actions, performed in order. They are everything that happens. There are no hidden
assumptions, nothing is corrected quietly on the way, and what **whyqd** cannot do without guessing, it does not do.
It reports an error instead, and you decide.

The same crosswalk, on the same source, always produces the same output.

## Crosswalks are read more than they are written

A script reads from left to right, from the destination schema that you know, to the source schema that you may not:

```text
CATEGORISE > 'relief'::'Charity' < 'Current Relief Type'::['Mandatory']
```

*Perform this **action**, to create this **destination field**, from these **source fields**.* Someone who knows
business rates, and has never written code, can read that line and tell you that it is wrong. That is worth more than
any test, because no software knows what *Mandatory* means.

There are only fifteen [actions](../strategies/crosswalk.md#action-scripting-summary). That is a limit, on purpose. The
more ways there are to say something, the harder it is to read what was said.

## Two ways to work

**Schema to schema.** You know both schemas before you start. Define or import them, write the crosswalk, and validate
it. No data are needed until you apply it. This is how you work with a publisher who releases the same file every month.

**Data to schema to schema.** You have a file, and no idea what is in it. Derive a
[minimum transformable schema](schemas.md#the-minimum-transformable-schema) from it, and continue as before. There is a
temptation to explore the data, but that risks biased or destructive data strategies. Focus on definitions and
transformation.

Most projects start with the second, and become the first. With time, as you build a library of crosswalks, you spend
less of it writing new ones.

## Next

[Data probity](probity.md) describes what anyone can then confirm. To write a crosswalk, start with
[Define a crosswalk](../workflow/crosswalk.md).
