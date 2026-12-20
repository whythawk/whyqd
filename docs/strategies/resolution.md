---
title: Data resolution and ethics
summary: Why detail that a source does not have can never be recovered, and why the detail it does have may be a risk to somebody.
authors:
  - Gavin Chait
tags: strategies, schema, resolution, ethics, disclosure, anonymisation
---
# Data resolution and ethics

The first judgement in [data curation](curation.md) is whether a source can answer your question at all, and whether it
should.

A destination schema is what you want. A source is what you have. A crosswalk can rename, restructure, and combine what
a source contains, and it can make data less detailed. It cannot make them more detailed.

So before you write a crosswalk, compare the **resolution** of the two schemas: how finely each describes the same
thing.

## Lost detail is not recovered

A study records its participants by age group:

| Source | Destination |
|---|---|
| 20 to 40 | 20 to 30 |
| 40 to 60 | 30 to 40 |
| 60 to 80 | 40 to 50, and so on |

There is no date of birth, and nothing in the source says which half of its group a person belongs to. The
transformation is not possible, and no software can make it so. Every way of forcing it, such as dividing each group in
two, or choosing its middle, invents data about people.

The same is true of a year where you need a date, a city where you need an address, and a total where you need its
parts.

The other direction is possible, and is a decision. Assigning *20 to 30* and *30 to 40* to *20 to 40* with
[`CATEGORISE`](../actions/categorise.md) loses information on purpose, and the crosswalk records that you did.

!!! tip "Strategy"
    If a source does not have the detail your destination needs, you have three honest choices:

    - **Ask the publisher.** They may have the detail, and have summarised it to publish.
    - **Change the destination**, so that it asks only for what your sources have. If several sources must conform to
      one schema, the least detailed decides.
    - **Leave the field empty**, and describe in the schema what that means. If the field is
      [`required`](../workflow/destination-schema.md#constraints), it cannot be.

## The detail may be a risk

The detail is sometimes missing because somebody removed it to protect people, and that is a good reason not to look
for it elsewhere.

!!! danger "Ethics"
    The best way to reduce ethical risks during a study is not to collect unnecessary subject-specific data. If you
    don't need it to answer a research question, don't collect it in the first place.

The [NIH Clinical Center](https://www.cc.nih.gov/recruit/ethics.html) lists seven principles for guiding the conduct of
ethical research. All of these are important, but some have implications for reusing data, and for combining them.

Singapore's Personal Data Protection Commission describes three
[disclosure risks](https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Other-Guides/Guide-to-Anonymisation_v1-(250118).pdf):

- **Identity disclosure**: working out who a record describes. This may be because it was not sufficiently anonymised,
  or because it can be linked to other data.
- **Attribute disclosure**: working out something about a person, even if you cannot tell which record is theirs.
- **Inference disclosure**: working out something about a person who is not in the data at all, from the statistical
  properties of those who are.

Suppose the anonymised records of a surgeon show that all of his patients under 30 have had a particular procedure. If
you know someone who is 28, and is one of his patients, you now know that they have had it. You did not need to find
their record.

**The risk is not only from one dataset, but from the way in which several can be combined.** That is what a destination
schema is for, so it is a question for you, and not only for each publisher:

- Does each field answer your question, or is it there because the source had it?
- Could two sources that were each safe identify somebody once they are in one table?
- Who will have the output, and what else do they have?

A source field that you do not need, such as a person's name, takes no work to leave out. If no action uses the field,
its values are not in your output.

!!! warning "Your definitions may disclose what your output does not"
    Leaving a field out of your output does not remove it from everything that you share:

    - **The source data** still contain every value of the field. Anyone you give the source to has them all.
    - **A data source**, and so a transform, lists the name of every column, including those you did not use.
    - **A source schema**, and so a crosswalk and a transform, lists every term of a field that you
      [derived categories](../workflow/source-schema.md#derive-the-categories) for. Never derive categories for a
      field that contains names, or anything else that identifies a person.

    Read a transform before you share it.

Anonymising data well is a specialist skill, and needs people who know the subject. **whyqd** does not do it for you.

!!! info "Further learning"
    The last lesson of
    [Data Wrangling and Validation](https://github.com/whythawk/data-wrangling-and-validation) anonymises a synthetic
    medical dataset, and tests whether it worked.
