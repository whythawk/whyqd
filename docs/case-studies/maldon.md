---
title: Case study - Maldon, and asking for the spreadsheet
summary: A list published as a PDF, what is lost when it is opened as a table, why the obvious check doesn't notice, and what to ask for instead.
authors:
  - Gavin Chait
tags: case study, PDF, spreadsheets, publishing, freedom of information, curation
---
# Maldon: ask for the spreadsheet

Maldon District Council publishes a list of its empty business properties. We collect it for our
[openLocal.uk](https://openlocal.uk) project, which tracks where businesses open and close.

It is a good list. It's clearly laid out, on four pages, with an address, a value, a description, and in many cases the
name of whoever is responsible. If you wanted to look up a building, it would be perfect.

It is also a PDF, and we wanted a table.

!!! abstract "To follow the examples"
    You need the extra `whyqd[pdf]`. Save this file in a new folder, as `maldon.pdf`:

    - [Empty business properties in Maldon, March 2026](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/sample/pdf/NDR_Empty_Property_List___March_2026.pdf),
      published by Maldon District Council

    And this one, as `empty.json`. It is the destination schema:

    ```json title="empty.json"
    {
      "name": "empty",
      "title": "Empty business properties",
      "description": "Each empty property, its value, and who is responsible for it.",
      "fields": [
        {"name": "address", "type": "string", "title": "Address", "constraints": {"required": true}},
        {"name": "postcode", "type": "string", "title": "Postcode", "constraints": {"required": true}},
        {"name": "rateable_value", "type": "integer", "title": "Rateable value", "constraints": {"required": true}},
        {"name": "description", "type": "string", "title": "Description", "constraints": {"required": true}},
        {"name": "holder", "type": "string", "title": "Account holder"}
      ]
    }
    ```

## What we found

[A PDF is not a table](../strategies/files.md#a-pdf-is-not-a-table). It says where to print each letter, and any columns
are in the eye of the reader. This one has no lines between them, so software must guess from the gaps between words.

Open it without any settings, and look at who is responsible for two of the properties:

=== "Python"

    ```python
    import whyqd as qd

    guessed = qd.DataSourceDefinition()
    guessed.derive_model(source="maldon.pdf", mimetype="pdf")
    guessed.save(path="guessed.data")
    for i in [4, 31]:
        print(guessed.get_data().select("Unnamed: 10", "Unnamed: 11").row(i))
    ```

    ```text
    ('OLD OAK FARM', 'PROPER')
    ('PETCHEY INDUS', 'TRIAL P')
    ```

=== "Command line"

    ```bash
    whyqd source derive maldon.pdf --output guessed.data
    whyqd source show guessed.data --rows 6,33 --columns K,L
    ```

    ```text
    Row  Index  K Unnamed: 10  L Unnamed: 11
    6    4      OLD OAK FARM   PROPER
    33   31     PETCHEY INDUS  TRIAL P
    ```

In the PDF, those are *Old Oak Farm Properties Limited*, and *Petchey Industrial Properties (No.1) Ltd*. The names are in
two pieces, which is untidy. But the ends of them aren't in another column. They aren't anywhere.

The list names an account holder for 102 of its 174 properties. **31 of those names had lost their endings.**

The columns were wrong too, and differently on each page. The rateable value was in the eighth column on the first page,
the ninth on the second, and the twelfth on the third. On the first page, the twelfth is where *PROPER* is.

### The check that passed

**whyqd** reports nothing about this. It can't, as it has no way to know what you can see on the page. Opening a PDF is
experimental for that reason.

So we'd tell anyone to count something. There are 174 properties in the PDF, and 174 in the table. Their rateable values
add up to £1,989,340 in both. Two excellent checks, and both pass, because everything that was lost was in the last
column.

**A check tells you only about what it checks.** Numbers are short, and fit in any column. Names are long. If names are
what you need, then check the longest name.

## What it could have cost

You would want those names to find out who is leaving property empty. You'd look each up in a register of companies, or
in the same council's other lists, or in next year's version of this one.

*Old Oak Farm Proper* is in none of them. It would not be an error. It would be one more company that you couldn't find,
in a list where some are always hard to find. The longer a company's name, the more likely it would be to vanish, and
nobody would think to look for that pattern.

## What we decided

### Specify the columns

We measured where each column begins, in points from the left edge of the page, and specified it. That's
[explained in Strategies](../strategies/files.md#a-pdf-is-not-a-table):

=== "Python"

    ```python
    measured = qd.DataSourceDefinition()
    measured.derive_model(
        source="maldon.pdf",
        mimetype="pdf",
        dialect={"skipRows": 1, "columns": [19, 151, 262, 364, 463, 496, 533, 679]},
    )
    measured.save(path="measured.data")
    for i in [2, 29, 47, 48]:
        print([value for value in measured.get_data().row(i)[4:] if value])
    ```

    ```text
    ['CHELMSFORD, ESSEX', 'CM3 6HB', '27750', 'WORKSHOP AND PREMISES', 'OLD OAK FARM PROPERTIES LIMITED']
    ['MALDON ESSEX', 'CM9 4LJ', '600', 'CAR PARKING SPACES AND PREMISES', 'PETCHEY INDUSTRIAL PROPERTIES (NO.1) LTD']
    ['1']
    ['Property List - March', '2026']
    ```

=== "Command line"

    ```bash
    whyqd source derive maldon.pdf --skip-rows 1 --columns 19,151,262,364,463,496,533,679 --output measured.data
    whyqd source show measured.data --rows 5,32,50,51 --columns D,E,H
    ```

    ```text
    Row  Index  D Addr4                E Postcode  H Account Holder1
    5    2      CHELMSFORD, ESSEX      CM3 6HB     OLD OAK FARM PROPERTIES LIMITED
    32   29     MALDON ESSEX           CM9 4LJ     PETCHEY INDUSTRIAL PROPERTIES (NO.1) LTD
    50   47     1
    51   48     Property List - March  2026
    ```

Both names are whole. The last two rows are not properties. They are the number at the bottom of the first page, and the
title at the top of the second. A page has those, and a table doesn't. There are seven such rows, and the crosswalk
removes them:

=== "Python"

    ```python
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=measured.get)
    schema_source.set(schema={"name": "maldon"})
    schema_source.save(path="measured.schema")
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(schema_source=schema_source, schema_destination=qd.SchemaDefinition(source="empty.json"))
    crosswalk.actions.add_multi(
        terms=[
            "DELETE_ROWS < [47, 48, 96, 97, 145, 146, 180]",
            "UNITE > 'address' < ', '::['Addr1', 'Addr2', 'Addr3', 'Addr4']",
            "RENAME > 'postcode' < ['Postcode']",
            "RENAME > 'rateable_value' < ['Current Rv']",
            "RENAME > 'description' < ['Vo Descrip']",
            "RENAME > 'holder' < ['Account Holder1']",
        ]
    )
    crosswalk.save(path="maldon.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=measured.get)
    transform.process()
    transform.save(path="empty.parquet")
    empty = transform.data
    print(empty.height, empty["rateable_value"].sum(), empty["holder"].count())
    ```

    ```text
    174 1989340 102
    ```

=== "Command line"

    ```bash
    whyqd schema derive measured.data
    whyqd crosswalk new --source measured.schema --destination empty.json --output maldon.crosswalk
    whyqd crosswalk add maldon.crosswalk "DELETE_ROWS < [47, 48, 96, 97, 145, 146, 180]"
    whyqd crosswalk add maldon.crosswalk "UNITE > 'address' < ', '::['Addr1', 'Addr2', 'Addr3', 'Addr4']"
    whyqd crosswalk add maldon.crosswalk "RENAME > 'postcode' < ['Postcode']"
    whyqd crosswalk add maldon.crosswalk "RENAME > 'rateable_value' < ['Current Rv']"
    whyqd crosswalk add maldon.crosswalk "RENAME > 'description' < ['Vo Descrip']"
    whyqd crosswalk add maldon.crosswalk "RENAME > 'holder' < ['Account Holder1']"
    whyqd transform run maldon.crosswalk measured.data --output empty.parquet
    ```

    ```text
    174 rows, 5 columns.
    Field           Type     Rows filled
    address         string   174
    postcode        string   174
    rateable_value  integer  174
    description     string   174
    holder          string   102
    Wrote empty.parquet.
    Wrote empty.transform.
    ```

None of these settings will survive. If next month's list has one more property, the page numbers are on different rows.
If somebody widens a column before they print it, we measure everything again. We have a table of March 2026, and no way
to produce April's without doing the work twice.

### Know what is still wrong

There are three things that no setting can correct:

- **One address runs into another.** The first line of it is so long that it's printed up against the second, as
  `TAVERN GARAGETHE CAUSEWAY`. We get *Tavern Garagethe*, in *Causeway*.
- **Some names may be incomplete in the PDF itself.** The holder of a car park on Bradwell Airfield is
  `NUCLEAR DECOMMISSIONING`, which must be the Nuclear Decommissioning Authority. Is the rest of it in the spreadsheet?
  The page can't tell us.
- **There may be more.** The last column is called `Account Holder1`. It would be odd to number it, if there had never
  been a second.

### Ask for the spreadsheet

Every one of these questions has the same answer. Look at the PDF's properties, which any PDF reader will show you. It
says what made it:

```text
Microsoft® Excel® for Microsoft 365
```

**There was a spreadsheet.** It had cells for its columns, and no page numbers in the middle of them. It was saved as a
PDF, and we spent our time trying to turn it back.

That isn't unreasonable. A PDF looks finished. It looks the same on every computer, it is hard to change by accident,
and for a person who wants to read it, it's the better choice. The publisher may not know that anyone wants to do
anything else.

So tell them. Say what you want, and why:

> Thank you for publishing your list of empty business properties. I'd like to analyse it, and a PDF loses some of the
> text when I open it as a table. Could you send me the spreadsheet that it was made from, or publish it beside the PDF?

In England, Wales, and Northern Ireland, you can also ask formally. If you request a dataset under the Freedom of Information Act 2000,
and ask for it electronically, a public authority must provide it in a form that can be reused, as far as is reasonably
practicable.

## If this is your organisation

Look at the reports that you send each other. Somebody may be typing the numbers from one of them into a spreadsheet,
when it was made from a spreadsheet.

- **Publish the table as well as the page.** Save the workbook, or a CSV, beside the PDF. It serves everyone who isn't
  going to print it.
- **A PDF is for reading, and is where data stop.** Never make one a step between two of your own systems.
- **If a system offers only a PDF**, ask its supplier for an export. The data are in there, as something had to make the
  PDF, and they are yours.
- **Ask people what they do with what you send them.** It is the only way to find out that they're retyping it.

These four councils aren't unusual. [Dates](stockport.md) were changed by opening a file, a
[pound sign](amber-valley.md) by an encoding, a [reference](thurrock.md) by a spreadsheet, and a name by opening a
printed page. Ordinary people used ordinary software, and each program did what it was designed to do. What was
missing was somebody to say what the data should look like, and a way to check that they still did. That's what a
[schema](../workflow/destination-schema.md) is for.
