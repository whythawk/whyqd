---
title: Data curation and management
summary: The judgements that turn scattered source data into data you can trust and reuse, in the order you will need to make them.
authors:
  - Gavin Chait
tags: strategies, curation, wrangling, crosswalks, schema, metadata, ethics
---
# Data curation and management

!!! quote "Definition"
    Data curation includes all the processes and techniques needed for ethical and reproducible data creation,
    management, transformation, and presentation for reuse.

The role of a data scientist is to support a research team in producing an answer to a research question that is robust,
stands up to scrutiny, and is supported by ethical measurement data acquired during a study process.

Ensuring we know what we know would seem to be the simplest of our data curation responsibilities. It seldom is. Data
arrive in whatever form suited the person who prepared them. You restructure them, and correct them, and combine them
with others, and a year later somebody asks how you got that number.

**whyqd** (/wɪkɪd/) is a curatorial toolkit, intended to produce well-structured and predictable data for research
analysis. It is **not** an analytical tool. It does as little as possible to your data, preserves everything it can, and
records what it does. The judgements are yours, and they are what these pages are about.

This page goes through them in the order that you will meet them. Each section gives the strategy, and links to a page
that shows how to apply it.

## Transform schemas, not data

!!! tip "Strategy"
    Transformations are performed on schemas, not source data.

    Explicit is better than implicit. Don't leave transformation steps out.

It is tempting to open a spreadsheet and start tidying. Every change you make that way is made once, to one file, and
nobody can review it.

Instead, describe the source with one [schema](../concepts/schemas.md), describe what you need with another, and write a
[crosswalk](../concepts/crosswalks.md) between them. Ultimately, data are transformed, but the objective is that any
data that conform to the source schema can be restructured by the same crosswalk.

There are two ways to approach it.

**Schema-to-schema** is the more abstract, as source data are not involved until the last step:

1. Define, or import, a source schema, with fields that describe the columns in the source data.
2. Define, or import, a destination schema.
3. Write a crosswalk from one to the other.
4. Validate the crosswalk, and save it for future use.
5. Apply it to source data.

**Data-to-schema-to-schema** begins with a file, and no schema that fits it:

1. Import the source data.
2. Derive a [minimum transformable schema](../concepts/schemas.md#the-minimum-transformable-schema) from them.
3. Define a destination schema, or import the one you use for every source.
4. Write a crosswalk from one to the other, and validate it.
5. Apply it to the source data.

There is a temptation to explore the data as you go, but that risks biased or destructive data strategies. Focus on
definitions and transformation.

If you have many sources, with different fields, and perhaps different but overlapping years, the approach is the same.
Define **one** destination schema, and derive a source schema and write a crosswalk for each source. Every output then
conforms to the same schema, and you can merge them into a single analytical database.

The [workflow](../workflow/import.md) describes each of these steps.

## Know what your source can support

Data can be made less detailed, and never more. If a study recorded its patients' ages in groups of twenty years, no
transformation will give you groups of ten. Compare what your destination asks for with what your source has, before you
write anything, and change the question if you must.

Detail is also a risk. A date of birth, a postcode, and a diagnosis may each be harmless, and together identify
somebody. Combining datasets is exactly what a shared schema is for, so the risk is yours to consider, even if every
publisher considered theirs.

!!! danger "Ethics"
    Schema transformations are not a cavalier solution to source data requirements. A study protocol must take
    cognisance of source resolution, and adjust study protocols, and study data schemas, to ensure accord.

[Data resolution and ethics](resolution.md) describes what to do when the detail is missing, and when there is too much.

## Say what each value is

Everything in a source is text until you decide otherwise. `04/01/2024` is two different dates. `0000130842` is a
reference, and a number only by accident. `1,234` is a thousand and something, or one and a bit, depending on where its
publisher lives.

Decide each of these on purpose, and record it in the schema. **whyqd** works to make each value fit the type you
specify, tells you what it did, and stops if it would have to guess.

Some values are not going to fit, and should not. `..` says that nobody knows. `<2` says that the number was too small to
measure, or too small to publish safely. Replacing either with a number makes the column valid, and makes the data
wrong.

[Specifying data types](reading.md) describes how text becomes numbers and dates, and what can go wrong.
[Source data gaps, ranges, and inconsistency](gaps.md) describes how to preserve what will not.

## Choose a structure, and get there in stages

Curation is about recognising contextual requirements, and looking at your source data *as they are*. People find it
easier to read data as they read text, across the page, so when there are new data they add a new column. A database
grows down the page, and adding a row to it is far easier than adding a field. Most source data are arranged for the
first, and most destinations need the second.

Choose how your destination is arranged deliberately, as everything you collect afterwards must fit it. Then look at how
far your source is from it. If it is wide, and full of headings and notes as well, do not try to fix everything at once.
Transform it into a tidy form of the structure it has already, and from there into the structure you want.

[Arranging data as long or wide](long-or-wide.md) describes the choice, and
[Sequences of interim transformations](interim.md) describes how to divide the work.

## Tidy without losing anything

A source has rows that are not data, such as titles, notes, and totals, and these must go. It also has rows that you do
not happen to need, and these are somebody's data. Remove the first, and leave the second for whoever uses your output.
They will have a question that you did not think of.

[Tidying and preserving data](tidying.md) describes how to tell one from the other.

## Use what you learned again

Adding metadata to existing data can be a labour-intensive and expensive process. It may become a barrier to
implementing a comprehensive data management system, and people stop doing it. This presents the greatest risk for data
consistency. Every change of format, and even copying a file from one system to another, introduces the potential for
corruption, and for data to be released before they are ready.

So do the work once, and save it where it can be used again. A schema, a crosswalk, and a correspondence are all
metadata that you have already paid for. The next file from the same publisher should need only the decisions you have
not made yet.

[Reusing crosswalks and correspondences](reuse.md) describes how, and how to find what is new.

## Let anyone check it

Researchers may disagree on conclusions derived from analytical results. What they should not have cause for
disagreement on is the probity of the underlying data used to produce those analytical results.

If you have followed these strategies, you have nothing more to do. The source is identified, every change is an action
that anyone can read, and the whole can be repeated to confirm that it produces the same data.

[Data probity](../concepts/probity.md) describes what that confirms, and what it does not.
[Validate and share](../workflow/share.md) describes how.

!!! info "Further learning"
    I have written two courses, based on Jupyter Notebooks, which go far deeper into data curation and data science:

    - [Data Wrangling and Validation](https://github.com/whythawk/data-wrangling-and-validation) is an introductory
      course, and starts with a basic introduction to Python. It assumes zero knowledge.
    - [Data as a Science](https://data-as-a-science.com) teaches data science through peer review of clinical trials, and
      the development of synthetic data.
