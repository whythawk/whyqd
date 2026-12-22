<!-- Written by `python -m tools.command_pages` from each command's help: change the help, then run it again. -->
# `whyqd correspondence`

Save versioned mappings of source terms to a term list, or of columns to a schema.

A crosswalk action references a correspondence as a schema references a term list. Store a copy once by `store`, or
specify it for one command by `--reference`.

## `correspondence new`

Create a correspondence, with no mappings, from source terms to a term list.

Add each mapping by `correspondence add`. To create one from a crosswalk that already assigns the terms, use
`correspondence derive`.

```text
whyqd correspondence new [OPTIONS]
```

| Option | |
|---|---|
| `--term-list FILE` | The term list to map source terms to, a saved file. [required] |
| `--release TEXT` | Its version, which a reference specifies, such as `2026-12`. [required] |
| `--name TEXT` | Its name. Its file's name by default. |
| `--output FILE` | The file to save, exactly as named. [required] |
| `--replace` | Overwrite an existing file. |

## `correspondence derive`

Derive a correspondence from the actions of CROSSWALK, for use with the next source.

With `--field`, it maps each source term that a `CATEGORISE` action assigns to a destination term. Without it, it
maps each source column that an action assigns to a destination field. An action that reads several columns together
is left out, and reported.

```text
whyqd correspondence derive [OPTIONS] CROSSWALK
```

| Option | |
|---|---|
| `--field TEXT` | A destination field that references a term list, to map its source terms. By default, columns are mapped. |
| `--release TEXT` | Its version, which a reference specifies, such as `2026-12`. [required] |
| `--name TEXT` | Its name. Its file's name by default. |
| `--output FILE` | The file to save, exactly as named. [required] |
| `--replace` | Overwrite an existing file. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `correspondence propose`

Propose mappings for the terms of a new source from FILE, a correspondence created for another, and save them.

Review the proposal before you use it. It changes no crosswalk. Source terms with no mapping are listed, so `--data`
prints cells of the data.

```text
whyqd correspondence propose [OPTIONS] FILE
```

| Option | |
|---|---|
| `--data FILE` | A saved data source, for the terms of one column. Needs `--column`. |
| `--column TEXT` | The column whose source terms to map. |
| `--schema FILE` | A saved schema, to map its column names instead. |
| `--match [exact|case|punctuation]` | How a source term may differ from a mapped one: not at all, in case, or in case and punctuation. [default: exact] |
| `--source PATH` | FILE's location, for its reference. Its path by default. |
| `--release TEXT` | Its version, which a reference specifies, such as `2026-12`. [required] |
| `--name TEXT` | Its name. Its file's name by default. |
| `--output FILE` | The file to save, exactly as named. [required] |
| `--replace` | Overwrite an existing file. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `correspondence add`

Add a mapping to FILE, a saved correspondence, or several by `--mappings`, and save it as its next version.

If a transform fails on an unmapped term, map it to a destination term, or specify that it has none. An action that
references FILE still references the version before, so replace it.

A mapping you add replaces one that `correspondence propose` proposed for the same source term, if you have not
reviewed it.

```text
whyqd correspondence add [OPTIONS] FILE
```

| Option | |
|---|---|
| `--source-term TEXT` | The source term to map. |
| `--to TERM` | The destination term, by its IRI, or by its code in a private list. |
| `--no-term` | Specify instead that it has no destination term, so its rows have the field's default. |
| `--predicate TEXT` | How the two relate, such as `skos:broadMatch`. [default: skos:exactMatch] |
| `--reason TEXT` | The reason for the mapping, saved with it. |
| `--mappings FILENAME` | A JSON file of mappings to add, in the form `describe --definition correspondence` describes. |
| `--release TEXT` | Its version, which a reference specifies, such as `2026-12`. [required] |

## `correspondence review`

Accept proposed mappings in FILE, a saved correspondence that `correspondence propose` created, once you have reviewed
them, and save it as its next version.

No action is derived from a proposed mapping until it is accepted. Correct a wrong one first, by `correspondence add`,
and accept only those the wrangler has confirmed.

```text
whyqd correspondence review [OPTIONS] FILE
```

| Option | |
|---|---|
| `--source-term TEXT` | A source term, or column name, whose proposed mapping you accept. Repeat the option for each. |
| `--all` | Accept every proposed mapping. |
| `--release TEXT` | Its version, which a reference specifies, such as `2026-12`. [required] |

## `correspondence show`

Show the mappings of FILE, a saved correspondence: each source term or column, what it maps to, and how the two
relate.

Source terms are cells of the data.

```text
whyqd correspondence show [OPTIONS] FILE
```

| Option | |
|---|---|
| `--matching TEXT` | Show only those containing this text, in upper or lower case. |
| `--limit INTEGER RANGE` | The maximum number to show. [default: 100; x>=1] |

## `correspondence diagnose`

Report the terms of COLUMN, in the saved data source DATA, that FILE, a saved correspondence, does not map to one
destination term.

An unmapped term makes a transform fail. One that the correspondence specifies as having no term does not. Prints
cells of the data.

```text
whyqd correspondence diagnose [OPTIONS] FILE DATA COLUMN
```

## `correspondence store`

Store a copy of FILE, a saved correspondence, by its checksum, so that an action referencing it finds it.

```text
whyqd correspondence store [OPTIONS] FILE
```

| Option | |
|---|---|
| `--directory DIRECTORY` | The folder to store it in. By default, the one `WHYQD_STORE` specifies, where every command looks for it. |
