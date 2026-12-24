<!-- Written by `python -m tools.command_pages` from each command's help: change the help, then run it again. -->
# `whyqd transform`

Perform a crosswalk on source data, and validate the output.

## `transform run`

Perform CROSSWALK on DATA, a saved data source, and save the output and its transform definition.

The output conforms to the destination schema, or nothing is saved. If it does not conform, the error reports each
field, how many of its cells are invalid, and the first row, but not their values, which `transform diagnose` shows.
The transform definition is saved as the output's name ending in `.transform`, and records everything `transform
validate` needs.

```text
whyqd transform run [OPTIONS] CROSSWALK DATA
```

| Option | |
|---|---|
| `--output FILE` | The output to save, exactly as named, in the format its name ends in: `.parquet`, `.feather`, `.csv`, or `.xlsx`. [required] |
| `--strict` | Fail on anything that is otherwise a warning. |
| `--provenance` | Also save the transform's provenance, as PROV-O, in the same folder. |
| `--name TEXT` | The transform's name. Its output's name by default. |
| `--replace` | Overwrite an existing file. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `transform diagnose`

Report every error and warning that performing CROSSWALK on DATA would find, and save nothing. Prints cells of
the data.

Invalid values are grouped by shape, with each digit shown as 9 and everything else as it is in the cell. Each
group reports how many cells it has, and the number of the first row.

```text
whyqd transform diagnose [OPTIONS] CROSSWALK DATA
```

| Option | |
|---|---|
| `--propose` | Also propose a policy for each column that is coerced to a type, as the command that specifies it, where SCHEMA is the source schema. None is applied. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `transform preview`

Show the first rows after each action of CROSSWALK on DATA, and save nothing. Prints cells of the data.

For each action, it shows the row key, the columns the action read, and those it wrote. It then shows the output, or
the error on which the transform failed.

```text
whyqd transform preview [OPTIONS] CROSSWALK DATA
```

| Option | |
|---|---|
| `--rows INTEGER RANGE` | How many of the first rows to show after each action. [default: 10; x>=1] |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `transform validate`

Validate the transform FILE: that its source and its output are the files it records, and that performing its
crosswalk again produces the same output.

If anything differs from what is recorded, the command fails with exit code 4.

```text
whyqd transform validate [OPTIONS] FILE
```

| Option | |
|---|---|
| `--output FILE` | The output to validate, if it is no longer where the transform records. |
| `--source FILE` | The source's file, if it is no longer where the transform records. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `transform provenance`

Print the provenance of the transform FILE, as PROV-O in JSON-LD: what it used, what it produced, by what, and
when.

```text
whyqd transform provenance [OPTIONS] FILE
```

| Option | |
|---|---|
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |
