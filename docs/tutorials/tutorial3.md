---
title: Tutorial 3 - Wrangling Cthulhu data without losing your mind
summary: Transform a spreadsheet designed for presentation, with merged headers and headings inside its data, in two crosswalks that anyone can read.
authors:
  - Gavin Chait
tags: wrangling, crosswalks, curation, tutorial
---
# Tutorial 3: Wrangling Cthulhu data without losing your mind

**whyqd** (/wɪkɪd/) should help you perform crosswalks on any source data. Your challenge is identifying an appropriate
strategy.

!!! abstract "Learning outcomes"
    - Develop techniques for assessing complex source data structure
    - Explain and describe reproducible crosswalks for complex data transformation
    - Perform staged pivot-based crosswalks, and validate a schema-compliant output

    The source data are from the
    [Human Development Report 2007 - 2008](https://github.com/whythawk/data-wrangling-and-validation/tree/master/data/lesson-spreadsheet).
    These data are long lost from the internet, and I maintain a repository for educational use. Save
    [this copy](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/HDR-2007-2008-Table-03.xlsx)
    in a folder of its own, as `hdr.xlsx`.

## Background

!!! quote
    In 1990 the first [Human Development Report](http://www.hdr.undp.org/) introduced a new
    approach for advancing human wellbeing. Human development – or the human development approach - is
    about expanding the richness of human life, rather than simply the richness of the economy in which
    human beings live. It is an approach that is focused on people and their opportunities and choices.

For years I've taught an introductory [Data wrangling & validation](https://github.com/whythawk/data-wrangling-and-validation)
course using the same training data-series: the *Human Development Index report of 2007 - 2008* released by the UNDP as
part of the *Millennium Development Goals*.

The 2007-8 HDI report was listed as a series of about 50 spreadsheets, each dataset aligned with the objectives of the
[Millennium Development Goals](https://www.un.org/millenniumgoals/). These supporting information were used to track
countries meeting the MDG targets.

These days it's a slick affair with beautifully-prepared open data in a standardised format. Back then open data was
in its infancy, and these data were a constantly-changing mess of non-standard Excel spreadsheets.

![UNDP Human Development Index 2007-2008](../images/undp-hdi-2007-8.jpg)

*UNDP Human Development Index 2007-2008: a beautiful example of messy data.*

If you wanted to do any analysis on these data you first had to set about rebuilding these spreadsheets into a single
database aligned to a common schema.

The longer you spend with it, the worse it gets. Teaching data curators in countries around the world the importance of
open standards and well-structured machine-readable data is brought home when seeing this and experiencing how difficult
it is to work with.

They're a great educational resource, demonstrating that even well-resourced organisations with technically astute
staff are capable of travesties of data curation.

## Strategy

!!! tip "Strategy"
    H.P. Lovecraft, that old scifi-writing bigot, described Cthulhu as:

    > *"A monster of vaguely anthropoid outline, but with an octopus-like head whose face was a mass of feelers, a
    > scaly, rubbery-looking body, prodigious claws on hind and fore feet, and long, narrow wings behind."*

    With a monster that big, you don't fight it all at once.

The majority of tabular data are stored in spreadsheets on people's desktop computers. For most people, Excel is both
database and dashboard visualisation software. That also means that source data are designed, foremost, for
presentation.

Such data can have any of:

- Merged headers spanning multiple columns and rows
- Random empty rows and columns
- Categorical terms defined as sub-headers as data rows instead of as independent fields
- Joined values containing both quantitative and qualitative data (such as a term and a date)
- Non-numeric data in numeric fields (such as the multiple ways of showing "missing" values)

This one has them all. You'll need to study your source and try and identify all the challenges in your way.

The first and most important strategy we can adopt is to recognise that the source is in the
[**wide** format](../strategies/long-or-wide.md). Sure, it's a mess, but we can split our crosswalk in two, with a
[convenience schema](../strategies/convenience.md) between them:

1. Convert our messy data into a structured **wide format**
2. Convert the wide- into a standardised **long format**

We want our destination data to conform to the following structure. We're just not going to get there all in one go:

| country_name | hdi_category          | indicator_name                                                | year    | publication_year | values | reference |
|:-------------|:----------------------|:--------------------------------------------------------------|:--------|:-----------------|-------:|:----------|
| Sierra Leone | LOW HUMAN DEVELOPMENT | HDI rank                                                      |         | 2007             |    177 | e, e      |
| Sierra Leone | LOW HUMAN DEVELOPMENT | Human poverty index (HPI-1) - Rank                            |         | 2007             |    102 | e, e      |
| Sierra Leone | LOW HUMAN DEVELOPMENT | Probability at birth of not surviving to age 40 (% of cohort) | 2000-05 | 2007             |   45.6 | e, e      |

## 1. Import the source data

No single row of this sheet is a header, so don't choose one. Import it with no header, and every row is data:

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="hdr.xlsx", mimetype="xlsx", dialect={"headerRowCount": 0})
    datasource.save(path="hdr.data")
    print(datasource.get.index, "rows,", len(datasource.get.columns), "columns")
    for row in datasource.get_data().rows()[15:18]:
        print(row[:5])
    ```

    ```text
    181 rows, 22 columns
    (15, 'HIGH HUMAN DEVELOPMENT', None, None, None)
    (16, '21', 'Hong Kong, China (SAR)', None, '..')
    (17, '25', 'Singapore', None, '7')
    ```

=== "Command line"

    ```bash
    whyqd source derive hdr.xlsx --header-row-count 0
    whyqd source show hdr.data --rows 16:19 --columns A:J
    ```

    ```text
    Row  Index  A column_0              B column_1              C column_2  D column_3  E column_4  F column_5  G column_6  H column_7  I column_8  J column_9
    16   15     HIGH HUMAN DEVELOPMENT
    17   16     21                      Hong Kong, China (SAR)              ..                      ..                      1.5         e           ..
    18   17     25                      Singapore                           7                       5.2                     1.8                     7.5
    19   18     26                      Korea (Republic of)                 ..                      ..                      2.5                     1.0
    ```

=== "Agent"

    **Tell it** what you can see, and what you need at the end:

    > Use the whyqd command line. Read `whyqd guide` first, before you open any file.
    >
    > hdr.xlsx is a table from the 2007-2008 Human Development Report, and it's a mess. The headings are spread over
    > several rows, with merged cells, so no one row is the header. The countries start on row 17. Some rows aren't
    > countries at all: they say things like HIGH HUMAN DEVELOPMENT, and apply to everything under them. There are notes
    > at the bottom. I need one row for each country and indicator. I think we should tidy it first, and only then
    > rearrange it.

    **It should report** 181 rows and 22 columns, with no header. The agent works at the command line, so ask it to
    show you what **whyqd** printed. It should look like the output in the **Command line** tab, here and at every step.

    Before a step that shows it cells of your data, it should tell you that they are sent to its model's provider, and
    [ask you first](../installation.md#through-an-agent).

    **Check** that it hasn't used one of the rows as a header.

Instead of names, you get a column-indexed set of terms: `column_0`, `column_1`, and so on. Look at your data, and count
across.

At this stage you may be tempted to start hacking at the file directly and see what you can fix, but our objective is
not only clean data, but also an auditable record of how you went from source to final that can demonstrate the
decisions you made, and whether you were able to maintain all the source data.

Derive a source schema. Every field is text, which is what we want, as we're going to preserve as much as possible:

=== "Python"

    ```python
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    schema_source.save(path="hdr.schema")
    ```

=== "Command line"

    ```bash
    whyqd schema derive hdr.data
    ```

    ```text
    22 fields, each text.
    Wrote hdr.schema.
    ```

=== "Agent"

    The agent does this without being asked.

## 2. Define the convenience schema

Notice that headers define a number of concepts simultaneously:

![UNDP Human Development Index 2007-2008 composite header](../images/undp-hdi-composite-header.jpg)

*UNDP Human Development Index 2007-2008: composite header over multiple lines and columns*

If you unpack this, you get the following set of column headers:

- *Population below income poverty line (%)*, at *$1 a day* for the period *1990-2005*
- An unlabelled *reference* column
- *Population below income poverty line (%)*, at *$2 a day* for the period *1990-2005*
- An unlabelled *reference* column
- *Population below income poverty line (%)*, at the *National poverty line* for the period *1990-2004*
- An unlabelled *reference* column

These are spread over multiple merged columns and rows. We can think about this as requiring two steps:

1. We first need to get all the columns lined up with a proper header row
2. We then split the header definitions into a `year` and `indicator_name` field.

So give each column a composite name, with its period joined to it by `;;`, which we can split later. The two HPI-1
columns, the HDI rank, and the last column have no period in the sheet, so don't invent one. There is also a field for
the categories that are headings inside the data, `HDI Category`:

=== "Python"

    ```python
    COLUMNS = [
        "HDI rank",
        "Country",
        "Human poverty index (HPI-1) - Rank",
        "Reference 1",
        "Human poverty index (HPI-1) - Value (%)",
        "Probability at birth of not surviving to age 40 (% of cohort);;2000-05",
        "Reference 2",
        "Adult illiteracy rate (% aged 15 and older);;1995-2005",
        "Reference 3",
        "Population not using an improved water source (%);;2004",
        "Reference 4",
        "Children under weight for age (% under age 5);;1996-2005",
        "Reference 5",
        "Population below income poverty line (%) - $1 a day;;1990-2005",
        "Reference 6",
        "Population below income poverty line (%) - $2 a day;;1990-2005",
        "Reference 7",
        "Population below income poverty line (%) - National poverty line;;1990-2004",
        "Reference 8",
        "HPI-1 rank minus income poverty rank",
        "HDI Category",
    ]
    schema_interim = qd.SchemaDefinition()
    schema_interim.set(
        schema={
            "name": "human_development_interim",
            "title": "UN Human Development Report 2007 - 2008, interim",
            "description": "Table 3 as it was published, with a row for each country.",
        }
    )
    schema_interim.fields.add_multi(terms=[{"name": name, "type": "string"} for name in COLUMNS])
    schema_interim.save(path="interim.json")
    ```

=== "Command line"

    ```json title="interim.json"
    {
      "formatVersion": "2.0",
      "name": "human_development_interim",
      "title": "UN Human Development Report 2007 - 2008, interim",
      "description": "Table 3 as it was published, with a row for each country.",
      "fields": [
        {"name": "HDI rank", "type": "string"},
        {"name": "Country", "type": "string"},
        {"name": "Human poverty index (HPI-1) - Rank", "type": "string"},
        {"name": "Reference 1", "type": "string"},
        {"name": "Human poverty index (HPI-1) - Value (%)", "type": "string"},
        {"name": "Probability at birth of not surviving to age 40 (% of cohort);;2000-05", "type": "string"},
        {"name": "Reference 2", "type": "string"},
        {"name": "Adult illiteracy rate (% aged 15 and older);;1995-2005", "type": "string"},
        {"name": "Reference 3", "type": "string"},
        {"name": "Population not using an improved water source (%);;2004", "type": "string"},
        {"name": "Reference 4", "type": "string"},
        {"name": "Children under weight for age (% under age 5);;1996-2005", "type": "string"},
        {"name": "Reference 5", "type": "string"},
        {"name": "Population below income poverty line (%) - $1 a day;;1990-2005", "type": "string"},
        {"name": "Reference 6", "type": "string"},
        {"name": "Population below income poverty line (%) - $2 a day;;1990-2005", "type": "string"},
        {"name": "Reference 7", "type": "string"},
        {"name": "Population below income poverty line (%) - National poverty line;;1990-2004", "type": "string"},
        {"name": "Reference 8", "type": "string"},
        {"name": "HPI-1 rank minus income poverty rank", "type": "string"},
        {"name": "HDI Category", "type": "string"}
      ]
    }
    ```

=== "Agent"

    **Tell it** how to name the columns:

    > Tidy it into a table with one row for each country, and leave every value exactly as it is. Name each column in
    > full, from all the parts of its heading. Where the heading has a year or a range of years, put it at the end, so
    > that we can split it off later. If there's no year, don't add one. The narrow columns beside the numbers are
    > references to the notes, so keep them too.

    **It should report** a schema of 21 fields, all text.

    **Check** the names against the spreadsheet, column by column. This is slow, and it is the step most likely to be
    wrong. If two columns are swapped here, nothing afterwards can tell you.

## 3. Tidy the source into the convenience schema

Here's what we need to fix in this first crosswalk:

- Remove the title and the headers at the top, in rows 1 to 15, and the notes at the bottom, from row 145,
- Convert the headings inside the data, at rows 16, 46, and 122, into actual categories,
- Rename the columns to those of the convenience schema.

[`DELETE_ROWS`](../actions/delete_rows.md) does the first. The information we're deleting from the bottom is not
irrelevant. They're the notes that the abbreviated terms in the reference columns refer to: `e` is a footnote. However,
we can extract these in a separate process.

[`PIVOT_CATEGORIES`](../actions/pivot_categories.md) requires a bit of thinking. There's no other information in those
three rows, and each heading categorises all the data in the rows beneath it. We're going to pivot these headings into
their own field, `HDI Category`.

[`RENAME`](../actions/rename.md) does the rest. Two of the source columns, `column_2` and `column_6`, are empty, so no
action uses them, and they are left behind.

!!! abstract "Save the names"
    Write the `RENAME` actions in a text editor. Two of the names contain a `$`, which a command line may change, and a
    file does not:

    ```text title="renames.txt"
    RENAME > 'HDI rank' < ['column_0']
    RENAME > 'Country' < ['column_1']
    RENAME > 'Human poverty index (HPI-1) - Rank' < ['column_3']
    RENAME > 'Reference 1' < ['column_4']
    RENAME > 'Human poverty index (HPI-1) - Value (%)' < ['column_5']
    RENAME > 'Probability at birth of not surviving to age 40 (% of cohort);;2000-05' < ['column_7']
    RENAME > 'Reference 2' < ['column_8']
    RENAME > 'Adult illiteracy rate (% aged 15 and older);;1995-2005' < ['column_9']
    RENAME > 'Reference 3' < ['column_10']
    RENAME > 'Population not using an improved water source (%);;2004' < ['column_11']
    RENAME > 'Reference 4' < ['column_12']
    RENAME > 'Children under weight for age (% under age 5);;1996-2005' < ['column_13']
    RENAME > 'Reference 5' < ['column_14']
    RENAME > 'Population below income poverty line (%) - $1 a day;;1990-2005' < ['column_15']
    RENAME > 'Reference 6' < ['column_16']
    RENAME > 'Population below income poverty line (%) - $2 a day;;1990-2005' < ['column_17']
    RENAME > 'Reference 7' < ['column_18']
    RENAME > 'Population below income poverty line (%) - National poverty line;;1990-2004' < ['column_19']
    RENAME > 'Reference 8' < ['column_20']
    RENAME > 'HPI-1 rank minus income poverty rank' < ['column_21']
    ```

=== "Python"

    Scripts refer to rows by row index, which is counted from `0`. With no header, that is one less than the row number
    a spreadsheet shows:

    ```python
    from pathlib import Path

    top_and_bottom = [*range(15), *range(144, datasource.get.index)]
    crosswalk_interim = qd.CrosswalkDefinition()
    crosswalk_interim.set(schema_source=schema_source, schema_destination=schema_interim)
    crosswalk_interim.actions.add_multi(
        terms=[
            f"DELETE_ROWS < {top_and_bottom}",
            "PIVOT_CATEGORIES > 'HDI Category' < 'column_0'::[15, 45, 121]",
            *Path("renames.txt").read_text().splitlines(),
        ]
    )
    crosswalk_interim.save(path="interim.crosswalk")
    transform_interim = qd.TransformDefinition(
        crosswalk=crosswalk_interim, data_source=datasource.get
    )
    transform_interim.process()
    transform_interim.save(path="interim.parquet")
    print(transform_interim.data.shape)
    ```

    ```text
    (126, 21)
    ```

=== "Command line"

    With `--rows`, specify the row numbers that a spreadsheet shows:

    ```bash
    whyqd crosswalk new --source hdr.schema --destination interim.json --output interim.crosswalk
    whyqd crosswalk add interim.crosswalk "DELETE_ROWS" --rows 1:15,145:181 --data hdr.data
    whyqd crosswalk add interim.crosswalk "PIVOT_CATEGORIES > 'HDI Category' < 'column_0'" --rows 16,46,122 --data hdr.data
    whyqd crosswalk add interim.crosswalk --file renames.txt
    whyqd transform run interim.crosswalk hdr.data --output interim.parquet
    ```

    ```text
    126 rows, 21 columns.
    ...
    Wrote interim.parquet.
    Wrote interim.transform.
    ```

=== "Agent"

    **Tell it** which rows to leave out, by the numbers you see in the spreadsheet:

    > The first country is on row 17, and the last is Sierra Leone, on row 144. Everything after that is notes. The
    > three headings are on rows 16, 46, and 122. Show me the crosswalk before you run it.

    **It should report** 126 rows, one for each country, in 21 columns.

    **Check** the first and last country, and one on either side of each heading. A mistake of one row here is easy to
    make, and puts a country in the wrong category.

Looks a lot better. Of the sheet's 181 rows, we removed 52 from the top and bottom, and three became categories, which
leaves 126 countries.

There is a warning, [`stored-as-other-type`](../codes/types.md#stored-as-other-type), as the workbook stores some of its
cells as numbers, and we've used every one as text. That matters for a code that may have lost a zero. These are ranks
and percentages, so we can carry on.

## 4. Define the destination schema

There is a row for each country and indicator. Four of the decisions need explaining:

- `year` is a `string`, and not a `year`, as most are a period, such as `1995-2005`. Choosing either end
  [would be wrong](../strategies/gaps.md).
- `publication_year` is when the report was published. The indicators with no period in the sheet would otherwise have
  no date at all. The report calls itself *2007/2008*, and I've used `2007`, as that is when it was released. You may
  prefer another. What matters is that it is in a field of its own, and says what it is, and is not presented as the
  year that anything was measured.
- `hdi_category` is a field, and not one of the indicators, as it describes the country. If we pivoted it with the rest,
  `HIGH HUMAN DEVELOPMENT` would end up in `values`, which must be a number.
- `values` is a `number`, and the source has two things in it that are not: `..`, which means that there are no data,
  and `<2`. We specify both as missing values.

The last loses something. According to the notes, `<2` means that fewer than 2% of people live below that poverty line,
which is not the same as nobody knowing. There are 12 of them. If that matters to your research, keep the reason in
[a field of its own](../strategies/gaps.md#use-two-fields).

=== "Python"

    ```python
    required = {"required": True}
    schema_destination = qd.SchemaDefinition()
    schema_destination.set(
        schema={
            "name": "human_development",
            "title": "UN Human Development Report 2007 - 2008",
            "description": "Human and income poverty in developing countries, by country and indicator.",
            "missingValues": ["..", "<2"],
        }
    )
    schema_destination.fields.add_multi(
        terms=[
            {
                "name": "country_name",
                "type": "string",
                "description": "The country's name, as the report spells it.",
                "constraints": required,
            },
            {
                "name": "hdi_category",
                "type": "string",
                "description": "The report's category for the country, by its human development index.",
                "constraints": required,
            },
            {
                "name": "indicator_name",
                "type": "string",
                "description": "What was measured, and its unit.",
                "constraints": required,
            },
            {
                "name": "year",
                "type": "string",
                "description": "The year or period of the data, if the report states one.",
            },
            {
                "name": "publication_year",
                "type": "year",
                "description": "The year the report was published, and not the year of the data.",
                "constraints": required,
            },
            {
                "name": "values",
                "type": "number",
                "description": "The indicator's value. Empty if there are no data, or if the report has only <2.",
            },
            {
                "name": "reference",
                "type": "string",
                "description": "The report's footnotes for the country, across all of its indicators.",
            },
        ]
    )
    schema_destination.save(path="report.json")
    ```

=== "Command line"

    ```json title="report.json"
    {
      "formatVersion": "2.0",
      "name": "human_development",
      "title": "UN Human Development Report 2007 - 2008",
      "description": "Human and income poverty in developing countries, by country and indicator.",
      "missingValues": ["..", "<2"],
      "fields": [
        {
          "name": "country_name",
          "type": "string",
          "description": "The country's name, as the report spells it.",
          "constraints": {"required": true}
        },
        {
          "name": "hdi_category",
          "type": "string",
          "description": "The report's category for the country, by its human development index.",
          "constraints": {"required": true}
        },
        {
          "name": "indicator_name",
          "type": "string",
          "description": "What was measured, and its unit.",
          "constraints": {"required": true}
        },
        {
          "name": "year",
          "type": "string",
          "description": "The year or period of the data, if the report states one."
        },
        {
          "name": "publication_year",
          "type": "year",
          "description": "The year the report was published, and not the year of the data.",
          "constraints": {"required": true}
        },
        {
          "name": "values",
          "type": "number",
          "description": "The indicator's value. Empty if there are no data, or if the report has only <2."
        },
        {
          "name": "reference",
          "type": "string",
          "description": "The report's footnotes for the country, across all of its indicators."
        }
      ]
    }
    ```

    ```bash
    whyqd schema show report.json
    ```

    ```text
    Field             Type    Required  Categories  Policy
    country_name      string  yes
    hdi_category      string  yes
    indicator_name    string  yes
    year              string
    publication_year  year    yes
    values            number
    reference         string
    Missing values: "..", "<2"
    ```

=== "Agent"

    **Tell it** what each field means, and what isn't a number:

    > Each row is one country and one indicator, with its value. Two dots means there are no data. The notes say <2
    > means less than 2%, and I can do without those, so leave both blank. Most of the years are really a range, so keep
    > them as they're written. Some indicators have no year in the sheet. Leave those blank too, but add when the report
    > was published, 2007, in a separate column, so nobody mixes them up. I also want to know if each country is high,
    > medium, or low.

    **It should report** a schema for you to review.

    **Check** that it has not filled a blank year with the year of publication, or replaced `<2` with a number.

## 5. Restructure into the destination schema

This leaves the following to be done:

- Join all the separate reference columns into a single field,
- Pivot the columns into rows, with a field for the name of the indicator, and one for its value,
- Split the name, to separate the `year` into its own field.

!!! abstract "Save the actions"
    Write these in a text editor too:

    ```text title="actions.txt"
    UNITE > 'reference' < ['Reference 1', 'Reference 2', 'Reference 3', 'Reference 4', 'Reference 5', 'Reference 6', 'Reference 7', 'Reference 8']
    RENAME > 'country_name' < ['Country']
    RENAME > 'hdi_category' < ['HDI Category']
    NEW > 'publication_year' < ['2007']
    PIVOT_LONGER > ['indicator_name', 'values'] < ['HDI rank', 'Human poverty index (HPI-1) - Rank', 'Human poverty index (HPI-1) - Value (%)', 'Probability at birth of not surviving to age 40 (% of cohort);;2000-05', 'Adult illiteracy rate (% aged 15 and older);;1995-2005', 'Population not using an improved water source (%);;2004', 'Children under weight for age (% under age 5);;1996-2005', 'Population below income poverty line (%) - $1 a day;;1990-2005', 'Population below income poverty line (%) - $2 a day;;1990-2005', 'Population below income poverty line (%) - National poverty line;;1990-2004', 'HPI-1 rank minus income poverty rank']
    SEPARATE > ['indicator_name', 'year'] < ';;'::['indicator_name']
    DEBLANK
    DEDUPE
    ```

[`UNITE`](../actions/unite.md) joins the text of the reference columns, separated by a comma: `e, f`. It keeps the
footnotes, but no longer shows which indicator each was for. That matters most for `e`, which the notes define as data
for "a year or period other than that specified": one of that country's years is not what it seems.

[`NEW`](../actions/new.md) adds the same value to every row.

[`PIVOT_LONGER`](../actions/pivot_longer.md) you've seen before in the [second tutorial](tutorial2.md). It pivots all
the wide-format columns into an `indicator_name`, and their corresponding `values`.

But ... we set up a clever twist for ourselves. Some of the `indicator_name` terms can be split to extract the `year`.
[`SEPARATE`](../actions/separate.md) splits the text on `;;`. Where a term has no `;;`, its `year` is blank.

[`DEBLANK`](../actions/deblank.md) and [`DEDUPE`](../actions/dedupe.md) remove any row that is entirely blank, or the
same as another. Here there are none, but this crosswalk could be used again for another of the 50 tables.

The interim data are now your source, and the convenience schema is your source schema:

=== "Python"

    ```python
    interim = qd.DataSourceDefinition()
    interim.derive_model(source="interim.parquet", mimetype="parquet")
    interim.save(path="interim.data")
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(schema_source=schema_interim, schema_destination=schema_destination)
    crosswalk.actions.add_multi(terms=Path("actions.txt").read_text().splitlines())
    crosswalk.save(path="report.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=interim.get)
    transform.process()
    transform.save(path="report.parquet")
    report = transform.data
    print(len(report), "rows,", report["values"].count(), "with a value")
    ranked = report.filter(indicator_name="Human poverty index (HPI-1) - Rank")
    print(ranked["values"].count(), "countries with an HPI-1 rank")
    ```

    ```text
    1386 rows, 1078 with a value
    108 countries with an HPI-1 rank
    ```

=== "Command line"

    ```bash
    whyqd source derive interim.parquet
    whyqd crosswalk new --source interim.json --destination report.json --output report.crosswalk
    whyqd crosswalk add report.crosswalk --file actions.txt
    whyqd crosswalk validate report.crosswalk --data interim.data
    whyqd transform run report.crosswalk interim.data --output report.parquet
    ```

    ```text
    1386 rows, 7 columns.
    Field             Type    Rows filled
    country_name      string  1386
    hdi_category      string  1386
    indicator_name    string  1386
    year              string  882
    publication_year  year    1386
    values            number  1078
    reference         string  561
    Wrote report.parquet.
    Wrote report.transform.
    ```

=== "Agent"

    **Tell it** to go ahead, once you agree with the crosswalk.

    **It should report** 1,386 rows, of which 1,078 have a value.

    **Ask it** how many countries have a rank for the human poverty index, and compare that with the notes at the bottom
    of the sheet.

    **Check** one country yourself, from the spreadsheet to the output. Sierra Leone is the last, and has a value for
    every indicator.

Does it add up? There are 126 countries and 11 indicators, which is 1,386 rows. The notes at the bottom of the sheet
list "HPI-1 ranks for 108 developing countries and areas", and 108 countries in the output have one. Look for a total
like that in any source, as it is a check that the publisher has done for you.

## 6. Validate, and share

There are two transforms, so validate both:

=== "Python"

    ```python
    for name in ["interim", "report"]:
        validated = qd.TransformDefinition()
        print(
            validated.validate(
                transform=f"{name}.transform",
                data_destination=f"{name}.parquet",
                mimetype_destination="parquet",
            )
        )
    ```

    ```text
    True
    True
    ```

=== "Command line"

    ```bash
    whyqd transform validate interim.transform
    whyqd transform validate report.transform
    ```

    ```text
    The source, the actions, and the output `report.parquet` are those recorded.
    ```

=== "Agent"

    **Ask it** to validate both transforms, and to save what you decided, and why: the year of publication, and what
    happened to `<2`.

    **It should report** that the source, the actions, and the output of each are those recorded.

The second confirms that your output came from the interim data, and the first that the interim data came from the
spreadsheet. [Share both](../workflow/share.md#share-it), or nobody can get back to the source.

## Extending the tutorial

I encourage you to explore this dataset and see if you agree with the decisions made. You could keep each footnote with
its own indicator, or extract the notes themselves, so that `e` means something to whoever reads it.

And, hopefully, as far as Cthulhu datasets are concerned, the deep holds a smidgeon fewer fears.
