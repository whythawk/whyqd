---
title: Installation
summary: Install whyqd as a Python library or a command, add the extras your work needs, and change its settings.
authors:
  - Gavin Chait
tags: installation, command line, extras, settings
---
# Installation

**whyqd** (/wɪkɪd/) needs Python 3.12 or later. Install it in a project to use it from Python, or as a tool to run the
`whyqd` command from any folder. Both work on the same saved definitions, so you can start in one and continue in the
other.

## In Python

Add **whyqd** to your project's environment with your favourite package manager:

```bash
pip install whyqd
```

Then import it, in a script, a data importer, or a Jupyter Notebook:

```python
import whyqd as qd
```

**whyqd** returns [Polars](https://pola.rs) dataframes. The `whyqd` command is installed too, but only runs while that
environment is active.

## The command line

Install **whyqd** as a tool, with [uv](https://docs.astral.sh/uv/) or [pipx](https://pipx.pypa.io/):

```bash
uv tool install whyqd
```

```bash
pipx install whyqd
```

Either installs `whyqd` in an environment of its own, and adds the command to a folder on your shell's `PATH`. Check
that it runs, and list its commands:

```bash
whyqd --version
whyqd --help
```

If your shell reports that the command is not found, that folder is not on your `PATH` yet. Run `uv tool update-shell`,
or `pipx ensurepath`, then open a new terminal.

The commands are grouped by the definition they work on: `source`, `schema`, `crosswalk`, `transform`, `termlist`, and
`correspondence`. Each describes its own options, such as `whyqd crosswalk add --help`, and so does
[Every command](commands/index.md).

## Through an agent

An AI agent that can run commands can use **whyqd** for you. Install the command, then tell the agent to read the guide
that **whyqd** prints for it:

> Use the whyqd command line. Read `whyqd guide` first, before you open any file.

The guide asks the agent not to open your data, but cannot prevent it. Whatever an agent opens is sent to its model's
provider, so save confidential data where the agent cannot open them.

### Pick up where you left off

Agents differ in what they remember of an earlier conversation, and in how. Some remember nothing. Others save notes of
their own, where you may not see them, and recall something you have since changed. Save what matters in the project's folder, where you can read it too:

- **What you decided** is in the definitions. Ask the agent to save the reason for an action with it, and to describe
  each field of your destination schema in your own terms.
- **What the definitions do not contain** goes in a text file beside them, such as `notes.md`: what the project is for,
  where each source came from, what was odd about it, what you tried that did not work, and what is still to do.

Ask the agent to update the notes before you stop, and read them yourself. Then begin the next conversation with them:

> Use the whyqd command line. Read `whyqd guide` first, and then notes.md, before you open any other file. Tell me
> where we are.

## Extras

An extra installs what only some work needs:

| You want to... | Install |
|---|---|
| Convert the dataframes **whyqd** returns to pandas, by `.to_pandas()` | `whyqd[pandas]` |
| Save an output as XLSX | `whyqd[excel]` |
| Have an encoding proposed for a CSV whose text looks wrong | `whyqd[diagnose]` |
| Derive a term list from a published ontology or concept scheme | `whyqd[rdf]` |
| Open a table in a PDF | `whyqd[pdf]` |
| Validate a checksum that **whyqd** 1.x saved | `whyqd[verify-1x]` |

!!! warning "PDFs are experimental"
    A PDF is a printed page, not a table, so opening one can lose text without a warning. If the publisher has the
    original spreadsheet, use that.

Name several extras together, in quotation marks, as some shells give square brackets another meaning:

```bash
pip install "whyqd[pandas,excel]"
uv tool install "whyqd[diagnose,rdf]"
```

## Settings

Each setting is an environment variable, and none is required:

| Setting | Specifies | Default |
|---|---|---|
| `WHYQD_DIRECTORY` | The folder where definitions and outputs are saved, if you specify no other | The current folder |
| `WHYQD_STORE` | The folder where copies of term lists and correspondences are stored, for every definition that references them | None |
| `WHYQD_DEFAULT_MIMETYPE` | The format of an output, if you specify no other: the media type of CSV, XLSX, Parquet, or Feather | `application/vnd.apache.parquet` |

You can also write them in a file named `.env`, in the folder you run **whyqd** from. **whyqd** ignores any setting in
it that belongs to another application. A setting that starts with `WHYQD_` and is not in this table is an error, as it
is misspelt, or one that only **whyqd** 1.x had: `Extra inputs are not permitted`, with the setting's name.
