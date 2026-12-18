---
title: Transform your data
summary: Perform a crosswalk on source data, find out what to specify if it fails, and save data that conform to your schema.
authors:
  - Gavin Chait
tags: workflow, transform, errors, warnings, policy, preview
---
# Transform your data

A crosswalk contains only the definitions of two schemas, and the actions that relate them. A **transform** performs it
on source data, and produces destination data.

The output conforms to your destination schema, or there is no output. If a value is not valid for its field, **whyqd**
does not leave it out, or change it to something that is. It stops, and reports what is wrong and where.

!!! abstract "To follow the examples"
    Continue in the same folder, with `portsmouth.data`, `portsmouth.crosswalk`, `reliefs.data`, and `rates.json`, and
    with `WHYQD_STORE` set.

## Preview each action

See what each action does to the first rows, before you save anything:

=== "Python"

    ```python
    import whyqd as qd

    crosswalk = qd.CrosswalkDefinition(crosswalk="portsmouth.crosswalk")
    datasource = qd.DataSourceDefinition(source="portsmouth.data")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    preview = transform.preview(rows=2)
    for action in preview.actions:
        print(action.script)
    print(preview.conformed.rows())
    ```

    ```text
    RENAME > 'ba_ref' < ['Property Reference Number']
    CATEGORISE > 'relief' < 'Current Relief Type'
    SELECT > 'relief_start' < ['Account Start date', 'Current Relief Award Start Date']
    RENAME > 'rateable_value' < ['Current Rateable Value']
    [('177500080710', 'RET', datetime.date(2019, 4, 1), 8600.0), ('177504942310', 'SBR', datetime.date(2005, 4, 1), 9900.0)]
    ```

    Each action's `frame` is a table of the same rows after it.

=== "Command line"

    ```bash
    whyqd transform preview portsmouth.crosswalk portsmouth.data --rows 2
    ```

    ```text
    Action 0: RENAME > 'ba_ref' < ['Property Reference Number']
    3421 rows
    __row__  Property Reference Number  ba_ref
    0        177500080710               177500080710
    1        177504942310               177504942310
    ...
    Action 2: SELECT > 'relief_start' < ['Account Start date', 'Current Relief Award Start Date']
    3421 rows
    __row__  Account Start date  Current Relief Award Start Date  relief_start
    0        2003-05-14          2019-04-01                       2019-04-01
    1        2003-07-28          2005-04-01                       2005-04-01
    ...
    Output
    ba_ref        relief  relief_start  rateable_value
    177500080710  RET     2019-04-01    8600.0
    177504942310  SBR     2005-04-01    9900.0
    ```

=== "Agent"

    **Ask it** for a preview of a few rows, if it may read them.

    **Check** one row yourself, from the spreadsheet to the output. If one is right, and the actions read as you meant
    them, the rest follow.

## Run it

=== "Python"

    ```python
    transform.process()
    transform.save(path="portsmouth.parquet")
    print(transform.data.shape)
    for finding in transform.report.findings:
        print(finding.kind, finding.code, finding.field)
    ```

    ```text
    (3421, 4)
    warning stored-as-other-type Property Reference Number
    ```

=== "Command line"

    ```bash
    whyqd transform run portsmouth.crosswalk portsmouth.data --output portsmouth.parquet
    ```

    ```text
    3421 rows, 4 columns.
    Field           Type    Rows filled
    ba_ref          string  3421
    relief          string  3421
    relief_start    date    3421
    rateable_value  number  3421
    Warning: `stored-as-other-type` in 1 field, 11 cells: `Property Reference Number`.
    `whyqd transform diagnose portsmouth.crosswalk portsmouth.data` describes each, and prints cells of the data.
    Wrote portsmouth.parquet.
    Wrote portsmouth.transform.
    ```

=== "Agent"

    **Tell it** to go ahead.

    **It should report** how many rows have a value in each field, and every warning, with what it means for you.

    **Check** the totals against the source. There were 3,421 rows, and there still are.

The format is the one the output's name ends in: `.parquet`, `.feather`, `.csv`, or `.xlsx`. Parquet and Feather save
each field's type, so prefer them. The other file, `portsmouth.transform`, is a record of the whole transform, which you
[validate and share](share.md).

**A warning stops nothing, but it asks you to check something.** Eleven references are numbers in this workbook, where
the other 3,410 are text. Excel may have converted them, and a reference that began with a zero would have lost it. Only
the publisher can tell you.

## Find out what to specify

West Berkshire's reliefs can conform to the same destination schema. This time, derive a source schema, and specify
nothing about it:

=== "Python"

    ```python
    reliefs = qd.DataSourceDefinition(source="reliefs.data")
    west_berkshire = qd.SchemaDefinition()
    west_berkshire.derive_model(data=reliefs.get)
    west_berkshire.set(schema={"name": "west_berkshire"})
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(
        crosswalk={"name": "west_berkshire"},
        schema_source=west_berkshire,
        schema_destination="rates.json",
    )
    crosswalk.actions.add_multi(
        terms=[
            "RENAME > 'ba_ref' < ['Propref']",
            "RENAME > 'relief_start' < ['Start Date']",
            "RENAME > 'rateable_value' < ['R/V']",
        ]
    )
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=reliefs.get)
    try:
        transform.process()
    except ValueError as error:
        print(error)
    ```

    ```text
    `reliefs.csv` does not conform to `rates`: 1 error in 1 field. Correct each error in the report, and run the transform again. [whyqd:transform-failed]
    ```

