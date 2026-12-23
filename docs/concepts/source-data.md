---
title: Source data
summary: Why most source data are designed for people to read, what makes data machine-readable, and why you never change the original.
authors:
  - Gavin Chait
tags: concepts, source data, machine-readable, curation, spreadsheets
---
# Source data

Data professionals must work with data as they are, not as we would wish them to be.

Spreadsheets are the most common form of data storage and exchange, in the public and private sectors. For most people,
Excel is both database and dashboard. That means that source data are designed, foremost, for presentation, or for one
use, and not for reuse.

## Human-readable and machine-readable

This table is easy for a person to read:

![A typical "human-readable" structured table of data](../images/undp-hdi-2007-8-demographic-trends.jpg)

You can see that the years belong to the heading above them, that the countries are grouped, and that the small text at
the bottom is a note. None of that is in the data. It is in the **layout**: in merged cells, blank rows, and the size of
the text. Software that opens the file sees a grid of cells, and no reason to treat one differently from another.

This one has less for the eye, and more for the machine:

![A CSV-structured table of data](../images/synthetic-patient-data.jpg)

There is one header row, each column is one kind of thing, and each row is one record. Everything you need to know is in
a cell. Files arranged like this can be joined on a column they share, as a set of coordinates can connect several files
about the same places.

Data are **machine-readable** if:

- they are in an open format, such as CSV, that anyone can read without buying software;
- their meaning is in the data, and not in the layout, so that software can sort, filter, and add them up;
- the same thing is always written in the same way, whether it is a date, a code, a name, or a number;
- each field, and each value that is not obvious, is described somewhere;
- they use standard identifiers and names, where there are any.

Data.gov has a useful
[primer on machine readability](https://www.data.gov/developers/blog/primer-machine-readability-online-documents-and-data).

Proprietary formats are legitimate, as many professionals use the software that needs them. But if you publish in one,
publish in an open format too.

## What you will meet

Source data can have any of:

- Merged headers spanning multiple columns and rows
- Random empty rows and columns
- Categorical terms defined as spacers inside data rows, instead of as fields
- Joined values containing both quantitative and qualitative data, such as a term and a date
- Non-numeric data in numeric fields, such as the multiple ways of showing "missing" values

They also change. People leave, and the knowledge of how a file was prepared leaves with them. The next release has a
new column, or the same column with a new name, and nobody says so.

Instead of fighting to get people, who have other concerns and responsibilities, to adopt some ideal schema, you'll need
to study your source, and try to identify all the challenges in your way.

## Never change the source

!!! danger "Ethics"
    Never perform destructive changes to source data.

The temptation is to dive straight in, and start restructuring the spreadsheet by hand until it looks right. A
**destructive change** is one which is undocumented, and therefore unreproducible by others. Once you have made one,
nobody can tell what the publisher wrote from what you did, and that includes you, next year.

It is also wasted effort. When the next file arrives, you will have to do it all again.

With **whyqd**, you never edit the source. You describe it, with a [data source](../workflow/import.md) and a
[schema](schemas.md), and every change is an action in a [crosswalk](crosswalks.md) that anyone can read, and repeat.

!!! info "Further learning"
    - [Data Wrangling and Validation](https://github.com/whythawk/data-wrangling-and-validation) is an introductory
      course in the habits that make spreadsheets unusable, and how to recover data from them. It assumes zero knowledge.
    - [Data as a Science](https://data-as-a-science.com) goes on to teach data science itself.
    - The [Data as a Science Leadership Bootcamps](https://leadership-bootcamps.data-as-a-science.com), at UCL, teach
      how to assess evidence from data and AI: interrogate real research, replicate published studies, and brief
      decision-makers under pressure. You can join one.
