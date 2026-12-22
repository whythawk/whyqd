---
title: Tutorial 6 - Correcting a malformed source data structure
summary: Find why a file opens wrongly, specify the settings that correct it, and recognise a correction that succeeds and still loses data.
authors:
  - Gavin Chait
tags: import, dialect, wrangling, crosswalks, tutorial
---
# Tutorial 6: Correcting a malformed source data structure

Sometimes a source is not merely untidy. The file itself is written in a way that no software expects, so what you see
when you open it is not what its publisher meant.

The dangerous files are not the ones that fail to open. They're the ones that open perfectly well, and are wrong.

!!! abstract "Learning outcomes"
    - Recognise when a problem is in how a file opens, and not in its data
    - Specify the settings that correct it, from evidence
    - Explain why a crosswalk that succeeds can still lose data
    - Count what you expect, before you accept what you get

    The source data are a file that we made, with six properties published by
    [West Berkshire Council](https://www.westberks.gov.uk/), to show a problem that another council's file has. Save
    [this copy](https://github.com/whythawk/whyqd/blob/da561b243ad1c112ad88b1cf6f137d7154fcabe6/tests/data/synthetic-layouts/two-line-records.csv)
    in a folder of its own, as `reliefs.csv`.

## Background

Councils rarely write their open data by hand. They export them, usually from software that was designed to collect tax,
and not to publish anything. Nobody at the council may ever have opened the result.

Fenland District Council's business rates are published with every record on two lines: 47 cells on the first, and one,
alone, on the second. That's a lot to look at, so we made a smaller file with the same problem. Its six properties are
from West Berkshire's list of reliefs, which has no such problem. The dates and contacts are made up.

## Strategy

!!! tip "Strategy"
    There are two places to correct a source, and they are for different problems. If the **file** opens wrongly, specify
    a setting in the [data source](../workflow/import.md). If it opens properly, and its **contents** are not in the
    structure you need, that is the work of a [crosswalk](../workflow/crosswalk.md). Correct the first before you start
    on the second.

You can often force the wrong one to work. We're going to do exactly that, to see what it costs.

## 1. Open the file

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="reliefs.csv", mimetype="csv")
    data = datasource.get_data()
    print(datasource.get.index, "rows,", len(datasource.get.columns), "columns")
    for row in data.select("Propref", "R/V", "Start Date").rows():
        print(row)
    ```

    ```text
    13 rows, 5 columns
    ('Contact', None, None)
    ('NN00101700004185', '13250', '04/01/2024')
    ('N/A', None, None)
    ('NN03905740027005', '10250', '13/04/2024')
    (' ', None, None)
    ('NN04105100003115', '8600', '05/02/2024')
    ('Parish Clerk', None, None)
    ('NN0010170000401A', '16250', '25/12/2024')
    (None, None, None)
    ('NN0010420000111A', '5400', '01/02/2026')
    ('N/A', None, None)
    ('NN00201200001117', '24000', '30/01/2026')
    ('  Landlord ', None, None)
    ```

=== "Command line"

    ```bash
    whyqd source derive reliefs.csv --output wrong.data
    whyqd source show wrong.data --rows 2:14 --columns A,D,E
    ```

    ```text
    Line  Index  A Propref         D R/V  E Start Date
    2     0      Contact
    3     1      NN00101700004185  13250  04/01/2024
    4     2      N/A
    5     3      NN03905740027005  10250  13/04/2024
    6     4
    7     5      NN04105100003115  8600   05/02/2024
    8     6      Parish Clerk
    9     7      NN0010170000401A  16250  25/12/2024
    10    8
    11    9      NN0010420000111A  5400   01/02/2026
    12    10     N/A
    13    11     NN00201200001117  24000  30/01/2026
    14    12       Landlord
    ```

=== "Agent"

    **Tell it** what you know about the data, and what looks odd:

    > Use the whyqd command line. Read `whyqd guide` first, before you open any file.
    >
    > reliefs.csv is from West Berkshire Council. It should be a list of properties that get business rates relief, with
    > a reference, an address, a value, and a date for each. I opened it, and every second row has almost nothing in it.
    > Tell me what's going on before you change anything.

    **It should report** that something is wrong with how the file opens. The agent works at the command line, so ask it
    to show you what **whyqd** printed. It should look like the output in the **Command line** tab, here and at every
    step.

    Before a step that shows it cells of your data, it should tell you that they are sent to its model's provider, and
    [ask you first](../installation.md#through-an-agent).

    **Check** that it has not started to remove rows.

It opens without an error or a warning, and every second row is nearly empty.

## 2. Define the destination schema

Before correcting anything, define what you need:

!!! abstract "Save the destination schema"
    Write this in a text editor. It is the same however you work:

    ```json title="schema.json"
    {
      "formatVersion": "2.0",
      "name": "reliefs",
      "title": "Business rates reliefs",
      "description": "Properties with a relief from business rates.",
      "fields": [
        {
          "name": "reference",
          "type": "string",
          "description": "The council's reference for the property.",
          "constraints": {"required": true}
        },
        {
          "name": "address",
          "type": "string",
          "description": "Full address of the property."
        },
        {
          "name": "value",
          "type": "integer",
          "description": "The rateable value of the property, in pounds."
        },
        {
          "name": "start",
          "type": "date",
          "description": "When the relief started.",
          "constraints": {"required": true}
        },
        {
          "name": "contact",
          "type": "string",
          "description": "Who to contact about the property, if the source states it."
        }
      ]
    }
    ```

## 3. The correction that works, and is wrong

The obvious thing to do with seven nearly-empty rows is to delete them. There's an action for that,
[`DELETE_ROWS`](../actions/delete_rows.md), and every row we want to be rid of has an even index:

!!! abstract "Save the actions"
    ```text title="wrong.txt"
    DELETE_ROWS < [0, 2, 4, 6, 8, 10, 12]
    RENAME > 'reference' < ['Propref']
    RENAME > 'address' < ['Property Address']
    RENAME > 'value' < ['R/V']
    RENAME > 'start' < ['Start Date']
    ```

The dates are day first, as `25/12/2024` can't be anything else, and we specify that in the source schema:

=== "Python"

    ```python
    from pathlib import Path

    datasource.save(path="wrong.data")
    day_first = {"name": "Start Date", "type": "date", "policy": {"format": "dd/MM/yyyy"}}
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    schema_source.fields.update(term=day_first)
    schema_source.save(path="wrong.schema")
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(schema_source=schema_source, schema_destination="schema.json")
    crosswalk.actions.add_multi(terms=Path("wrong.txt").read_text().splitlines())
    crosswalk.save(path="wrong.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    transform.save(path="wrong.parquet")
    print(transform.data.shape)
    print(transform.data.columns)
    ```

    ```text
    (6, 4)
    ['reference', 'address', 'value', 'start']
    ```

=== "Command line"

    ```bash
    whyqd schema derive wrong.data
    whyqd schema field wrong.schema "Start Date" --type date --format dd/MM/yyyy
    whyqd crosswalk new --source wrong.schema --destination schema.json --output wrong.crosswalk
    whyqd crosswalk add wrong.crosswalk --file wrong.txt
    whyqd transform run wrong.crosswalk wrong.data --output wrong.parquet
    ```

    ```text
    6 rows, 4 columns.
    Field      Type     Rows filled
    reference  string   6
    address    string   6
    value      integer  6
    start      date     6
    Wrote wrong.parquet.
    Wrote wrong.transform.
    ```

=== "Agent"

    You don't need to do this with an agent. If yours has already done it, ask it what was in the rows it deleted.

Six rows, every value valid, and no warnings. It conforms to the schema. It would validate. You could publish it.

**And it has lost every contact.** `Parish Clerk` and `Landlord` were in the rows we deleted. There is nothing in the
output to say so, except that a field we said we wanted isn't there. A crosswalk does what you tell it to, and we told it
that those rows were rubbish.

It would also be no use for the next file. `0, 2, 4` is right for these six records, and not for next month's seven.

## 4. Find out what is wrong

Look at the first two lines of the file again. `Contact` isn't a property. It looks like the name of a column.

Ask **whyqd** what would explain it:

=== "Python"

    ```python
    (report,) = datasource.diagnose(source="reliefs.csv", mimetype="csv", propose=True)
    for proposal in report.proposals:
        print(proposal.setting, proposal.value)
        print(proposal.evidence)
    ```

    ```text
    rowsPerRecord [5, 1]
    All 14 rows alternate: one of up to 5 cells, then one of up to 1, and every first is longer than every second.
    ```

=== "Command line"

    ```bash
    whyqd source diagnose reliefs.csv --propose
    ```

    ```text
    reliefs.csv: 14 lines, 5 columns
      encoding utf-8 (file)
      encodingMethod utf-8 (file)
    Fact: Line 10 is blank. [whyqd:blank-rows]
    Proposed: `--rows-per-record 5,1`. All 14 rows alternate: one of up to 5 cells, then one of up to 1, and every first is longer than every second.
    ```

=== "Agent"

    **Tell it** what you noticed:

    > The first row under the headings just says Contact. I think that's a heading too. What would explain it?

    **It should report** what **whyqd** proposes, with its evidence, and wait for you to agree.

    **Check** that the explanation covers every row, and not only the first few.

Every record is on two lines, five cells on the first and one on the second, and so is the header. The rows aren't empty
at all. Each is the end of the row above it.

This explains everything we saw, for the whole file. That's what to look for. Even the blank
line is explained: it's a contact that nobody filled in. If we'd removed blank rows first, every record after it would
be out of step.

**whyqd** never applies what it proposes. You decide.

## 5. Specify the settings

There's one more thing to correct. One contact is a single space, and another is `Landlord` with spaces around it. Those
are also about how the file was written, so [specify both settings](../workflow/import.md#find-the-setting-for-what-you-see)
together:

=== "Python"

    ```python
    datasource.derive_model(
        source="reliefs.csv", mimetype="csv", dialect={"rowsPerRecord": [5, 1], "trim": True}
    )
    datasource.save(path="reliefs.data")
    data = datasource.get_data()
    print(datasource.get.index, "rows,", len(datasource.get.columns), "columns")
    for row in data.select("Propref", "R/V", "Start Date", "Contact").rows():
        print(row)
    ```

    ```text
    6 rows, 6 columns
    ('NN00101700004185', '13250', '04/01/2024', 'N/A')
    ('NN03905740027005', '10250', '13/04/2024', None)
    ('NN04105100003115', '8600', '05/02/2024', 'Parish Clerk')
    ('NN0010170000401A', '16250', '25/12/2024', None)
    ('NN0010420000111A', '5400', '01/02/2026', 'N/A')
    ('NN00201200001117', '24000', '30/01/2026', 'Landlord')
    ```

=== "Command line"

    ```bash
    whyqd source derive reliefs.csv --rows-per-record 5,1 --trim both
    whyqd source show reliefs.data --rows 3:14 --columns A,D,E,F
    ```

    ```text
    Line   Index  A Propref         D R/V  E Start Date  F Contact
    3:4    0      NN00101700004185  13250  04/01/2024    N/A
    5:6    1      NN03905740027005  10250  13/04/2024
    7:8    2      NN04105100003115  8600   05/02/2024    Parish Clerk
    9:10   3      NN0010170000401A  16250  25/12/2024
    11:12  4      NN0010420000111A  5400   01/02/2026    N/A
    13:14  5      NN00201200001117  24000  30/01/2026    Landlord
    ```

=== "Agent"

    **Tell it** that you agree, and why:

    > Yes, that's it. Each property is on two lines, and the contact is on the second. Get rid of the extra spaces too.

    **It should report** six rows, where there were thirteen, and six columns, where there were five.

**Count what you expect.** The file has 14 lines. Two are the header, and 12 lines at two for each record is six records.
There are six, and each has a reference, a value, and a date. Do this for any file: the numbers should agree before you
go any further.

You haven't changed the file. The data source records how to open it, so anyone who has both opens it in the same way.

## 6. Derive the source schema

The file is now right, and what's left is about what its cells mean. `N/A` is how this council says that there's nothing
to say. **whyqd** can't know that, since for all it knows it's somebody's name, so specify it as a
[missing value](../strategies/gaps.md):

=== "Python"

    ```python
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    schema_source.get.missingValues = ["N/A"]
    schema_source.fields.update(term=day_first)
    schema_source.save(path="reliefs.schema")
    ```

=== "Command line"

    ```bash
    whyqd schema derive reliefs.data
    whyqd schema set reliefs.schema --missing-value "N/A"
    whyqd schema field reliefs.schema "Start Date" --type date --format dd/MM/yyyy
    ```

=== "Agent"

    **Tell it** what you know about the contents:

    > N/A means there isn't a contact. The dates are day first, as they're a British council.

## 7. Transform, and validate

Now the crosswalk needs only to rename its fields, and has nothing in it about rows:

!!! abstract "Save the actions"
    ```text title="actions.txt"
    RENAME > 'reference' < ['Propref']
    RENAME > 'address' < ['Property Address']
    RENAME > 'value' < ['R/V']
    RENAME > 'start' < ['Start Date']
    RENAME > 'contact' < ['Contact']
    ```

=== "Python"

    ```python
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(schema_source=schema_source, schema_destination="schema.json")
    crosswalk.actions.add_multi(terms=Path("actions.txt").read_text().splitlines())
    crosswalk.save(path="reliefs.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    transform.save(path="reliefs.parquet")
    for row in transform.data.select("reference", "value", "start", "contact").rows():
        print(*row)
    print(
        qd.TransformDefinition().validate(
            transform="reliefs.transform",
            data_destination="reliefs.parquet",
            mimetype_destination="parquet",
        )
    )
    ```

    ```text
    NN00101700004185 13250 2024-01-04 None
    NN03905740027005 10250 2024-04-13 None
    NN04105100003115 8600 2024-02-05 Parish Clerk
    NN0010170000401A 16250 2024-12-25 None
    NN0010420000111A 5400 2026-02-01 None
    NN00201200001117 24000 2026-01-30 Landlord
    True
    ```

=== "Command line"

    ```bash
    whyqd crosswalk new --source reliefs.schema --destination schema.json --output reliefs.crosswalk
    whyqd crosswalk add reliefs.crosswalk --file actions.txt
    whyqd transform run reliefs.crosswalk reliefs.data --output reliefs.parquet
    ```

    ```text
    6 rows, 5 columns.
    Field      Type     Rows filled
    reference  string   6
    address    string   6
    value      integer  6
    start      date     6
    contact    string   2
    Wrote reliefs.parquet.
    Wrote reliefs.transform.
    ```

    ```bash
    whyqd transform validate reliefs.transform
    ```

    ```text
    The source, the actions, and the output `reliefs.parquet` are those recorded.
    ```

=== "Agent"

    **Tell it** what you need:

    > Now give me the reference, address, value, start date, and contact, as schema.json describes them, and validate it.

    **It should report** six rows, with a contact in two of them.

    **Check** that `Parish Clerk` is at Station Road, in Pangbourne, as it is in the file.

Both crosswalks succeeded, and both outputs have six rows. Only one of them has the contacts. **Validation can't tell
you which**, as it confirms that an output came from its source, and not that you understood the source.

And when next month's file arrives, with any number of records, the same settings and the same crosswalk
[will still be right](../strategies/reuse.md).

## Extending the tutorial

Here are the same six records from West Berkshire, malformed in other ways. Save each, find what's wrong with it, and
open it properly, before you look at [the settings](../workflow/import.md#find-the-setting-for-what-you-see):

- [`title-above.csv`](https://github.com/whythawk/whyqd/blob/da561b243ad1c112ad88b1cf6f137d7154fcabe6/tests/data/synthetic-layouts/title-above.csv)
  opens, and none of its columns has a name.
- [`semicolon.csv`](https://github.com/whythawk/whyqd/blob/da561b243ad1c112ad88b1cf6f137d7154fcabe6/tests/data/synthetic-layouts/semicolon.csv)
  opens, with six rows and six columns. Those are the right numbers, and it's still wrong.
- [`stray-quote.csv`](https://github.com/whythawk/whyqd/blob/da561b243ad1c112ad88b1cf6f137d7154fcabe6/tests/data/synthetic-layouts/stray-quote.csv)
  doesn't open at all, which is the kindest of the three.
