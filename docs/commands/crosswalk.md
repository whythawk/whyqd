<!-- Written by `python -m tools.command_pages` from each command's help: change the help, then run it again. -->
# `whyqd crosswalk`

Define the actions that map a source schema to a destination schema.

## `crosswalk new`

Create a crosswalk, with no actions, from a source schema to a destination schema.

The crosswalk contains a copy of both schemas. If you change either afterwards, update the copy by `crosswalk set`.

```text
whyqd crosswalk new [OPTIONS]
```

| Option | |
|---|---|
| `--source FILE` | The source schema, a saved file. [required] |
| `--destination FILE` | The destination schema, a saved file. [required] |
| `--name TEXT` | The crosswalk's name. Its file's name by default. |
| `--output FILE` | The file to write, exactly as named. [required] |
| `--extension NAME` | An extension action a script names, such as `EXT_PAD_REFERENCE`, to specify from the installed package that provides it, accepting its installed version up to the next major one. Specify it before you use it. Repeat the option for each. |
| `--replace` | Overwrite an existing file. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `crosswalk set`

Update a schema in the crosswalk FILE, after the schema's own file has changed, or specify an extension action
it will use, and preserve its actions.

The crosswalk contains a copy of each schema. Its actions are validated against the new one. If an action no longer
conforms, the command fails, and FILE is unchanged.

```text
whyqd crosswalk set [OPTIONS] FILE
```

| Option | |
|---|---|
| `--source FILE` | The source schema, a saved file. |
| `--destination FILE` | The destination schema, a saved file. |
| `--extension NAME` | An extension action a script names, such as `EXT_PAD_REFERENCE`, to specify from the installed package that provides it, accepting its installed version up to the next major one. Specify it before you use it. Repeat the option for each. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `crosswalk add`

Add an action to the crosswalk FILE: SCRIPT, or every action in a text file by `--file`. `crosswalk actions`
lists the actions available.

SCRIPT is one argument, so write it in double quotes: "RENAME > 'name' < ['Name']". Inside them, a shell interprets
`$`, a backtick, a double quote, and `%`, and may run the text between backticks. If a column's name contains any of
these, write its action in a file. Never copy such a name into a command from a file you did not write.

For an action that reads many rows or columns, write the script without them, and specify them by an option:

    whyqd crosswalk add rates.crosswalk "DELETE_ROWS" --rows 1:15,145:181 --data rates.data
    whyqd crosswalk add rates.crosswalk "PIVOT_LONGER > ['year', 'value']" --columns E:BL --data rates.data

In a file, write these options after the action, on the same line. Blank lines, and lines starting with `#`, are
ignored. If any action has an error, the error reports its line, and no action is added.

An error in a category lists the field's other categories, or the nearest of many, which may be cells of the data.

```text
whyqd crosswalk add [OPTIONS] FILE [SCRIPT]
```

| Option | |
|---|---|
| `--file FILENAME` | Add every action in this text file, in order, instead of SCRIPT. Write one action per line. |
| `--rows TEXT` | The rows the action reads, by their row numbers, such as `1:15,145:181`. Needs `--data`. |
| `--index TEXT` | The rows the action reads, by their row indexes, from 0 after the header, such as `0:14`. |
| `--columns TEXT` | The columns the action reads, by their letters, such as `E:BL`. Needs `--data`. |
| `--data FILE` | The saved data source the crosswalk transforms, by which its rows and columns are found and validated. |
| `--before INTEGER RANGE` | Add it before the action at this place, instead of last. [x>=0] |
| `--reason TEXT` | The reason for the action, saved with it. |
| `--policy FILENAME` | A JSON file containing the policy by which to coerce the text that `UNITE`, `NEW`, or `SEPARATE` produces. |
| `--correspondence FILE` | For `CATEGORISE > 'destination' < 'source'`, the saved correspondence that maps its terms, to reference. |
| `--correspondence-source PATH` | The correspondence's location, for its reference. Its IRI by default, or the file of a private one. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `crosswalk derive`

Derive a `RENAME` for each column that a column correspondence maps to a destination field, and add it to the
crosswalk FILE.

Use it for a new source, once you have proposed its column names from a correspondence by `correspondence propose`,
and reviewed each mapping. The actions are added last, in the order of the source schema's columns, each with its
mapping's reason, which references the correspondence.

A mapping is left out, and reported, if you have not reviewed it, if its column or field has several mappings, if
its field has categories, which `CATEGORISE` assigns, or if an action already reads its column or writes its field.

```text
whyqd crosswalk derive [OPTIONS] FILE
```

| Option | |
|---|---|
| `--correspondence FILE` | A saved column correspondence for the crosswalk's destination schema, whose mappings you have reviewed. [required] |
| `--correspondence-source PATH` | The correspondence's location, for its reference. Its IRI by default, or the file of a private one. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `crosswalk show`

List the actions of the crosswalk FILE, in the order they are performed, each with its place, counted from 0.

```text
whyqd crosswalk show [OPTIONS] FILE
```

## `crosswalk remove`

Remove an action from the crosswalk FILE. ACTION is its place, counted from 0, as `crosswalk show` lists it.

Each action after it moves up one place.

```text
whyqd crosswalk remove [OPTIONS] FILE ACTION
```

| Option | |
|---|---|
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `crosswalk validate`

Validate the crosswalk FILE: that every action is valid, and that every required field has an action.

With `--data`, it also validates the rows its actions specify, and the source terms of any correspondence it
references, so an error may list cells of the data. If the crosswalk is not valid, the command reports the first
error, and how many there are. `crosswalk diagnose` reports them all.

```text
whyqd crosswalk validate [OPTIONS] FILE
```

| Option | |
|---|---|
| `--data FILE` | The saved data source the crosswalk transforms, by which its rows and columns are found and validated. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `crosswalk diagnose`

Report every error in the crosswalk FILE, each with its action, and change nothing.

An error in a category lists the field's other categories, or the nearest of many. With `--data`, the report lists
the source terms that a correspondence does not map, and those that the source schema does not list. Any of these may
be cells of the data.

Before a field references the next version of a term list, `--moving-to` validates each action against that version.
A term it removes, or whose term label it changes, is an error. A term it retires is a warning.

With a term correspondence by `--reference`, it reports each source field that no action reads and whose name is a
term the correspondence maps, such as a column `SSB` for the term `SBR`, with the destination fields that can have
it. You choose the field. With only one, `--propose` proposes the action that assigns the term, as the command to add
it.

```text
whyqd crosswalk diagnose [OPTIONS] FILE
```

| Option | |
|---|---|
| `--data FILE` | The saved data source the crosswalk transforms, by which its rows and columns are found and validated. |
| `--propose` | Also propose corrections to an action. None is applied. |
| `--moving-to FILE` | Another saved version of a term list that a field references. Reports the actions that use a term it changes. Repeat the option for each. |
| `--reference FILE` | A saved term list or correspondence that a definition references, if it is not in the folder `WHYQD_STORE` specifies. Repeat the option for each. |
| `--fetch` | Fetch a referenced term list or correspondence that is neither specified nor stored. |

## `crosswalk actions`

List the actions available to a crosswalk, or describe the action NAME, with its script template and examples.

```text
whyqd crosswalk actions [OPTIONS] [NAME]
```
