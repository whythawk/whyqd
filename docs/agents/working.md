---
title: How to work with an agent
summary: What to tell an agent, when to stop and read what it wrote, how to correct it, and what not to trust it with.
authors:
  - Gavin Chait
tags: agents, conversation, confidentiality, notes, crosswalks
---
# How to work with an agent

Working with agents is conversational, not programmatic or structured. Data wrangling is complex, and neither you nor
the agent is likely to know everything about the task at the start. You will remember something halfway through, or find
that your working assumptions need to flex.

**whyqd** makes that process of discovery safer. Each definition is saved, can be read, and is changed on its own. You
can stop, change your mind, and continue from where you were.

## Begin with the guide

You need an agent that can run commands on your computer, and the [`whyqd` command](../installation.md#the-command-line).
**whyqd** prints a guide for that agent, describing how to use it, and asks it not to open your data. Begin every
conversation with this:

> Use the whyqd command line. Read `whyqd guide` first, before you open any file.

The order matters. An agent that opens a file and reads the guide at the same time finds out too late that it should not
have.

## Say what you know

Have the source data open in your own spreadsheet application. Tell the agent what the project is for, what you need at
the end, and what you see:

> I'm building a history of urban populations, and world_bank.xlsx is the first source for it. I need a row for each
> country in each year. The first row looks like a title, and the headings are on row 4.

You do not need to know the setting, or the name of the action. Finding those is the agent's job. Your domain is what the
agent cannot know without guessing:

- what each column means, if its name does not say,
- how the publisher writes dates, numbers, and gaps, and how you know,
- what each term means in your domain, and which of your categories it maps to,
- what must never be empty or what must conform to a particular type of form, and what may vary.

Say when you are not sure. "I don't know what Mandatory means" is a useful thing to tell an agent, as the alternative is
that it decides for you.

## Stop and read

Ask the agent to stop after each step, and show you what **whyqd** printed, and not only its *own* description. An agent
works at the command line. What it shows you should look like the **Command line** tab in this documentation for that
step:

| Stop when it has | Read | And ask yourself |
|---|---|---|
| [Imported the source data](../workflow/import.md) | The row of the header, and the number of rows and columns | Are they the ones in your spreadsheet? |
| [Derived the source schema](../workflow/source-schema.md) | Each field with a type or a policy | Did you tell it that, or did it decide? |
| [Defined the destination schema](../workflow/destination-schema.md) | Each field's name, type, and description | Would a colleague understand it? |
| [Mapped your terms](../workflow/correspondence.md) | Every mapping | Is that what the term means? |
| [Written the crosswalk](../workflow/crosswalk.md), before it runs | Every action, [as a sentence](index.md#read-the-crosswalk) | Is that what you meant? |
| [Transformed the data](../workflow/transform.md) | The rows filled in each field, and every warning | Is that how many you expected? |

You can ask it to go ahead without stopping, and for a source you have transformed before, you may want to. Read the
crosswalk anyway.

## Expect to be wrong

In one of our own tests, the agent was told that the headings were on row 3, and that every country has a figure for
every year. Neither is true.

It opened the file at row 3, and found 64 columns without names. It reported that, suggested row 4, and stopped. Then it
did as it was told, and specified that every field is required. **whyqd** refused to write the output:

```text
`population`: 549 cells, first at row 5 (constraint-required)
```

The agent reported the 549 empty cells, and asked whether to permit them, or to investigate first. That is what you want
from it. An agent that is trying to be helpful could as easily have filled them with zeros, or left the rows out, and
told you that it was done.

When something is wrong:

- **Describe what you see, and not how to correct it.** "Half of these dates are in the future" gives the agent
  something to work out.
- **Ask for its evidence** when it proposes a cause. A good one explains everything you saw.
- **Ask what it changed**, whenever an error disappears.
- **Change the definition, not the output.** A correction made to the output is lost the next time you run the transform.

## When and where not to trust it

!!! warning "An agent may open your data anyway"
    The guide asks an agent not to open your data unless you agree. That makes it less likely, and prevents nothing.

    We tested this with one small commercial model. Without the guide, it opened the data in 71 runs of 71. With the
    guide, and some improvements to **whyqd**'s own help, it did so in 3 of 83. Yours may do better, or worse, and may
    not do the same thing twice.

    This is *non-determinism* at scale: rare events are common, even where any one of them may never be repeated.

Whatever an agent opens is sent to the provider of its model. You pay for it, and it fills the context the agent needs to
remember the rest of your conversation. If data must not leave your computer, or your organisation, save them where the
agent cannot open them. Asking it not to look is not enough.

This is true even of local agents which sometimes "dial home" when struggling with some challenges.

A saved source schema may contain the terms from a column, and so may a crosswalk. If those are confidential, so are the
definitions.

There are four other things to do for yourself:

- **Decide what a term means.** An agent will suggest a mapping before you ask, and it may well be right. It is still a
  judgement about your domain.
- **Confirm a citation.** An agent can invent a convincing one. Open every link.
- **Confirm that the output is valid.** Ask the agent to run `whyqd transform validate`, or run it yourself. Anyone can,
  and must get the same answer.
- **Review the transformed output.** **whyqd** is deterministic, but that does not mean that there are no weird data in
  your source. Do a sanity check before releasing your transforms to others.

If you have a responsibility to protect your data, and you cannot secure your source or transformational logic from an
agent sending that data out of your secure environment, do not use one.

## Save what matters

Agents differ in how they document earlier conversations, and in where. Some remember nothing. Others save notes of
their own, where you may not see them, and recall something you have subsequently revised. An agent's memory is not a record.
Save what matters in the project's folder, where you, and anyone who works with you, can read it too:

- **What you decided** is in the definitions. Ask the agent to save the reason for an action with it, and to describe
  each field of your destination schema in your own terms.
- **What the definitions do not contain** goes in a text file beside them, such as `notes.md`: what the project is for,
  where each source came from, what was odd about it, what you tried that did not work, and what is still to do.

Ask the agent to update the notes before you stop, and read them yourself. Then begin the next conversation with them,
with the same agent or another:

> Use the whyqd command line. Read `whyqd guide` first, and then notes.md, before you open any other file. Tell me
> where we are.

## Lighten your load

As you work with **whyqd** you will also accumulate crosswalks, term correspondences, and other solutions, along with
reference material and research. These may permit you to save considerable time if available to the agent in an
accessible form.

Notes are about one project. Much of what you tell an agent is true of all of them: what the terms of your domain mean,
which publishers write their dates in which way, the standards you conform to, and what you decided the last time that
somebody used *Mandatory*. It is tedious to explain that again at the start of every conversation, and you will leave
something out. You have good days and bad days, deadlines, boredom, and moments of clarity.

Write it down once, as reference material that the agent reads when it needs the context. Give each subject its own
document, say where you learned it, and link it to the others it depends on. An agent that can look up what you mean
works in the terms of your domain, asks better questions, and notices when a source contradicts what you already know.
That is when it becomes meaningfully helpful, and not only a means of interacting with software and data.

It takes time and care, and you must keep it up to date, as an agent will believe a document that is wrong. It is also
useful to every person who works with you.

How to do this is beyond the scope of these pages, and there are many approaches. The
[Zettelkasten method](https://zettelkasten.de/introduction/) is about small notes, each on one idea, and the links between
them. [Diátaxis](https://diataxis.fr/) is about what different kinds of documentation are for. Start with whatever you
find yourself explaining in ever-repeating frustration.

## Choose a capable model

An agent must follow what you said, and work out how to use **whyqd**, at the same time. The larger commercial models do
this well. A model small enough to run on your own computer would keep your data there, but the one we tried, Qwen 3.5
with 9 billion parameters, completed none of five attempts at [a tutorial](../tutorials/tutorial2.md) in December 2026.

Data transformation logic is complex. Our assessment is that a local model capable of driving **whyqd** on your computer
needs a graphics processor with about 96 GB of memory. That is out of reach of most people, and – unless you need to
operate at enormous and continuous scale – it is considerably cheaper to pay a provider for what you need.

Models change quickly. Try what you have on data you know the answer to.
