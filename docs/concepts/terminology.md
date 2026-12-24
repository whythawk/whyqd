---
title: Terminology
summary: The terms whyqd uses, what each means, and how they fit together.
authors:
  - Gavin Chait
tags: concepts, terminology, definitions, glossary
---
# Terminology

**whyqd** uses one term for each concept, everywhere: in the documentation, the commands, the messages, and the code.

In one sentence: you **import** **source data**, **derive** a **source schema** from them, **define** a **destination
schema**, and write a **crosswalk** of **actions** from one to the other, which a **transform** **performs** to
**produce** **destination data** that **conform** to your schema.

## Definitions

A **definition** is anything you save from **whyqd**. There are six kinds, and each is a JSON file:

| Term | Means |
|---|---|
| data source | One source: its path, its format, its columns, and its checksums |
| schema | The fields that data have, or must have. A **source schema** describes source data, and a **destination schema** the data you need |
| term list | A published list of terms at one version, such as an ontology's, or a private one of your own |
| correspondence | A mapping of source terms, or of column names, onto a term list or a schema, which you can use again |
| crosswalk | The mapping of a source schema's fields to a destination schema's, as a series of actions |
| transform | A crosswalk performed on source data, with a record of both and of the output |

## Data

| Term | Means |
|---|---|
| source data | The data to be transformed, as their publisher prepared them. They are never changed |
| destination data | The data a transform produces, which conform to the destination schema |
| output | The file the destination data are saved to |
| tabular data | Data in rows and columns, whatever the file's format |
| column, field | A column is a part of the data. A field is the part of a schema that describes it |
| row number, row index | A row number is the one a spreadsheet shows, counted from 1. A row index is counted from 0 after the header, and is the one a script uses |
| missing value | Text that means there is no value, such as `N/A` |
| long data, wide data | One row for each value, and one column for each, such as a year |

## Schemas and their fields

| Term | Means |
|---|---|
| type | What kind of value a field contains, such as a number or a date |
| constraint | A requirement that a field's values must meet, such as `required` |
| category | One of the terms that a field's values may be |
| policy | The rules by which a field's text is coerced to its type, such as the order of a date |
| format | How a date, number, or boolean is written, as part of a policy |
| coerce | To convert a value to its field's type, by its policy. A value that cannot be coerced is an error, and is never quietly left empty |
| minimum transformable schema | The least a source schema needs: a field for every column, each of them text, with the categories a crosswalk will use |
| convenience schema | A schema you design to make a transform easier, between the source and the destination. It requires little, and may serve one source or many |
| interim data | The output of a transform to a convenience schema, and the source of the next |

## Crosswalks and their actions

| Term | Means |
|---|---|
| action | One operation in a crosswalk, such as `RENAME` |
| script | The text that defines an action |
| source term, destination term | A category in a source field, and the one it is assigned to in a destination field |
| modifier | A sign in a script that changes how a field is used, such as `+` or `~` |
| subject, object | In a correspondence, the term that is mapped, and the term it is mapped to |

## Checks

| Term | Means |
|---|---|
| validate | To confirm that a definition is valid, or that a file is the one recorded. It fails if not |
| diagnose | To report every error and warning at once. It does not fail |
| error | A problem that stops a transform, or makes a definition invalid |
| warning | Something to check, which stops nothing |
| checksum | A short text calculated from a file or a definition, by which it is confirmed as unchanged |
| citation | Who created a source or a definition, and how to credit them |
| reference | How a definition identifies the term list or correspondence it uses, by its version and checksum |
| provenance | The record of what a transform used and produced, and when |

## Working with an agent

| Term | Means |
|---|---|
| agent | A language model that runs **whyqd**'s commands for you, and interprets what you ask in your own words |
| conversation | The turns between you and an agent, as distinct from one complete request |

For the keys of a saved definition, see the [vocabulary](../ns/index.md).
