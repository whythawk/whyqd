---
title: Define a crosswalk
summary: Write the actions that map your source schema to your destination schema, and validate them before you use them.
authors:
  - Gavin Chait
tags: workflow, crosswalk, actions, scripts
---
# Define a crosswalk

Crosswalks are mappings of the relationships between fields defined in different metadata schemas. Ideally, these are
one-to-one, where a field in one has an exact match in the other. In practice, it's more complicated than that.

**whyqd** reduces a crosswalk to a series of **actions**. Each is a script that reads as a sentence: *perform this
action, to create this destination field, from these source fields*. Together, they are everything that happens to the
data.

!!! tip "Strategy"
    Crosswalks must be **explicit rather than implicit**.

    Performing each action in sequence must transform your source data to your destination data, with no other hidden
    assumptions or actions required.

!!! abstract "To follow the examples"
    Continue in the same folder, with `portsmouth.data`, `portsmouth.schema`, `rates.json`, and
    `reliefs.correspondence`, and with `WHYQD_STORE` set.

## Look at the structure first

Most of the work is in looking, not in writing scripts. Slow down and think it through. When you look at source data, do
so with an eye to **structure** and not **analysis**:

- Do you have merged headers spanning multiple columns and rows?
- Are categorical terms defined as sub-header data rows instead of as independent fields?
- Are values overloaded, containing both quantitative and qualitative data, such as a term and a date?
- Has contextual information been included as redundant rows above or below your data?
- Are your data [wide or long](../strategies/long-or-wide.md)?

When data are particularly messy, don't try and go straight to your final schema. First transform your source to a
[**convenience schema**](../strategies/convenience.md) which supports its actual structure. **whyqd** will be doing the
repetitive work.

## Read a script

Most actions have the same structure:

```text
ACTION > 'destination_field' < ['source_field', 'source_field']
```

There are three variations:

| Script | Means |
|---|---|
| `CATEGORISE > 'relief'::'EMP' < 'Current Relief Type'::['Empty Property Rate Industrial']` | After `::` are terms. Assign these source terms, in this source field, to this destination term, in this destination field |
| `UNITE > 'address' < ', '::['Street', 'Town']` | Before `::` is text that joins the values, or that separates them, for `SEPARATE` |
| `DELETE_ROWS < [0, 1, 2]` | Rows, by their row index. The actions that remove rows have no destination field |

[The summary of every action](../actions/index.md) shows what each script contains.

## Write the actions

Portsmouth's data need four. Two are a change of name. One uses the [correspondence](correspondence.md) to assign each
type of relief. The last selects a date: when the relief started, if there is one, or otherwise when the account did.

=== "Python"

    ```python
    import whyqd as qd

    correspondence = qd.CorrespondenceDefinition(source="reliefs.correspondence")
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(
        crosswalk={"name": "portsmouth"},
        schema_source="portsmouth.schema",
        schema_destination="rates.json",
    )
    crosswalk.actions.add_multi(
        terms=[
            "RENAME > 'ba_ref' < ['Property Reference Number']",
            {
                "script": "CATEGORISE > 'relief' < 'Current Relief Type'",
                "correspondence": correspondence.reference(source="reliefs.correspondence"),
            },
            "SELECT > 'relief_start' < ['Account Start date', 'Current Relief Award Start Date']",
            "RENAME > 'rateable_value' < ['Current Rateable Value']",
        ]
    )
    crosswalk.save(path="portsmouth.crosswalk")
    ```

