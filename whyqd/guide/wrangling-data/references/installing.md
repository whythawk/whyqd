# Installing the guide

You do not need to install the guide. How an agent reads it depends on the agent.

## Any agent that can run commands

Tell it to read the guide before it does anything else:

> Use the whyqd command line. Read `whyqd guide` first, before you open any file.

Include the second half. An agent may otherwise open your data in the same command that prints the guide, before it has read that it should not.

The guide and each of its topics print on demand.

## An agent that reads Agent Skills

The guide is a skill in the [Agent Skills](https://agentskills.io) format: a folder, `wrangling-data`, containing `SKILL.md` and `references/`. Link or copy it to your agent's skills folder, which its documentation specifies, and the agent finds it without being told. `whyqd guide --path` prints the folder's location.

A link always leads to the installed version:

```
ln -s "$(whyqd guide --path)" SKILLS_FOLDER/wrangling-data
```

A copy does not, so copy it again after you upgrade whyqd:

```
cp -r "$(whyqd guide --path)" SKILLS_FOLDER/
```

Keep the folder's name: the format requires it to match the guide's `name`.

## Any other agent

Add one line to the instructions your agent reads for the project:

> To restructure a table or a spreadsheet, read `whyqd guide` first, before you open any file.

## What the guide cannot prevent

The guide tells an agent not to open your data. It cannot prevent it: an agent does not act in the same way every time, and one that can run commands can open any file that you can. If data must not be sent to a model's provider, save them where the agent cannot open them.

## Storing term lists

If your schemas reference term lists, set the environment variable `WHYQD_STORE` to a folder before you start the agent. It can then store each term list once, and every command finds it there.
