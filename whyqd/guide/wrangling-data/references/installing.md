# Installing the guide

The guide needs no installing. Which way suits depends on the agent.

## Any agent that can run commands

Tell it to start with the guide:

> Use the whyqd command line, and start with `whyqd guide`.

The guide and each of its topics print on demand.

## An agent that reads Agent Skills

The guide is a skill in the [Agent Skills](https://agentskills.io) format: a folder, `wrangling-data`, holding `SKILL.md` and `references/`. Put it in your agent's skills folder, which its documentation names, and the agent finds it on its own. `whyqd guide --path` prints where whyqd keeps it.

A link follows whyqd's upgrades:

```
ln -s "$(whyqd guide --path)" SKILLS_FOLDER/wrangling-data
```

A copy does not, so copy again after upgrading:

```
cp -r "$(whyqd guide --path)" SKILLS_FOLDER/
```

Keep the folder's name: the format requires it to match the guide's `name`.

## Any other agent

Add one line to the instructions your agent reads for the project:

> To restructure a table or a spreadsheet, start with `whyqd guide`.

## What the guide cannot promise

The guide tells an agent not to open your data. It cannot prevent it: an agent does not do the same thing every time, and one that can run commands can open any file you can. Keep data that must not reach a model's provider where the agent cannot read it.

## Keeping term lists

Where your schemas reference term lists, set the environment variable `WHYQD_STORE` to a folder before you start the agent. It can then store each list once, and every command finds it there.
