---
title: Why work with an agent
summary: An agent interprets what you ask in your own words, and whyqd makes what it understood short enough to read and check.
authors:
  - Gavin Chait
tags: agents, crosswalks, audit, domain experts, ambiguity
---
# Why work with an agent

You may know everything about business rates, or diatoms, or literacy surveys, but have never written a line of code.
Data wrangling is a formal research domain of its own, and not a matter of moving things around in a spreadsheet. Until
recently, you had to learn to code, or find somebody who could, and explain your data to them.

An AI agent is another method: a language model that can run commands, and use **whyqd** for you. You describe your data,
and what you need, in the terms of your own domain. The agent reduces that to the definitions that **whyqd** requires.

An agent is a **non-deterministic natural language interpreter**. Say the same thing twice, or to two different
agents, and you may not get the same crosswalk. What it writes is probabilistically correct, not absolutely correct.
That would be a poor way to transform data, if the agent were what transformed them.

## Where the uncertainty stops

An agent interpreting your requirements into **whyqd** does not transform your data directly. It writes definitions, and
**whyqd** performs them:

| | Who does it | The same every time? |
|---|---|---|
| Describe the data, and what you need | You | |
| Write the schemas and the crosswalk | The agent, from what you said | No |
| Read the crosswalk, and confirm that it is what you meant | You | |
| Transform the data | **whyqd**, from the crosswalk | Yes |

The same definitions and the same source always produce the same output. The uncertainty is all in one place, between
what you said and what the agent wrote, and what it wrote is a document that you can read.

## Read the crosswalk

These are all the actions for the council's list in the [quick start](../quickstart.md). Ask the agent to run
`whyqd crosswalk show`, and to show you what it prints:

```text
0  RENAME > 'ba_ref' < ['Property Ref']
1  CATEGORISE > 'relief'::'small_business' < 'Relief Type'::['Small Business Relief']
2  CATEGORISE > 'relief'::'retail' < 'Relief Type'::['Retail Discount']  # Their name for the retail, hospitality, and leisure relief
3  RENAME > 'relief_start' < ['Start Date']
4  RENAME > 'rateable_value' < ['RV']
```

Read each line as a sentence: *perform this action, to create this destination field, from these source fields*. Line 2
says that where this council writes *Retail Discount*, your data will say `retail`. The text after the `#` is the reason,
in the words you gave the agent, and it is saved with the action.

You do not need to know how to write that line to know whether it is true.

!!! warning "Nobody else can do this for you"
    Suppose the agent had written `'relief'::'small_business'` on line 2. The crosswalk is valid. The transform runs, and
    `whyqd transform validate` confirms that the output came from the source. The number of rows is right, and so is the
    number with a relief. One property now has the wrong one.

    **whyqd** can prove that an output follows from its crosswalk. It [cannot know](../concepts/probity.md#what-valid-means)
    whether the crosswalk is the one you intended. A crosswalk that nobody reads is no safer than a script that nobody
    reads.

## Your words are the record

The definitions are written in **whyqd**'s terms, but you can add additional context. Ask the agent to save:

- a title and description for each field of your destination schema, as you would explain it to a colleague,
- the terms your domain uses, as the field's categories,
- the reason for any action that somebody might question.

A year from now, these are what tell you, or whoever wants to review or reuse these data or crosswalks, why it was done.

## Where agents go wrong

People make assumptions, and so do agents. The difference is that people believe a computer.

When did a relief that starts on `01/02/2024` start? In Cape Town, on 1 February. In New York, on 2 January. An agent
that writes its own code has to choose one, or use a library that chooses for it. The easiest assumption it can make is
to probe the computer it's on for locale settings. Which is how a data source shared with a colleague in another country
rapidly accumulates varying date or number types. The file itself presents columns of tidy dates and numbers, all of
them possible, and nothing to tell you that a choice was made.

**whyqd** does not choose. If nobody had said how a publisher writes its dates and numbers, this is what the agent would
be told, in place of an output:

```text
Error: `council.csv` does not conform to `reliefs`: 3 errors in 2 fields. Correct each error in the report, and run the transform again. [whyqd:transform-failed]
  `relief_start`: 2 cells, first at line 3 (two-readings)
  `rateable_value`: 4 cells, first at line 2 (undeclared-character: `,`)
```

[`two-readings`](../codes/types.md#two-readings) means that those dates could be read in two ways. The agent can now ask
you which is right. It may instead decide for itself, and specify `dd/MM/yyyy` because the file looks British. It may
even be correct. When it reports that it has resolved an error, ask how it knew. What it specified is in the source
schema, which `whyqd schema show` prints, and you can read that too.

The same is true of any term that nobody defined. If you did not say what *Retail Discount* means, and the agent did not
ask, then it made an assumption. The crosswalk is where you will find and review it.
