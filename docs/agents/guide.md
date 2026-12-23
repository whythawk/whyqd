---
title: The agent guide
summary: The guide that an agent reads before it uses whyqd, as whyqd prints it, for you to read as well.
authors:
  - Gavin Chait
tags: agents, guide, command line, confidentiality
---
# The agent guide

This is what your agent reads when you tell it to run `whyqd guide`. It is written for the agent: *you* is the agent, and
*the wrangler* is you. Read it to know what your agent has been asked to do, and what it has been asked not to.

!!! note "If you are an agent"
    Run `whyqd guide` if you can, as it prints the guide for the version of **whyqd** that is installed. In either case:

    - Work only through definitions. Do not write code of your own to transform the data, and do not edit the source or
      the output.
    - Specify a type, a format, or what a term means only from what the wrangler told you. Do not guess: ask.
    - Save the reason for each judgement with the action it explains, and not only in the conversation.
    - Validate the crosswalk before you run it, and the transform after.

--8<-- "whyqd/guide/wrangling-data/SKILL.md:8:"