=== "Command line"

    ```bash
    whyqd schema derive reliefs.data --output west_berkshire.schema
    whyqd crosswalk new --source west_berkshire.schema --destination rates.json --output west_berkshire.crosswalk
    whyqd crosswalk add west_berkshire.crosswalk "RENAME > 'ba_ref' < ['Propref']"
    whyqd crosswalk add west_berkshire.crosswalk "RENAME > 'relief_start' < ['Start Date']"
    whyqd crosswalk add west_berkshire.crosswalk "RENAME > 'rateable_value' < ['R/V']"
    ```

    ```bash
    whyqd transform run west_berkshire.crosswalk reliefs.data --output west_berkshire.parquet
    ```

    ```text
    Error: `reliefs.csv` does not conform to `rates`: 1 error in 1 field. Correct each error in the report, and run the transform again. [whyqd:transform-failed]
      `relief_start`: 3 cells, first at line 3 (two-readings)
    `whyqd transform diagnose` shows each, and prints cells of the data.
    ```

=== "Agent"

    **It should report** that the transform failed, on which field, and why, and stop. If it changes the schema and
    tries again without telling you, ask what it changed.

It fails, as it should, and nothing is saved. Ask what is wrong, and what **whyqd** would propose:

=== "Python"

    ```python
    report = transform.diagnose(propose=True)
    for finding in report.findings:
        print(finding.kind, finding.message)
    for proposal in report.proposals:
        print(proposal.field, proposal.value.format)
        print(proposal.evidence)
    ```

    ```text
    error Field `relief_start`: 3 cells of shape `99/99/9999`, first at line 3, each of which has two possible meanings. Specify `format`.
    warning Field `relief_start`: 3 cells, first at line 5: the cells themselves determined the order of the dates, as in `13/04/2024`; specify `format` to confirm it.
    Start Date dd/MM/yyyy
    Coerces all 6 cells to `date`; without it, 3 were invalid and 3 had a warning.
    ```

=== "Command line"

    ```bash
    whyqd transform diagnose west_berkshire.crosswalk reliefs.data --propose
    ```

    ```text
    Error: Field `relief_start`: 3 cells of shape `99/99/9999`, first at line 3, each of which has two possible meanings. Specify `format`. [whyqd:two-readings]
    Warning: Field `relief_start`: 3 cells, first at line 5: the cells themselves determined the order of the dates, as in `13/04/2024`; specify `format` to confirm it. [whyqd:date-order-read]
    Proposed: `whyqd schema field SCHEMA "Start Date" --type date --format "dd/MM/yyyy"`. Coerces all 6 cells to `date`; without it, 3 were invalid and 3 had a warning.
    ```

=== "Agent"

    **It should report** what **whyqd** proposes, and the evidence for it, and ask whether you agree.

    **Check** the evidence. Half of these dates can only be day first. If the publisher writes them all in the same way,
    so are the rest, and you know whether that is likely.

It proposes the policy that the [source schema](source-schema.md#specify-how-values-are-written) step specified, and
the evidence for it: every date is valid as `dd/MM/yyyy`. If there is no evidence, or it is mixed, **whyqd** says so,
and proposes nothing.

Specify it, update the crosswalk's copy of the schema, and run the transform again:

=== "Python"

    ```python
    west_berkshire.fields.update(
        term={"name": "Start Date", "type": "date", "policy": {"format": "dd/MM/yyyy"}}
    )
    west_berkshire.save(path="west_berkshire.schema")
    crosswalk.set(schema_source=west_berkshire)
    crosswalk.save(path="west_berkshire.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=reliefs.get)
    transform.process()
    transform.save(path="west_berkshire.parquet")
    print(transform.data["relief_start"].to_list()[0], len(transform.report.findings))
    ```

    ```text
    2024-01-04 0
    ```

=== "Command line"

    ```bash
    whyqd schema field west_berkshire.schema "Start Date" --type date --format dd/MM/yyyy
    whyqd crosswalk set west_berkshire.crosswalk --source west_berkshire.schema
    whyqd transform run west_berkshire.crosswalk reliefs.data --output west_berkshire.parquet
    ```

    ```text
    6 rows, 3 columns.
    Field           Type    Rows filled
    ba_ref          string  6
    relief_start    date    6
    rateable_value  number  6
    Wrote west_berkshire.parquet.
    Wrote west_berkshire.transform.
    ```

=== "Agent"

    **Tell it** whether you agree, and why.

    **It should report** six rows, with no error and no warning.

The output has no `relief`, as no action creates it. West Berkshire uses codes of its own, such as `SBR3`, which need
mappings of their own.

## Next

[Validate and share](share.md) your output. For every parameter, see
[TransformDefinition](../api/transform.md), or `whyqd transform --help`.
