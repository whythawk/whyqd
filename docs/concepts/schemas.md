---
title: Schemas
summary: How a schema describes data separately from the data, what the minimum transformable and convenience schemas are, and what metadata are for.
authors:
  - Gavin Chait
tags: concepts, schema, metadata, minimum transformable schema, convenience schema, types
---
# Schemas

A **schema** defines the structural organisation of tabular data. Each column is identified by a field name, and defined
by its type, its constraints, and the terms it may contain.

You can think of a field as a column in a table, or a field in a database. The fields of your destination schema are
likely to be those in your database, or in your analytical software.

It describes the data, and does not contain them. That separation is the idea that everything else in **whyqd** rests
on. If you know the schema that your data will conform to, you can write your software and your analysis before any data
arrive. If you know the schema that a source has, you can plan how to transform it without opening it again.

## A schema is a choice

There is no one way of defining how data should be structured. A schema's structure is based on decisions you need to
make, and somebody else, with a different question, would make different ones.

So decide on purpose, and write down why. Every field has a description for exactly that. Where your field already has a
standard, use it, as a shared choice is worth more than a better one that only you have made.

There are two kinds of schema in every transform, and they are not equal:

| | Source schema | Destination schema |
|---|---|---|
| Describes | Data as their publisher prepared them | Data as you need them |
| Comes from | The data: you derive it | You: you define it |
| Assumes | As little as possible | Exactly what you decide |
| Is used for | Sources with that structure | Every source you transform |

## The minimum transformable schema

No matter how brutally ugly source data may be, they can be reduced to a defined schema, and transformed from there.

The **minimum transformable schema** is the least that a source schema needs. It is derived from source data with the
fewest assumptions possible:

- **There is a field for every column.** Its name is the one in the header row or, if there is no header, or only a
  complicated one, a name that you specify.
- **Every field is text**, unless you specify otherwise. Text preserves whatever the publisher wrote. There is no type
  guessing, and so no potential for ambiguity. Any other type is your decision, and is documented in the schema.
- **Terms are defined in the schema**, and not during the transformation. If a crosswalk will assign *Retail Discount* to
  another term, then *Retail Discount* must be one of the field's categories.

It is enough. You do not have to tidy a source before you can describe it. Transformation gets you to where you need to
be, to perform more complex restructuring and analysis.

## The convenience schema

Most sources need only one crosswalk. If you can't get from your source to your destination in one, design a schema to
connect them, and transform your data in two steps.

A **convenience schema** is one you design to make a transform easier. It requires as little as possible, as the
destination schema is your objective. There are two reasons to use them:

- **For one source**, to separate tidying it from restructuring it. The schema has the structure of the source, without
  the mess. You may never need it again. [Using a convenience schema](../strategies/convenience.md) describes how.
- **For many sources**, where the destination is a complicated standard. The schema is a simplified version of that
  standard, and every source is transformed to it first. [Tutorial 5](../tutorials/tutorial5.md) demonstrates this.

| | Minimum transformable schema | Convenience schema | Destination schema |
|---|---|---|---|
| Comes from | The source: you derive it | You: you design it for the task | You, or whoever sets the standard |
| Requires | Nothing | As little as possible | Everything your data must conform to |

## Metadata

Data about data are called **metadata**. The term is ambiguous, as it is used for two fundamentally different concepts.
You need both:

- **Structural metadata** describe the fields: their names, types, and constraints. They permit data to be applied,
  interpreted, analysed, restructured, and joined to other data. A schema is structural metadata.
- **Descriptive metadata** describe the whole: its title, author, subject, and publisher. They permit data to be found.
  A [citation](../workflow/share.md#cite-the-source-and-your-work) is descriptive metadata.

Each helps with understanding the *aboutness* of what is otherwise a nebulous table of obscure values. An agreed
structure for that *aboutness* permits unrelated software systems to find and use each other's data, which is what
[interoperability](interoperability.md) means.

There are also published lists that define terms, and how they relate to each other: taxonomies and ontologies. Use one
as a [term list](../workflow/destination-schema.md#define-the-terms), and your categories mean what its publisher says
they mean, to everyone.

!!! info "Standards"
    **whyqd**'s schemas are based on [Table Schema](https://datapackage.org/standard/table-schema/), and saved as JSON
    files that follow a published [JSON Schema](../ns/index.md#files).
