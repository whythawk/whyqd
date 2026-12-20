---
title: Quick start
summary: The whole workflow, once, on a file of four rows. From a spreadsheet to validated data in six steps.
authors:
  - Gavin Chait
tags: quick start, workflow, crosswalk, schema, transform
---
# Quick start

This is the whole of **whyqd** (/wɪkɪd/), once, on a very small file. It takes a few minutes. Each step links to the page
that explains it.

A council has published this list of the tax relief that businesses receive:

| Property Ref | Relief Type | Start Date | RV |
|---|---|---|---|
| 0000130842 | Small Business Relief | 13/04/2024 | 8,600 |
| 0000130850 | Retail Discount | 01/05/2024 | 12,250 |
| 0000130867 | Small Business Relief | 25/12/2024 | 9,900 |
| 0000130875 | | 02/01/2025 | 15,000 |

You need it to look like this, as does the data from every other council:

| ba_ref | relief | relief_start | rateable_value |
|---|---|---|---:|
| 0000130842 | small_business | 2024-04-13 | 8600 |
| 0000130850 | retail | 2024-05-01 | 12250 |
| 0000130867 | small_business | 2024-12-25 | 9900 |
| 0000130875 | | 2025-01-02 | 15000 |

!!! abstract "To follow the example"
    [Install **whyqd**](installation.md), and save these rows in a new folder, as `council.csv`:

    ```csv title="council.csv"
    Property Ref,Relief Type,Start Date,RV
    0000130842,Small Business Relief,13/04/2024,"8,600"
    0000130850,Retail Discount,01/05/2024,"12,250"
    0000130867,Small Business Relief,25/12/2024,"9,900"
    0000130875,,02/01/2025,"15,000"
    ```

## 1. Import the source data

