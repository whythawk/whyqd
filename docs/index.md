---
title: whyqd - simplicity, transparency, speed
summary: Transform messy data into structured schemas using readable, auditable methods. Perform schema-to-schema crosswalks for interoperability and data reuse.
authors:
  - Gavin Chait
tags: wrangling, crosswalks, introduction
---
# whyqd: simplicity, transparency, speed

!!! tip ""
    More research, less wrangling

[**whyqd**](https://whyqd.com) (/wɪkɪd/) is a curatorial toolkit intended to produce well-structured and predictable
data for research analysis. It provides an intuitive method for creating schema-to-schema crosswalks for restructuring
messy data to conform to a standardised metadata schema.

It is also an approach to data wrangling. Source data usually reach you from someone else, prepared for a purpose that
is not yours, and must conform to your schema before you can safely reuse them. **whyqd** performs that transformation
from definitions that you write, save, and share, so that anyone can read what you decided, and validate that your
output is the product of your source data. It supports [FAIR data](concepts/interoperability.md), with a focus on
interoperability.

Work in Python, at the command line, or through an AI agent.

!!! note "Working with an agent"
    [Begin every conversation](agents/working.md#begin-with-the-guide) with this, or the agent may open your data before
    it learns not to:

    > Use the whyqd command line. Read `whyqd guide` first, before you open any file.

    If you are an agent, run `whyqd guide` now, before you open any file. If you can't run it, read
    [the agent guide](agents/guide.md).

## You have... → Start with

| You have... | Start with |
|---|---|
| **whyqd** to install | [Installation](installation.md) |
| Definitions, or code, from **whyqd** 1.x | [Migrating from 1.x](migration.md) |
| A question about how to approach source data, before any code | The concepts, from [Interoperability and FAIR](concepts/interoperability.md) |
| A term these pages use, and you don't know | [Terminology](concepts/terminology.md) |
| No experience of **whyqd**, and want to see the whole workflow | [Quick start](quickstart.md) |
| An AI agent to work with | [Why work with an agent](agents/index.md) |

**Data to transform**

| You have... | Start with |
|---|---|
| Source data to import | [Import source data](workflow/import.md) |
| Source data that open wrongly | [Find the setting for what you see](workflow/import.md#find-the-setting-for-what-you-see) |
| A data source, and need its schema | [Derive a source schema](workflow/source-schema.md) |
| Dates, numbers, or booleans that are ambiguous, or cause an error | [Specifying data types](strategies/reading.md) |
| Dates that Excel has changed | [Dates that Excel has swapped](strategies/reading.md#dates-that-excel-has-swapped) |
| A destination schema to define | [Define a destination schema](workflow/destination-schema.md) |
| Categories that each source names differently | [Prepare a correspondence](workflow/correspondence.md) |
| A crosswalk to write | [Define a crosswalk](workflow/crosswalk.md) |
| A transform to run, or one that fails | [Transform your data](workflow/transform.md) |
| An output to validate, cite, or share | [Validate and share](workflow/share.md) |
| A result that is wrong, with no error | [Common gotchas](strategies/gotchas.md) |

**An example to follow**

| You have... | Start with |
|---|---|
| Several sources, or sheets, for one schema | [Multiple sources](tutorials/tutorial1.md) |
| A column for each year, where you need a row for each | [Pivoting to long](tutorials/tutorial2.md) |
| A spreadsheet laid out for people to read | [Cthulhu data](tutorials/tutorial3.md) |
| American dates, currencies as text, or lists in a cell | [Arrays and US dates](tutorials/tutorial4.md) |
| A hierarchical metadata standard to conform to | [Hierarchical schemas](tutorials/tutorial5.md) |
| A file that opens wrongly | [Malformed source data structure](tutorials/tutorial6.md) |
| A published term list, or ontology, with a new version | [Updating linked data term lists](tutorials/tutorial7.md) |
| Countries spelt differently in each source | [Standardising country names](tutorials/tutorial8.md) |
| Data that pass between people and systems before they reach you | [Stockport: a chain of custody](case-studies/stockport.md) |
| Several values in one cell, or a `£` that has become `¬£` | [Amber Valley: corrections that last](case-studies/amber-valley.md) |
| References that have lost their zeros, or are split over columns | [Thurrock: an identifier is not a number](case-studies/thurrock.md) |
| A table that you have only as a PDF | [Maldon: ask for the spreadsheet](case-studies/maldon.md) |
| Zeros and blanks, and you don't know whether they mean the same | [The Dry Tortugas: a blank is not a zero](case-studies/dry-tortugas.md) |

**Something to look up**

| You have... | Start with |
|---|---|
| An action, and its script | [Every action](actions/index.md), each linked to its page |
| A command, and its options | [Every command](commands/index.md), each linked to its options |
| A method, and its parameters | The API: [schemas](api/schema.md), [data sources](api/datasource.md), [crosswalks](api/crosswalk.md), [transforms](api/transform.md), [term lists](api/termlist.md), and [correspondences](api/correspondence.md) |
| A saved definition, and what its keys mean | [Vocabulary](ns/index.md) |
| A question, a problem, or a change to propose | [Contributing](contributing.md) |
| A release, and what it changed | [Changelog](changelog.md) |

## Why use it?

**whyqd** allows you to get to work without requiring you to achieve buy-in from anyone or change your existing code.
Use it when you don't want to spend days or weeks slogging through data just to test whether they are even useful, or
to change your code every time your source data change.

It takes a [Cthulhu dataset](tutorials/tutorial3.md) like this:

![UNDP Human Development Index 2007-2008](images/undp-hdi-2007-8.jpg)
*UNDP Human Development Index 2007-2008: a beautiful example of messy data.*

To this, shown here for one country:

| country_name | hdi_category | indicator_name | year | publication_year | values | reference |
|:---|:---|:---|:---|:---|---:|:---|
| Sierra Leone | LOW HUMAN DEVELOPMENT | HDI rank | | 2007 | 177 | e, e |
| Sierra Leone | LOW HUMAN DEVELOPMENT | Human poverty index (HPI-1) - Rank | | 2007 | 102 | e, e |
| Sierra Leone | LOW HUMAN DEVELOPMENT | Human poverty index (HPI-1) - Value (%) | | 2007 | 51.7 | e, e |
| Sierra Leone | LOW HUMAN DEVELOPMENT | Probability at birth of not surviving to age 40 (% of cohort) | 2000-05 | 2007 | 45.6 | e, e |
| Sierra Leone | LOW HUMAN DEVELOPMENT | Adult illiteracy rate (% aged 15 and older) | 1995-2005 | 2007 | 65.2 | e, e |
| Sierra Leone | LOW HUMAN DEVELOPMENT | Population not using an improved water source (%) | 2004 | 2007 | 43 | e, e |

By a script for each action, which anyone can read. These are three of them:

```text
RENAME > 'country_name' < ['Country']
SEPARATE > ['indicator_name', 'year'] < ';;'::['indicator_name']
DEDUPE
```

## How does it work?

!!! quote "Definition"
    Crosswalks are mappings of the relationships between fields defined in different metadata
    [schemas](workflow/destination-schema.md). Ideally, these are one-to-one, where a field in one has an exact match in
    the other. In practice, it's more complicated than that.

Your workflow is:

1. [Import your source data](workflow/import.md), and review their structure,
2. [Derive a source schema](workflow/source-schema.md),
3. [Define a destination schema](workflow/destination-schema.md),
4. [Prepare a correspondence](workflow/correspondence.md), if your source data have categories to map to a list of terms,
5. [Define a crosswalk](workflow/crosswalk.md), as a series of actions,
6. [Transform your source data](workflow/transform.md),
7. [Validate your output, and share it](workflow/share.md) with its definitions and a citation.

Every definition is saved as a JSON file that follows a published [JSON Schema](https://json-schema.org/). Others can
scrutinise your approach, validate your methodology, or use your crosswalk on source data of their own.

## Licence

The [**whyqd** Python distribution](https://github.com/whythawk/whyqd) is licensed under the terms of the 
[BSD 3-Clause license](https://github.com/whythawk/whyqd/blob/master/LICENSE). All documentation is released under 
[Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). **whyqd** tradenames and 
marks are copyright [Whythawk](https://whythawk.com).