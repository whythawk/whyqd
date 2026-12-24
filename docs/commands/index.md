<!-- Written by `python -m tools.command_pages` from each command's help: change the help, then run it again. -->
# Commands

`whyqd` does at the command line what the library does in Python. Every definition is a file, and nothing else is saved
between one command and the next, so the same commands always produce the same output.

[Installation](../installation.md#the-command-line) describes how to install it. The [workflow](../workflow/import.md)
shows the commands in use, in its **Command line** tabs.

## Every command

| Command | Does |
|---|---|
| [`guide`](#guide) | Print the guide to these commands, or one TOPIC of it, such as `guide actions`. |
| [`source derive`](source.md#source-derive) | Derive a data source from FILE, report its structure, and save it. |
| [`source show`](source.md#source-show) | Show rows of DATA, a saved data source, each with its row number and its row index. |
| [`source values`](source.md#source-values) | Show the distinct values of COLUMN, and how many cells contain each, the most common first. |
| [`source diagnose`](source.md#source-diagnose) | Report every error and warning found in opening FILE, and save nothing. |
| [`source validate`](source.md#source-validate) | Validate that the file DATA references is the one it was derived from, by its checksum. |
| [`schema derive`](schema.md#schema-derive) | Derive a source schema from DATA, a saved data source, with a text field for each column. |
| [`schema set`](schema.md#schema-set) | Specify the missing values of FILE, a saved schema, such as `N/A`, or its title or description, or specify an extension type its fields will use. |
| [`schema show`](schema.md#schema-show) | List the fields of FILE, a saved schema: the type of each, whether it is required, its categories, and its policy; then the schema's missing values, if it has any. |
| [`schema field`](schema.md#schema-field) | Show the field NAME of FILE, a saved schema, change it by the options specified, or add it by `--add`. |
| [`crosswalk new`](crosswalk.md#crosswalk-new) | Create a crosswalk, with no actions, from a source schema to a destination schema. |
| [`crosswalk set`](crosswalk.md#crosswalk-set) | Update a schema in the crosswalk FILE, after the schema's own file has changed, or specify an extension action it will use, and preserve its actions. |
| [`crosswalk add`](crosswalk.md#crosswalk-add) | Add an action to the crosswalk FILE: SCRIPT, or every action in a text file by `--file`. |
| [`crosswalk derive`](crosswalk.md#crosswalk-derive) | Derive a `RENAME` for each column that a column correspondence maps to a destination field, and add it to the crosswalk FILE. |
| [`crosswalk show`](crosswalk.md#crosswalk-show) | List the actions of the crosswalk FILE, in the order they are performed, each with its place, counted from 0. |
| [`crosswalk remove`](crosswalk.md#crosswalk-remove) | Remove an action from the crosswalk FILE. |
| [`crosswalk validate`](crosswalk.md#crosswalk-validate) | Validate the crosswalk FILE: that every action is valid, and that every required field has an action. |
| [`crosswalk diagnose`](crosswalk.md#crosswalk-diagnose) | Report every error in the crosswalk FILE, each with its action, and change nothing. |
| [`crosswalk actions`](crosswalk.md#crosswalk-actions) | List the actions available to a crosswalk, or describe the action NAME, with its script template and examples. |
| [`transform run`](transform.md#transform-run) | Perform CROSSWALK on DATA, a saved data source, and save the output and its transform definition. |
| [`transform diagnose`](transform.md#transform-diagnose) | Report every error and warning that performing CROSSWALK on DATA would find, and save nothing. |
| [`transform preview`](transform.md#transform-preview) | Show the first rows after each action of CROSSWALK on DATA, and save nothing. |
| [`transform validate`](transform.md#transform-validate) | Validate the transform FILE: that its source and its output are the files it records, and that performing its crosswalk again produces the same output. |
| [`transform provenance`](transform.md#transform-provenance) | Print the provenance of the transform FILE, as PROV-O in JSON-LD: what it used, what it produced, by what, and when. |
| [`termlist derive`](termlist.md#termlist-derive) | Derive a term list from FILE, an ontology in OWL or a concept scheme in SKOS, as its publisher wrote it. |
| [`termlist show`](termlist.md#termlist-show) | Show the terms of FILE, a saved term list: the code or IRI of each, its label, and whether it is retired. |
| [`termlist changes`](termlist.md#termlist-changes) | List each term that differs between two versions of a term list: WAS, the one referenced, and NOW. |
| [`termlist store`](termlist.md#termlist-store) | Store a copy of FILE, a saved term list, by its checksum, so that a definition referencing it finds it. |
| [`correspondence new`](correspondence.md#correspondence-new) | Create a correspondence, with no mappings, from source terms to a term list. |
| [`correspondence derive`](correspondence.md#correspondence-derive) | Derive a correspondence from the actions of CROSSWALK, for use with the next source. |
| [`correspondence propose`](correspondence.md#correspondence-propose) | Propose mappings for the terms of a new source from FILE, a correspondence created for another, and save them. |
| [`correspondence add`](correspondence.md#correspondence-add) | Add a mapping to FILE, a saved correspondence, or several by `--mappings`, and save it as its next version. |
| [`correspondence review`](correspondence.md#correspondence-review) | Accept proposed mappings in FILE, a saved correspondence that `correspondence propose` created, once you have reviewed them, and save it as its next version. |
| [`correspondence show`](correspondence.md#correspondence-show) | Show the mappings of FILE, a saved correspondence: each source term or column, what it maps to, and how the two relate. |
| [`correspondence diagnose`](correspondence.md#correspondence-diagnose) | Report the terms of COLUMN, in the saved data source DATA, that FILE, a saved correspondence, does not map to one destination term. |
| [`correspondence store`](correspondence.md#correspondence-store) | Store a copy of FILE, a saved correspondence, by its checksum, so that an action referencing it finds it. |
| [`cite`](#cite) | Show the citation of FILE, any saved definition, or change it by the options specified. |
| [`describe`](#describe) | Describe every command as JSON, or only the one named, such as `describe source show`. |

## What the commands share

- `--help` describes the command, and every option it has.
- `--json` prints the result as JSON, for a program to read. `whyqd describe` describes what each command prints.
- **An existing file is not overwritten** unless you add `--replace`.
- **Source data are never changed.**

A schema or a crosswalk that references a term list, or a correspondence, needs it every time. Store a copy in the folder
that `WHYQD_STORE` specifies, as [Installation](../installation.md#settings) describes, or specify it for one command
with `--reference`.

## How a command ends

| Exit code | Means |
|---|---|
| 0 | It succeeded, though it may have printed warnings |
| 1 | The data, a definition, or an action has an error. Nothing was saved |
| 2 | The command is not written correctly |
| 3 | An extra, or an extension, is not installed. The error says which |
| 4 | A file is not the one recorded, as it has changed since |

An error describes what to do, and ends with a code, such as `[whyqd:category-unknown]`.

## `guide`

Print the guide to these commands, or one TOPIC of it, such as `guide actions`.

It describes what to ask the person whose data it is, which command performs each part of a transform, how to
validate the output, and which commands print cells of the data. With `--json`, it prints the guide's name,
description, and topics, or the TOPIC and its text.

```text
whyqd guide [OPTIONS] [TOPIC]
```

| Option | |
|---|---|
| `--path` | Print the folder containing the guide's files, from which to install them. |

## `cite`

Show the citation of FILE, any saved definition, or change it by the options specified.

Only what you specify is changed. A citation must have an author and a title.

Cite a term list or a correspondence before you store it, or reference it. Its citation is part of its content, so
changing it changes the checksum by which other definitions find it.

```text
whyqd cite [OPTIONS] FILE
```

| Option | |
|---|---|
| `--author TEXT` | The name(s) of the author(s) (in the case of more than one author, separated by `and`). |
| `--title TEXT` | The title of the work. |
| `--url TEXT` | The URL of a web page or FTP download. It is not a standard BibTeX field. |
| `--publisher TEXT` | The publisher's name. |
| `--institution TEXT` | The institution that was involved in the publishing, but not necessarily the publisher. |
| `--doi TEXT` | The digital object identifier (DOI) of the work. Write the DOI alone, not a link. It is not a standard BibTeX field. |
| `--month TEXT` | The month of publication (or, if unpublished, the month of creation). Use three-letter abbreviation. |
| `--year INTEGER` | The year of publication (or, if unpublished, the year of creation). |
| `--licence TEXT` | The terms under which the work is licensed for reuse. |
| `--note TEXT` | Miscellaneous extra information. |

## `describe`

Describe every command as JSON, or only the one named, such as `describe source show`.

For one command, it describes its help, arguments, and options, the JSON Schema of what it prints with `--json`, the
exit codes, and what it prints if it fails.

```text
whyqd describe [OPTIONS] [COMMAND]...
```

| Option | |
|---|---|
| `--definition [schema|crosswalk|datasource|transform|termlist|correspondence]` | Print the JSON Schema of a definition's file instead. |
| `--all` | Describe every command in full, about 100 KB. |
