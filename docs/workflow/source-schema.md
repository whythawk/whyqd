---
title: Derive a source schema
summary: Describe the fields of your source data, how their values are written, and which terms they contain.
authors:
  - Gavin Chait
tags: workflow, schema, policy, categories, types
---
# Derive a source schema

In most cases, standardised schemas are developed *post-hoc*, after data have been in use for some time. This is simply
practical reality. It is often impossible to know what data you need to answer a research question until after you've
started trying to answer it.

So your source data arrive without a schema, and you derive one. A **source schema** describes the data as they are: a
field for each column, what its values mean, and how they are written. From here on you work with the schema, not the
data. A crosswalk written for a schema works on any source data that conform to it.

!!! abstract "To follow the examples"
    Save this file in the folder you used to [import source data](import.md), as `portsmouth.xlsx`. You also need
    `reliefs.data`, which you saved there.

    - [Business rates in Portsmouth](https://github.com/whythawk/whyqd/blob/da561b243ad1c112ad88b1cf6f137d7154fcabe6/tests/data/raw_E06000044_014_0.XLSX),
      published by Portsmouth City Council

## Derive the fields

Import the workbook, and derive a schema from it:

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="portsmouth.xlsx", mimetype="xlsx")
    datasource.save(path="portsmouth.data")
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    for field in schema_source.get.fields:
        print(field.name, field.dtype)
    ```

    ```text
    Property Reference Number string
    Primary Liable party name string
    Full Property Address string
    Current Relief Type string
    Account Start date string
    Current Relief Award Start Date string
    Current Rateable Value string
    ```

=== "Command line"

    ```bash
    whyqd source derive portsmouth.xlsx
    whyqd schema derive portsmouth.data
    whyqd schema show portsmouth.schema
    ```

    ```text
    Field                            Type    Required  Categories  Policy
    Property Reference Number        string
    Primary Liable party name        string
    Full Property Address            string
    Current Relief Type              string
    Account Start date               string
    Current Relief Award Start Date  string
    Current Rateable Value           string
    ```

=== "Agent"

    **Tell it** what the file is, and what each column means if its name does not say:

    > portsmouth.xlsx is a list of business premises in Portsmouth, and the tax relief each one gets. A property can be
    > on several rows. The rateable value is in pounds.

    **It should report** seven fields, all of them text.

    **Check** that the names are the ones in the spreadsheet. The agent should not have changed or tidied any of them.

Every field is text. That is enough for many source schemas, as text preserves whatever the publisher wrote, even where
a column contains a mix of types. The [destination schema](destination-schema.md) defines what the values must become.

Change a source field only if a crosswalk needs to know more about it. There are two reasons to: its terms are
categories, or its values are written in a way that has more than one meaning.

## Derive the categories

`Current Relief Type` contains a few terms, repeated over 3,421 rows. To assign those terms to the terms you want, the
schema must list them. Derive them from the data:

=== "Python"

    ```python
    schema_source.fields.set_categories(name="Current Relief Type", terms=datasource.get_data())
    for category in schema_source.fields.get(name="Current Relief Type").constraints.category:
        print(category.name)
    schema_source.set(schema={"name": "portsmouth"})
    schema_source.save(path="portsmouth.schema")
    ```

    ```text
    Retail Discount
    Small Business Relief England
    Mandatory
    Empty Property Rate Non-Industrial
    Empty Property Rate Industrial
    Supporting Small Business Relief
    Sports Club (Registered CASC)
    Sbre Extension For 12 Months
    Empty Property Rate Charitable
    ```

=== "Command line"

    ```bash
    whyqd schema field portsmouth.schema "Current Relief Type" --categories-from portsmouth.data
    whyqd schema field portsmouth.schema "Current Relief Type" --categories
    ```

    ```text
    Current Relief Type
      type: string
      title: Current Relief Type
      categories: 9: Retail Discount, Small Business Relief England, Mandatory, Empty Property Rate Non-Industrial, Empty Property Rate Industrial, Supporting Small Business Relief, Sports Club (Registered CASC), Sbre Extension For 12 Months, Empty Property Rate Charitable
    ```

    Only the second command prints the terms, as they are cells of your data.

=== "Agent"

    **Tell it** which columns contain categories:

    > The type of relief is a category. How many different ones are there?

    **It should report** nine. It can count them without reading them. To see them, ask for the list, and remember that
    it then reads those cells too.

    **Check** for a term that appears twice in different spellings, and tell the agent whether they are the same.

You do not need to use every term, but every term in the column must be in the schema.

!!! tip "Strategy"
    If all you need to know is whether a column has a value, such as a date that means a property is empty, do not list
    its values. Derive `True` and `False` instead, with `as_bool=True`, or `--categories-as-boolean` at the command line.

!!! warning "Specify the type first"
    In a text field, anything but a blank is a value, so `0`, `N`, and `-` are all `True`, and nothing warns you. Before
    you derive `True` and `False`, specify what the column contains: a `number`, a `date`, or a `boolean` with its
    format, such as `Y|N`. A zero in a number field, or an `N` in that boolean field, is then `False`, and anything that
    does not belong in the column is an error.

## Specify how values are written

The reliefs from West Berkshire Council, which you imported in the last step, have these dates: `13/04/2024`,
`25/12/2024`, and `04/01/2024`. The first two can only be day first. The third is 4 January or 1 April, and nothing in
the cell tells you which.

**whyqd** does not guess. A value with only one possible meaning is coerced, with a warning. One with two is an error,
until you specify a **policy** for its field, which defines how its text is coerced to its type:

=== "Python"

    ```python
    reliefs = qd.DataSourceDefinition(source="reliefs.data")
    schema_reliefs = qd.SchemaDefinition()
    schema_reliefs.derive_model(data=reliefs.get)
    schema_reliefs.set(schema={"name": "reliefs", "missingValues": ["N/A"]})
    schema_reliefs.fields.update(
        term={"name": "Start Date", "type": "date", "policy": {"format": "dd/MM/yyyy"}}
    )
    schema_reliefs.save(path="reliefs.schema")
    ```

=== "Command line"

    ```bash
    whyqd schema derive reliefs.data
    whyqd schema set reliefs.schema --missing-value N/A
    whyqd schema field reliefs.schema "Start Date" --type date --format dd/MM/yyyy
    whyqd schema show reliefs.schema
    ```

    ```text
    Field             Type    Required  Categories  Policy
    Propref           string
    Property Address  string
    Ret Code          string
    R/V               string
    Start Date        date                          {"format": "dd/MM/yyyy"}
    Contact           string
    Missing values: "N/A"
    ```

=== "Agent"

    **Tell it** what you know of how the publisher writes things, and how you know:

    > Dates in the West Berkshire file are day first. They're a British council, and one of them is 25/12/2024. Where
    > it says N/A, there's no value.

    **It should report** the field it changed, and to what.

    **Check** a date you can confirm from somewhere else, such as the council's website. If the agent has chosen the
    order of a date by itself, ask for its evidence.

That schema also specifies `N/A` as a **missing value**: text that means there is no value. There could be a variety of
these, such as `..` or `-`.

Find the policy for what you see. In Python, each is a field's `policy`:

| The text | Type | Python | Command line |
|---|---|---|---|
| `31/12/2024` | `date` | `{"format": "dd/MM/yyyy"}` | `--format dd/MM/yyyy` |
| `31 Dez 24` | `date` | `{"format": "d MMM yy", "rules": {"language": "de", "yearStart": 1950}}` | `--format "d MMM yy" --language de --year-start 1950` |
| `1.234,50` | `number` | `{"format": {"decimalChar": ",", "groupChar": "."}}` | `--decimal-char , --group-char .` |
| `£1,200` | `number` | `{"format": {"decimalChar": ".", "groupChar": ","}, "rules": {"currency": ["£"]}}` | `--decimal-char . --group-char , --currency-mark £` |
| `(500)`, for a negative number | `number` | `{"rules": {"negative": ["(x)"]}}` | `--negative "(x)"` |
| `5%` | `number` | `{"rules": {"percent": "%"}}` | `--percent %` |
| `Y` or `N` | `boolean` | `{"format": "Y|N"}` | `--format "Y|N"` |

You do not have to find them all now. When you [transform](transform.md#find-out-what-to-specify) the data, **whyqd** reports every value it cannot coerce, and proposes a policy if there is evidence for one.
[How a cell is read as its type](../strategies/reading.md) describes every rule.

## Next

[Define a destination schema](destination-schema.md), which your data must conform to. For every parameter, see
[SchemaDefinition](../api/schema.md) and [Fields](../api/field.md), or `whyqd schema field --help`.
