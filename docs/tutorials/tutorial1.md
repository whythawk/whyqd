---
title: Tutorial 1 - Aligning multiple sources of local government data to a single schema
summary: Transform three sheets of business rates data, each with its own columns and terms, to one schema, and combine them into a history of each property.
authors:
  - Gavin Chait
tags: wrangling, crosswalks, curation, tutorial
---
# Tutorial 1: Aligning multiple sources of local government data from a many-headed Excel spreadsheet to a single schema

**whyqd** (/wɪkɪd/) was developed to solve a daily, grinding need. This tutorial is based on a real-world problem.

!!! abstract "Learning outcomes"
    - Develop and apply a transformation strategy
    - Design and create a standardised destination schema
    - Derive a source schema and a crosswalk for each of several sheets
    - Decide what a publisher's terms mean, and record what you don't know
    - Combine, cite, and validate the results

    The source data are from
    [Portsmouth City Council](https://www.portsmouth.gov.uk/ext/business/running-a-business/business-rates-foi-requests).
    Save [this copy](https://github.com/whythawk/whyqd/blob/da561b243ad1c112ad88b1cf6f137d7154fcabe6/tests/data/raw_multi_E06000044_014.xlsx)
    in a folder of its own, as `rates.xlsx`.

## Background

Our [openLocal.uk](https://openlocal.uk) project is a quarterly-updated commercial location database, aggregating open
data on vacancies, rental valuations, rates and ratepayers, into an integrated time-series database of individual
retail, industrial, office and leisure business units.

Every three months, we import about 300 very messy spreadsheets from local authorities across the UK. These need to be
restructured to conform to a single schema, including redefining whatever weird terms they use to describe categorical
data, and only then can we begin the automated process of cleaning and validation.

Our work is mainly used by researchers and the UK government but, during COVID in 2020-21, these data took on political
and economic heft when they were part of the research base informing impact assessment for the various lockdowns and
the economic recovery afterwards.

[Levelling Up](https://commonslibrary.parliament.uk/which-areas-have-benefited-from-the-levelling-up-fund/) awarded
almost £4 billion to projects across the UK. But for some to get, others had their requests refused.

The rejected began to aggressively question the entire evidence supporting the allocation, and openLocal was targeted.
The strategy and approach presented here made it straightforward for us to demonstrate how we ensure
[data probity](../concepts/probity.md). We
[wrote up our methods](https://github.com/whythawk/barnsley-location-data-review).

Curation makes your workflow more efficient, but it can also keep you out of legal peril.

## Strategy

!!! tip "Strategy"
    Our objective is a sequential event-based data series, capturing everything that happened for every commercial
    address in a particular source authority. Since multiple things can happen on a single date which may be presented
    in an ambiguous way from the source, we may end up "losing" some data but as long as we can recover information
    from the sequence, we're good.

Our source data can be in any tabular format. There are no common rates data management systems, no agreed schema or
terminology, and high staff turnover means change in data structure from the same sources between releases.

Given this diversity, we have a single **acceptance criterion** to include a source in an update process: it **must**
include a field for the data we use as a **foreign key** for cross-data merging. It doesn't matter if it's in poor
quality, but it must be there.

We also need a single **destination schema** which is common across the project.

If we're really lucky, our data sources don't change their definitions or structure from release-to-release and we can
[reuse our crosswalks](../strategies/reuse.md). In our experience that is like searching for unicorns.

## 1. Import the source data

Portsmouth's data are reasonably well-structured:

![Semi-ideal primary source data](../images/ideal-primary-data.png)

However, once you import them you'll discover a slight hiccough:

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="rates.xlsx", mimetype="xlsx")
    for sheet in datasource.get:
        print(sheet.dialect.sheet, sheet.index, "rows,", len(sheet.columns), "columns")
    ```

    ```text
    Report1 3421 rows, 7 columns
    Report2 447 rows, 6 columns
    Report3 5331 rows, 5 columns
    ```

=== "Command line"

    ```bash
    whyqd source derive rates.xlsx
    ```

    ```text
    Error: `rates.xlsx` has 3 sheets: `Report1`, `Report2`, `Report3`. Specify one as `sheet`. [whyqd:sheet-several]
    Sheet    Header  Rows    Index   Columns
    Report1  row 1   2:3422  0:3420  A:G (7)
    Report2  row 1   2:448   0:446   A:F (6)
    Report3  row 1   2:5332  0:5330  A:E (5)
    ```

=== "Agent"

    **Tell it** what you are collecting, what you need at the end, and what you know about the file:

    > Use the whyqd command line. Read `whyqd guide` first, before you open any file.
    >
    > I'm collecting business rates data from every council, to build a history of who occupied each property and when
    > it was empty. rates.xlsx is from Portsmouth. It has three sheets, and I think they're different lists. Every one
    > of them must have the council's reference for the property, or I can't use it. Start by telling me what columns
    > each one has.

    **It should report** the three sheets, with the columns of each. The agent works at the command line, so ask it to
    show you what **whyqd** printed. It should look like the output in the **Command line** tab, here and at every step.

    Before a step that shows it cells of your data, it should tell you that they are sent to its model's provider, and
    [ask you first](../installation.md#through-an-agent).

    **Check** that it found all three, and that each has a reference.

It's an Excel file with three tabs, and each has a different set of columns:

| Sheet | Lists | Property reference | Dates |
|---|---|---|---|
| `Report1` | Properties with a relief, and its type | `Property Reference Number` | When the account started, and when the relief was awarded |
| `Report2` | Properties with an exemption, and its code | `Property Reference Number` | When the exemption started |
| `Report3` | Ratepayers' accounts | `Property ref no` | When the account started |

There **is** a foreign key in each, so they meet our acceptance criterion. But there is no common source schema, so you
don't have *one* transformation. You need to do three.

Import each sheet as a data source of its own, and [cite its publisher](../workflow/share.md#cite-the-source-and-your-work),
so that every transform of it has the citation too:

=== "Python"

    ```python
    SHEETS = ["Report1", "Report2", "Report3"]
    datasources = {}
    for sheet in SHEETS:
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source="rates.xlsx", mimetype="xlsx", sheet=sheet)
        datasource.set_citation(
            citation={
                "author": "Portsmouth City Council",
                "title": "Business rates in Portsmouth",
                "url": "https://www.portsmouth.gov.uk/ext/business/running-a-business/business-rates-foi-requests",
            }
        )
        datasource.save(path=f"{sheet}.data")
        datasources[sheet] = datasource
    ```

=== "Command line"

    ```bash
    whyqd source derive rates.xlsx --sheet Report1 --output Report1.data
    whyqd source derive rates.xlsx --sheet Report2 --output Report2.data
    whyqd source derive rates.xlsx --sheet Report3 --output Report3.data
    whyqd cite Report1.data --author "Portsmouth City Council" --title "Business rates in Portsmouth" --url https://www.portsmouth.gov.uk/ext/business/running-a-business/business-rates-foi-requests
    whyqd cite Report2.data --author "Portsmouth City Council" --title "Business rates in Portsmouth" --url https://www.portsmouth.gov.uk/ext/business/running-a-business/business-rates-foi-requests
    whyqd cite Report3.data --author "Portsmouth City Council" --title "Business rates in Portsmouth" --url https://www.portsmouth.gov.uk/ext/business/running-a-business/business-rates-foi-requests
    ```

=== "Agent"

    **Tell it** to import all three, each on its own, and who published them. Give it the address of the page you
    downloaded them from, so that it does not have to guess.

## 2. Derive the source schemas

Two of the sheets have a column of categorical data: the type of relief, and the code for an exemption. Your crosswalk
will assign those terms, so [derive them](../workflow/source-schema.md) from the data as each field's categories:

=== "Python"

    ```python
    CATEGORIES = {"Report1": "Current Relief Type", "Report2": "Current Property Exemption Code"}
    schemas = {}
    for sheet in SHEETS:
        schema_source = qd.SchemaDefinition()
        schema_source.derive_model(data=datasources[sheet].get)
        if sheet in CATEGORIES:
            schema_source.fields.set_categories(
                name=CATEGORIES[sheet], terms=datasources[sheet].get_data()
            )
            terms = schema_source.fields.get(name=CATEGORIES[sheet]).constraints.category
            print(sheet, [term.name for term in terms])
        schema_source.save(path=f"{sheet}.schema")
        schemas[sheet] = schema_source
    ```

=== "Command line"

    ```bash
    whyqd schema derive Report1.data
    whyqd schema derive Report2.data
    whyqd schema derive Report3.data
    whyqd schema field Report1.schema "Current Relief Type" --categories-from Report1.data
    whyqd schema field Report2.schema "Current Property Exemption Code" --categories-from Report2.data
    whyqd schema field Report2.schema "Current Property Exemption Code" --categories
    ```

    ```text
    Current Property Exemption Code
      type: string
      title: Current Property Exemption Code
      categories: 16: LOW RV, INDUSTRIAL, EPRI, ANCIENT, LISTED, EPRN, VOID, LIQUIDATE, EPCH, LAND, ADMIN, C, LA ACTION, DECEASED, PROHIBITED, BANKRUPT
    ```

=== "Agent"

    **Ask it** to list the types of relief, and the exemption codes, since you will have to decide what each one means.
    These are cells of the data.

    **It should report** nine types of relief, and sixteen codes.

There are nine types of relief, which are more or less in English, and sixteen exemption codes, which are not.

## 3. Define the destination schema

This is one row that we want:

| la_code   | ba_ref       | prop_ba_rates | occupant_name                 | postcode                       | occupation_state | occupation_state_date | occupation_state_reliefs |
|:----------|:-------------|--------------:|:------------------------------|:-------------------------------|:-----------------|:----------------------|:-------------------------|
| E06000044 | 177500058410 |         26500 | Legal & General Property Part… | Unit 12, Admiral Park, Airport… | false            | 2019-09-13            | [vacancy]                |

Each row is an event: on this date, this property was in this state. [Define a destination
schema](../workflow/destination-schema.md) describes the choices. Two of the fields need care here:

- `occupation_state` is a `boolean`. It is `true` if the property is occupied, and `false` if it is vacant. Getting
  booleans the wrong way round is a frustratingly common curation error, so say which is which in the description.
- `occupation_state_reliefs` is a `list`, as a property can have several reliefs at once. Its categories are derived
  from the official [business rates reliefs](https://www.gov.uk/apply-for-business-rate-relief).

=== "Python"

    ```python
    required = {"required": True}
    RELIEFS = [
        "small_business", "rural", "charity", "enterprise_zone", "vacancy", "hardship",
        "retail", "discretionary", "exempt", "transitional", "other",
    ]
    schema_destination = qd.SchemaDefinition()
    schema_destination.set(
        schema={
            "name": "occupation",
            "title": "UK ratepayer data",
            "description": "Structural metadata target for messy data from the 348 local authorities in England & Wales.",
        }
    )
    schema_destination.fields.add_multi(
        terms=[
            {
                "name": "la_code",
                "type": "string",
                "description": "Standard code for the local authority.",
                "constraints": required,
            },
            {
                "name": "ba_ref",
                "type": "string",
                "description": "The authority's reference for the property. There may be several rows, for its history.",
                "constraints": required,
            },
            {
                "name": "prop_ba_rates",
                "type": "number",
                "description": "The property's rateable value.",
            },
            {
                "name": "occupant_name",
                "type": "string",
                "description": "Name of the ratepayer.",
            },
            {
                "name": "postcode",
                "type": "string",
                "description": "Full address or postcode of the property.",
            },
            {
                "name": "occupation_state",
                "type": "boolean",
                "description": "True if occupied, false if vacant, and no value if the source does not state which.",
            },
            {
                "name": "occupation_state_date",
                "type": "date",
                "description": "When the state started.",
                "constraints": required,
            },
            {
                "name": "occupation_state_reliefs",
                "type": "list",
                "description": "The reliefs and exemptions awarded.",
                "constraints": {"enum": [{"name": relief} for relief in RELIEFS]},
            },
        ]
    )
    schema_destination.save(path="occupation.json")
    ```

=== "Command line"

    ```json title="occupation.json"
    {
      "formatVersion": "2.0",
      "name": "occupation",
      "title": "UK ratepayer data",
      "description": "Structural metadata target for messy data from the 348 local authorities in England & Wales.",
      "fields": [
        {
          "name": "la_code",
          "type": "string",
          "description": "Standard code for the local authority.",
          "constraints": {"required": true}
        },
        {
          "name": "ba_ref",
          "type": "string",
          "description": "The authority's reference for the property. There may be several rows, for its history.",
          "constraints": {"required": true}
        },
        {
          "name": "prop_ba_rates",
          "type": "number",
          "description": "The property's rateable value."
        },
        {
          "name": "occupant_name",
          "type": "string",
          "description": "Name of the ratepayer."
        },
        {
          "name": "postcode",
          "type": "string",
          "description": "Full address or postcode of the property."
        },
        {
          "name": "occupation_state",
          "type": "boolean",
          "description": "True if occupied, false if vacant, and no value if the source does not state which."
        },
        {
          "name": "occupation_state_date",
          "type": "date",
          "description": "When the state started.",
          "constraints": {"required": true}
        },
        {
          "name": "occupation_state_reliefs",
          "type": "list",
          "description": "The reliefs and exemptions awarded.",
          "constraints": {
            "enum": [
              {"name": "small_business"},
              {"name": "rural"},
              {"name": "charity"},
              {"name": "enterprise_zone"},
              {"name": "vacancy"},
              {"name": "hardship"},
              {"name": "retail"},
              {"name": "discretionary"},
              {"name": "exempt"},
              {"name": "transitional"},
              {"name": "other"}
            ]
          }
        }
      ]
    }
    ```

    ```bash
    whyqd schema show occupation.json
    ```

    ```text
    Field                     Type     Required  Categories  Policy
    la_code                   string   yes
    ba_ref                    string   yes
    prop_ba_rates             number
    occupant_name             string
    postcode                  string
    occupation_state          boolean
    occupation_state_date     date     yes
    occupation_state_reliefs  list               11
    ```

=== "Agent"

    **Tell it** what a row is, and what must always be there:

    > Each row is something that happened to a property on a date. I need the council's code, its reference for the
    > property, the date, the rateable value, who pays, and the address. I also need to know if it's occupied or empty,
    > and which reliefs it has, as there can be more than one. The council's code, the reference, and the date must
    > always be there. If the source doesn't say whether it's occupied, leave that blank. Don't guess.

    **It should report** a schema for you to review.

    **Check** the field for occupied or empty. Ask it what `true` means.

This schema is for all 300 councils, and not only this one. You define it once.

## 4. Define the crosswalks

Portsmouth has the [census code `E06000044`](https://www.ons.gov.uk/geography/local-authority/E06000044), which we use
as an additional foreign key. No sheet contains it, so [`NEW`](../actions/new.md) adds it to every row. Most of the rest
are a change of name.

!!! abstract "Save the actions"
    Write each crosswalk's actions in a text editor, with one script on each line. They are the same however you work:

    ```text title="Report1.txt"
    NEW > 'la_code' < ['E06000044']
    RENAME > 'ba_ref' < ['Property Reference Number']
    RENAME > 'prop_ba_rates' < ['Current Rateable Value']
    RENAME > 'occupant_name' < ['Primary Liable party name']
    RENAME > 'postcode' < ['Full Property Address']
    CATEGORISE > 'occupation_state'::False < 'Current Relief Type'::['Empty Property Rate Non-Industrial', 'Empty Property Rate Industrial', 'Empty Property Rate Charitable']
    CATEGORISE > 'occupation_state_reliefs'::'small_business' < 'Current Relief Type'::['Small Business Relief England', 'Sbre Extension For 12 Months', 'Supporting Small Business Relief']
    CATEGORISE > 'occupation_state_reliefs'::'vacancy' < 'Current Relief Type'::['Empty Property Rate Non-Industrial', 'Empty Property Rate Industrial', 'Empty Property Rate Charitable']
    CATEGORISE > 'occupation_state_reliefs'::'retail' < 'Current Relief Type'::['Retail Discount']
    CATEGORISE > 'occupation_state_reliefs'::'charity' < 'Current Relief Type'::['Mandatory']
    CATEGORISE > 'occupation_state_reliefs'::'other' < 'Current Relief Type'::['Sports Club (Registered CASC)']
    SELECT_NEWEST > 'occupation_state_date' < ['Current Relief Award Start Date' + 'Current Relief Award Start Date', 'Account Start date' + 'Account Start date']
    ```

    ```text title="Report2.txt"
    NEW > 'la_code' < ['E06000044']
    RENAME > 'ba_ref' < ['Property Reference Number']
    RENAME > 'prop_ba_rates' < ['Current Rateable Value']
    RENAME > 'occupant_name' < ['Primary Liable party name']
    RENAME > 'postcode' < ['Full Property Address']
    CATEGORISE > 'occupation_state'::False < 'Current Property Exemption Code'::['EPRN', 'EPRI', 'VOID', 'EPCH', 'LIQUIDATE', 'DECEASED', 'PROHIBITED', 'BANKRUPT']
    CATEGORISE > 'occupation_state_reliefs'::'enterprise_zone' < 'Current Property Exemption Code'::['INDUSTRIAL']
    CATEGORISE > 'occupation_state_reliefs'::'vacancy' < 'Current Property Exemption Code'::['EPRN', 'EPRI', 'VOID', 'EPCH', 'LIQUIDATE', 'DECEASED', 'PROHIBITED', 'BANKRUPT']
    CATEGORISE > 'occupation_state_reliefs'::'exempt' < 'Current Property Exemption Code'::['C', 'LOW RV', 'LAND']
    RENAME > 'occupation_state_date' < ['Current Prop Exemption Start Date']
    ```

    ```text title="Report3.txt"
    NEW > 'la_code' < ['E06000044']
    RENAME > 'ba_ref' < ['Property ref no']
    RENAME > 'prop_ba_rates' < ['Current Rateable Value']
    RENAME > 'occupant_name' < ['Primary Liable party name']
    RENAME > 'postcode' < ['Full Property Address']
    RENAME > 'occupation_state_date' < ['Account Start date']
    ```

Each reads as a sentence: *perform this action, to create this destination field, from these source fields*. Three
of the decisions in them need explaining.

### Which date?

`Report1` has two: when the ratepayer became responsible for the account, and when a relief was awarded. They may be the
same day, or years apart, and we get both on each row. How to choose which is relevant?

We want the most recent thing that happened, so [`SELECT_NEWEST`](../actions/select_newest.md) compares them, and
selects the later. Each of its sources is a pair, `'source_field' + 'date_field'`: it compares the second, and uses the
value of the first. Here we want the date itself, so both are the same field.

### Is it empty?

[`CATEGORISE`](../actions/categorise.md) assigns source terms to a destination term:

```text
CATEGORISE > 'destination_field'::'destination_term' < 'source_field'::['source_term', 'source_term']
```

A property with empty property relief is vacant, so its `occupation_state` is `False`. **Nothing here assigns `True`.**
A property with small business relief is probably occupied, but the council doesn't say so, and a blank is honest about
that. You can always infer it later. You can't undo it if you infer it here, and forget.

`occupation_state_reliefs` is a list, with an item for each action that assigns to it, and a blank item for each that
doesn't apply to that row.

### What does `Mandatory` mean?

A council must award some reliefs, and may choose to award others. `Mandatory` describes the first group, and not who
the relief is for. Charities are entitled to one, and no other term here is for them, so we've assigned it to `charity`,
supposing that we asked the council, and it confirmed that. In your own work, don't suppose. Ask, and [record the
answer](../workflow/crosswalk.md#write-the-actions) as the action's reason.

You may well disagree with these decisions, and that is the point of writing them down. We've used very few lines, and
anyone can read them.

=== "Python"

    ```python
    from pathlib import Path

    crosswalks = {}
    for sheet in SHEETS:
        crosswalk = qd.CrosswalkDefinition()
        crosswalk.set(schema_source=schemas[sheet], schema_destination=schema_destination)
        crosswalk.actions.add_multi(terms=Path(f"{sheet}.txt").read_text().splitlines())
        crosswalk.save(path=f"{sheet}.crosswalk")
        print(sheet, crosswalk.validate(data_source=datasources[sheet].get))
        crosswalks[sheet] = crosswalk
    ```

    ```text
    Report1 True
    Report2 True
    Report3 True
    ```

=== "Command line"

    ```bash
    whyqd crosswalk new --source Report1.schema --destination occupation.json --output Report1.crosswalk
    whyqd crosswalk new --source Report2.schema --destination occupation.json --output Report2.crosswalk
    whyqd crosswalk new --source Report3.schema --destination occupation.json --output Report3.crosswalk
    whyqd crosswalk add Report1.crosswalk --file Report1.txt
    whyqd crosswalk add Report2.crosswalk --file Report2.txt
    whyqd crosswalk add Report3.crosswalk --file Report3.txt
    whyqd crosswalk validate Report1.crosswalk --data Report1.data
    whyqd crosswalk validate Report2.crosswalk --data Report2.data
    whyqd crosswalk validate Report3.crosswalk --data Report3.data
    ```

    ```text
    `report3` is valid: 6 actions.
    ```

=== "Agent"

    **Tell it** what the terms mean to you, and which you don't know:

    > Anything that says empty property is vacant, and so are the EPR codes. VOID, liquidated, bankrupt, deceased, and
    > prohibited are vacant too. Don't mark anything as occupied. If there are two dates, use the later one. I'm not
    > sure about all of these codes, so list any you don't know, and show me each crosswalk before you run it.

    **It should report** a crosswalk for each sheet, and any code it has not assigned. It may suggest what the codes
    mean. Ask how it knows.

    **Check** every term. An agent can write these actions far faster than you can, but only you, or the council, can
    say whether `C` is an exemption.

## 5. Transform the source data

After this, it all comes together very quickly:

=== "Python"

    ```python
    transforms = {}
    for sheet in SHEETS:
        transform = qd.TransformDefinition(
            crosswalk=crosswalks[sheet], data_source=datasources[sheet].get
        )
        transform.process()
        transform.save(path=f"{sheet}.parquet")
        print(sheet, transform.data.shape, [finding.code for finding in transform.report.findings])
        transforms[sheet] = transform
    reliefs = transforms["Report2"].data["occupation_state_reliefs"]
    filled = reliefs.list.drop_nulls().list.len() > 0
    print(filled.sum(), "of", len(reliefs), "in Report2 have a relief")
    ```

    ```text
    Report1 (3421, 8) ['stored-as-other-type']
    Report2 (447, 8) []
    Report3 (5331, 6) []
    420 of 447 in Report2 have a relief
    ```

=== "Command line"

    ```bash
    whyqd transform run Report1.crosswalk Report1.data --output Report1.parquet
    whyqd transform run Report3.crosswalk Report3.data --output Report3.parquet
    whyqd transform run Report2.crosswalk Report2.data --output Report2.parquet
    ```

    ```text
    447 rows, 8 columns.
    Field                     Type     Rows filled
    la_code                   string   447
    ba_ref                    string   447
    prop_ba_rates             number   447
    occupant_name             string   439
    postcode                  string   447
    occupation_state          boolean  249
    occupation_state_date     date     447
    occupation_state_reliefs  list     420
    Wrote Report2.parquet.
    Wrote Report2.transform.
    ```

=== "Agent"

    **Tell it** to go ahead, once you agree with all three.

    **It should report** how many rows have a value in each field, and one warning, about `Report1`.

    **Check** the rows against each sheet, and ask about any field that is not filled where you expected it to be.

There is a warning for `Report1`, [`stored-as-other-type`](../codes/types.md#stored-as-other-type): the workbook stores
11 of its references as numbers, and the rest as text. Excel may have converted them, and any that began with a zero
would have lost it.

**`Report2` has no warning, and is still incomplete.** Every one of its rows has an exemption code, yet only 420 of 447
have a relief. The other 27 have one of the four codes that no action assigns: `LISTED`, `ADMIN`, `LA ACTION`, and
`ANCIENT`. **whyqd** knows of these codes, as they are in the source schema, and leaving a term out is a decision you
are allowed to make. So always compare the number of rows filled with the number you expect. We left these out on
purpose, as we would ask the council first.

## 6. Combine the results

Each output conforms to the same schema, so you can put them together, in whatever software you use:

=== "Python"

    ```python
    import polars as pl

    history = pl.concat(
        [pl.read_parquet(f"{sheet}.parquet") for sheet in SHEETS], how="diagonal"
    ).sort("ba_ref", "occupation_state_date")
    print(len(history), "rows,", history["ba_ref"].n_unique(), "properties")
    events = history.filter(ba_ref="177500102210")
    for event in events.select("occupation_state_date", "occupation_state").unique(maintain_order=True).rows():
        print(*event)
    ```

    ```text
    9199 rows, 5876 properties
    2013-06-28 None
    2019-06-01 False
    ```

    `Report3` has no reliefs, so its output has two fewer columns. `diagonal` leaves them blank.

=== "Command line"

    **whyqd** transforms one source to one destination, so it has no command to combine them. The three Parquet files
    have the same field names and types, and most data software can read them as one table. The **Python** tab does it
    with [Polars](https://docs.pola.rs/).

=== "Agent"

    **Tell it** what you want to know, such as how many properties there are, and what happened to one of them.

    **It should report** 9,199 rows, for 5,876 properties.

    **Check** how it combined them. This is no longer **whyqd**, so there is no record of it unless you ask for one. If
    you will need it again, have it saved as a script.

The same property may be on all three sheets. Property `177500102210` is, and together they are its history: somebody
became responsible for it in June 2013, and it was empty from June 2019. `Report1` and `Report2` agree about that, which
is a small piece of evidence that we have understood both of them.

This is the sequential, event-based data series we wanted. When the next quarter's file arrives, its events go on the
end.

## 7. Validate, and share

=== "Python"

    ```python
    for sheet in SHEETS:
        validated = qd.TransformDefinition()
        print(
            validated.validate(
                transform=f"{sheet}.transform",
                data_destination=f"{sheet}.parquet",
                mimetype_destination="parquet",
            )
        )
    ```

    ```text
    True
    True
    True
    ```

=== "Command line"

    ```bash
    whyqd transform validate Report1.transform
    whyqd transform validate Report2.transform
    whyqd transform validate Report3.transform
    ```

    ```text
    The source, the actions, and the output `Report3.parquet` are those recorded.
    ```

=== "Agent"

    **Ask it** to validate all three, and to save what you decided about each term, and what you still need to ask the
    council.

    **It should report** that the source, the actions, and the output of each are those recorded.

This performs each crosswalk again, and compares the result with the output you saved.

Despite all this activity, you've made no changes to the source data. Everything you've done has been about documenting
a process, and that process is the only thing that produced your output. When somebody questions it, as they questioned
ours, you can show them every step.

Research-based data scientists are not always treated well in the research community. Data are hoarded by researchers,
which also means that the people who produced that data don't get referenced or recognised. You have cited the council.
[Cite your own work](../workflow/share.md#cite-the-source-and-your-work) too, before you share it.

## Extending the tutorial

There are three source schemas, but these share a fair number of common fields. They're not ambiguous, either. The
spelling and definitions are identical. You could merge these into one, so that any of the sheets could use a single
source schema. You could even work out a way to add the actions that are specific to each source algorithmically.

You could also move the reliefs into a [term list](../workflow/destination-schema.md#define-the-terms), and map each
council's terms to it in a [correspondence](../workflow/correspondence.md), so that you only decide what `Mandatory`
means once.

This is left to you as an exercise.