[Import the file](workflow/import.md), as it is. Nothing in it is changed, now or later:

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="council.csv", mimetype="csv")
    datasource.save(path="council.data")
    ```

=== "Command line"

    ```bash
    whyqd source derive council.csv
    ```

    ```text
    File         Header  Lines  Index  Columns
    council.csv  line 1  2:5    0:3    A:D (4)
    Wrote council.data.
    ```

=== "Agent"

    **Tell it** everything at once, if you like, or one step at a time:

    > Use the whyqd command line. Read `whyqd guide` first, before you open any file.
    >
    > council.csv is a list of tax relief for businesses. I need four fields from it: the reference, the type of relief,
    > when it started, and the rateable value. Small Business Relief should be small_business, and Retail Discount should
    > be retail. Dates are day first, and the commas in RV are for thousands. Save it as council.parquet.

## 2. Describe it

[Derive a source schema](workflow/source-schema.md). Every field is text, until you specify something else. Here, a date
such as `01/05/2024` has two meanings, and so does `8,600`, so say how this council writes them:

=== "Python"

    ```python
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    schema_source.set(schema={"name": "council"})
    schema_source.fields.update(
        term={"name": "Start Date", "type": "date", "policy": {"format": "dd/MM/yyyy"}}
    )
    schema_source.fields.update(
        term={
            "name": "RV",
            "type": "number",
            "policy": {"format": {"decimalChar": ".", "groupChar": ","}},
        }
    )
    schema_source.fields.set_categories(name="Relief Type", terms=datasource.get_data())
    schema_source.save(path="council.schema")
    ```

=== "Command line"

    ```bash
    whyqd schema derive council.data
    whyqd schema field council.schema "Start Date" --type date --format dd/MM/yyyy
    whyqd schema field council.schema RV --type number --decimal-char . --group-char ,
    whyqd schema field council.schema "Relief Type" --categories-from council.data
    ```

=== "Agent"

    **Check** that it specified what you told it, and nothing that you did not.

The last line lists the terms in `Relief Type`, so that you can assign them.

## 3. Define what you need

[Define a destination schema](workflow/destination-schema.md). You do this once, and use it for every council:

=== "Python"

    ```python
    schema_destination = qd.SchemaDefinition(
        source={
            "name": "reliefs",
            "fields": [
                {"name": "ba_ref", "type": "string", "constraints": {"required": True}},
                {
                    "name": "relief",
                    "type": "string",
                    "constraints": {"enum": [{"name": "small_business"}, {"name": "retail"}]},
                },
                {"name": "relief_start", "type": "date"},
                {"name": "rateable_value", "type": "number"},
            ],
        }
    )
    schema_destination.save(path="reliefs.json")
    ```

=== "Command line"

    Write this in a text editor:

    ```json title="reliefs.json"
    {
      "formatVersion": "2.0",
      "name": "reliefs",
      "fields": [
        {"name": "ba_ref", "type": "string", "constraints": {"required": true}},
        {
          "name": "relief",
          "type": "string",
          "constraints": {"enum": [{"name": "small_business"}, {"name": "retail"}]}
        },
        {"name": "relief_start", "type": "date"},
        {"name": "rateable_value", "type": "number"}
      ]
    }
    ```

=== "Agent"

    **Check** the name and type of each field. This is the part that other people will see.

## 4. Write the crosswalk

[Write an action](workflow/crosswalk.md) for each thing that must happen. Read each as a sentence: *perform this action, to
create this destination field, from these source fields*:

=== "Python"

    ```python
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(
        crosswalk={"name": "council"},
        schema_source=schema_source,
        schema_destination=schema_destination,
    )
    crosswalk.actions.add_multi(
        terms=[
            "RENAME > 'ba_ref' < ['Property Ref']",
            "CATEGORISE > 'relief'::'small_business' < 'Relief Type'::['Small Business Relief']",
            "CATEGORISE > 'relief'::'retail' < 'Relief Type'::['Retail Discount']",
            "RENAME > 'relief_start' < ['Start Date']",
            "RENAME > 'rateable_value' < ['RV']",
        ]
    )
    crosswalk.save(path="council.crosswalk")
    ```

=== "Command line"

    ```bash
    whyqd crosswalk new --source council.schema --destination reliefs.json --output council.crosswalk
    whyqd crosswalk add council.crosswalk "RENAME > 'ba_ref' < ['Property Ref']"
    whyqd crosswalk add council.crosswalk "CATEGORISE > 'relief'::'small_business' < 'Relief Type'::['Small Business Relief']"
    whyqd crosswalk add council.crosswalk "CATEGORISE > 'relief'::'retail' < 'Relief Type'::['Retail Discount']"
    whyqd crosswalk add council.crosswalk "RENAME > 'relief_start' < ['Start Date']"
    whyqd crosswalk add council.crosswalk "RENAME > 'rateable_value' < ['RV']"
    ```

=== "Agent"

    **Ask it** to show you the crosswalk. Read it, as this is everything that will happen to your data.

There are [fifteen actions](actions/index.md), and many crosswalks need only these two.

## 5. Transform the data

[Run it](workflow/transform.md). The output conforms to your schema, or there is no output:

=== "Python"

    ```python
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    transform.save(path="council.parquet")
    for row in transform.data.rows():
        print(*row)
    ```

    ```text
    0000130842 small_business 2024-04-13 8600.0
    0000130850 retail 2024-05-01 12250.0
    0000130867 small_business 2024-12-25 9900.0
    0000130875 None 2025-01-02 15000.0
    ```

=== "Command line"

    ```bash
    whyqd transform run council.crosswalk council.data --output council.parquet
    ```

    ```text
    4 rows, 4 columns.
    Field           Type    Rows filled
    ba_ref          string  4
    relief          string  3
    relief_start    date    4
    rateable_value  number  4
    Wrote council.parquet.
    Wrote council.transform.
    ```

=== "Agent"

    **It should report** four rows, with a relief in three of them.

The reference has its zeros, the dates are dates, and the property with no relief still has none.

## 6. Validate it

The other file, `council.transform`, is a record of everything you did. Anyone who has it, the source, and the output can
[confirm](workflow/share.md) that one came from the other:

=== "Python"

    ```python
    validated = qd.TransformDefinition()
    print(
        validated.validate(
            transform="council.transform",
            data_destination="council.parquet",
            mimetype_destination="parquet",
        )
    )
    ```

    ```text
    True
    ```

=== "Command line"

    ```bash
    whyqd transform validate council.transform
    ```

    ```text
    The source, the actions, and the output `council.parquet` are those recorded.
    ```

=== "Agent"

    **Ask it** to validate the transform, and to show you what **whyqd** printed.

## And the next one

The code is relatively trivial. Where you need to spend time is in looking at your source data, and deciding what they
mean. [Data curation and management](strategies/curation.md) is about those decisions.

When this council publishes its next list, the crosswalk is already written. When another council does, the destination
schema is. [Reusing crosswalks and correspondences](strategies/reuse.md) describes how little is left to do.
