<!-- Written by `python -m tools.command_pages` from each command's help: change the help, then run it again. -->
# `whyqd termlist`

Save versioned lists of terms, from which fields derive their categories.

A schema references a term list by its version, and does not contain it. Every command that imports the schema, or a
crosswalk created with it, therefore needs the term list too. Store a copy once by `store`, and every command finds
it, or specify it for one command by `--reference`.

## `termlist derive`

Derive a term list from FILE, an ontology in OWL or a concept scheme in SKOS, as its publisher wrote it.

It needs the `rdf` extra. The term list is saved as FILE's name ending in `.termlist`, unless `--output` specifies
another.

```text
whyqd termlist derive [OPTIONS] FILE
```

| Option | |
|---|---|
| `--root IRI` | Include only this term and those below it. Repeat the option for each. |
| `--iri TEXT` | The ontology or concept scheme to derive from, if FILE contains several. |
| `--release TEXT` | The term list's version, if FILE does not state one. |
| `--name TEXT` | The term list's name. Its title by default. |
| `--language TEXT` | The language of its labels. [default: en] |
| `--notation TEXT` | The system of its codes, if each term has a code in several, such as `ISO_3166_1_ALPHA_3`. |
| `--media-type TEXT` | FILE's media type, such as `text/turtle`, if its name does not indicate it. |
| `--output FILE` | The file to save, exactly as named. |
| `--replace` | Overwrite an existing file. |

## `termlist show`

Show the terms of FILE, a saved term list: the code or IRI of each, its label, and whether it is retired.

```text
whyqd termlist show [OPTIONS] FILE
```

| Option | |
|---|---|
| `--matching TEXT` | Show only those containing this text, in upper or lower case. |
| `--limit INTEGER RANGE` | The maximum number to show. [default: 100; x>=1] |
| `--all` | Show every term, and each label whole. |

## `termlist changes`

List each term that differs between two versions of a term list: WAS, the one referenced, and NOW.

A term is retired, removed, relabelled, or added. `crosswalk diagnose --moving-to` reports the actions affected.

```text
whyqd termlist changes [OPTIONS] WAS NOW
```

## `termlist store`

Store a copy of FILE, a saved term list, by its checksum, so that a definition referencing it finds it.

```text
whyqd termlist store [OPTIONS] FILE
```

| Option | |
|---|---|
| `--directory DIRECTORY` | The folder to store it in. By default, the one `WHYQD_STORE` specifies, where every command looks for it. |