=== "Command line"

    ```bash
    whyqd crosswalk new --source portsmouth.schema --destination rates.json --output portsmouth.crosswalk
    whyqd crosswalk add portsmouth.crosswalk "RENAME > 'ba_ref' < ['Property Reference Number']"
    whyqd crosswalk add portsmouth.crosswalk "CATEGORISE > 'relief' < 'Current Relief Type'" --correspondence reliefs.correspondence
    whyqd crosswalk add portsmouth.crosswalk "SELECT > 'relief_start' < ['Account Start date', 'Current Relief Award Start Date']"
    whyqd crosswalk add portsmouth.crosswalk "RENAME > 'rateable_value' < ['Current Rateable Value']"
    whyqd crosswalk show portsmouth.crosswalk
    ```

    ```text
    0  RENAME > 'ba_ref' < ['Property Reference Number']
    1  CATEGORISE > 'relief' < 'Current Relief Type'
    2  SELECT > 'relief_start' < ['Account Start date', 'Current Relief Award Start Date']
    3  RENAME > 'rateable_value' < ['Current Rateable Value']
    ```

=== "Agent"

    **Tell it** how the columns become your fields, in words. You need not know the actions, as its guide describes
    them:

    > The reference and the rateable value are as they are. Use the relief mappings we agreed. For the start date, use
    > the date of the relief if there is one, and the date the account started if not. Show me the crosswalk before you
    > run it.

    **It should report** four actions, as the **Command line** tab shows them.

    **Check** each as a sentence. Ask for the reason behind any you don't follow, and to have it saved with the action.

[`SELECT`](../actions/select.md) uses the last of its fields that has a value, so their order matters.

An action can have a reason, which is saved with it. Give one wherever somebody may ask: as `reason` in Python, with a
`comment`, or as `--reason` at the command line.

!!! warning "Row numbers are not row indexes"
    Scripts refer to rows by **row index**, counted from `0` after the header. A spreadsheet's row numbers count from
    `1`, header included. At the command line, specify the numbers you see, with `--rows`, and **whyqd** finds the
    indexes. In Python, `DataSourceDefinition.row_index` does the same.

    A blank line in a CSV is a row, and is counted. A cell that contains a line break is in one row, however many lines of
    the file it is on. Each sheet of a workbook starts again at `0`. Deleting rows does not change the indexes of the
    rest.

    Always look at your data while you assign an action to rows. If you work blind, you will get extremely erratic
    results.

## Validate it

A crosswalk is validated as you write it: an action that uses a field in neither schema is an error at once. With the
data source, **whyqd** can also confirm that every row exists, and every source term is mapped:

=== "Python"

    ```python
    datasource = qd.DataSourceDefinition(source="portsmouth.data")
    print(crosswalk.validate(data_source=datasource.get))
    ```

    ```text
    True
    ```

=== "Command line"

    ```bash
    whyqd crosswalk validate portsmouth.crosswalk --data portsmouth.data
    ```

    ```text
    `portsmouth` is valid: 4 actions.
    ```

=== "Agent"

    The agent does this without being asked.

    **whyqd** validates that the actions are possible, not that they are what you meant. Only you can judge that.

**`validate` and `diagnose` are a pair**, here and for every definition. `validate` answers a question, *is this
valid?*, and fails at the first error. `diagnose` reports every error and warning at once, and never fails, so use it to
find what to correct.

### Repair a saved crosswalk

A crosswalk may stop being valid if its schemas change, or if it was written for an earlier version of **whyqd**.
`diagnose` reports each action with an error, by its position. Correct the action, or leave it out on purpose:

| To | Python | Command line |
|---|---|---|
| Find the errors | `qd.CrosswalkDefinition().diagnose(crosswalk="portsmouth.crosswalk", propose=True)` | `whyqd crosswalk diagnose portsmouth.crosswalk --propose` |
| Replace an action | `crosswalk.actions.update(term=…)` | `whyqd crosswalk remove portsmouth.crosswalk 2`, then `add --before 2` |
| Use a schema you have changed | `crosswalk.set(schema_source=…)` | `whyqd crosswalk set portsmouth.crosswalk --source portsmouth.schema` |

!!! abstract "API"
    For every parameter, see [CrosswalkDefinition](../api/crosswalk.md) and [Crosswalk actions](../api/action.md), or
    `whyqd crosswalk --help`.
