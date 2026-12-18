---
title: Interoperability and FAIR data
summary: Why source data must be transformed before you can reuse them, what that costs, and what whyqd does for each of the FAIR principles.
authors:
  - Gavin Chait
tags: concepts, interoperability, FAIR, reuse, metadata
---
# Interoperability and FAIR data

Most data you work with were collected by someone else, for a purpose that is not yours. A council lists its ratepayers
so that it can bill them. You want to know which shops are empty. The same spreadsheet can serve both, but only once it
conforms to a structure that your software, and your question, can use.

**Interoperability** is what makes that possible: data from different sources can be combined, because they share a
structure and agree on what their terms mean.

It seldom comes ready made. [Scattered sources](source-data.md) have no agreed schema, and every organisation has its
own names for the same things. So before you can reuse data, you must transform them, and the more sources you have, the
more it matters that you can do it again.

## Every transformation is a tradeoff

Data prepared for one use do not necessarily map elegantly to another. A source may have more detail than you need, or
less. It may divide the world into categories that do not quite match yours. Somebody has to decide what becomes what,
and something is usually lost.

That is not a failure. It is the work. What matters is that each decision is yours, that it is written down, and that
anyone who uses the result can see it. **whyqd** does not make these decisions for you. It gives you a precise language
to write them in.

## FAIR data

The [FAIR principles](https://doi.org/10.1038/sdata.2016.18) describe data that others can reuse: they are **findable**,
**accessible**, **interoperable**, and **reusable**. They apply to metadata as much as to data, and to machines as much
as to people.

This is what **whyqd** does for each, and what it leaves to you:

| Principle | **whyqd** | You |
|---|---|---|
| **Findable** | Saves every definition as [JSON-LD](https://json-ld.org/), in a published [vocabulary](../ns/index.md), so that software that has never met **whyqd** can read what a field or an action means | Publish your data and definitions somewhere, with a persistent identifier |
| **Accessible** | Saves in open formats. A definition is a text file that needs no special software to read | Decide who may have the data, and how they ask |
| **Interoperable** | Is built for this. Your data conform to a schema you can share, use terms from published [term lists](../workflow/destination-schema.md#define-the-terms), and reference the version of each | Choose a schema and terms that others use, if there are any |
| **Reusable** | Records how the data were produced, from which source, and by what, in the [PROV-O](https://www.w3.org/TR/prov-o/) standard | State a licence, and cite your source and your work |

### Helping people find your data

A search engine finds a dataset by reading the web page that describes it. Google's
[Dataset Search](https://developers.google.com/search/docs/appearance/structured-data/dataset), for example, looks for a
description in the page itself, in the schema.org vocabulary. So wherever you publish, put these on the page:

- the name of the dataset, and a description of it, which your destination schema already has;
- who created it, and its licence, which your [citation](../workflow/share.md#cite-the-source-and-your-work) already has;
- a link to each file, the transform among them.

We would like crosswalks to be as easy to find as data, so that nobody has to write one that somebody else has already
written. No search engine lists them today. That will take a community that publishes them, and **whyqd** saves them in a
form that is ready for it.

## Next

[Source data](source-data.md) describes what usually arrives, and why.
