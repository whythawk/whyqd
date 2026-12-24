---
title: Case study - Thurrock, and an identifier that is not a number
summary: One council's reference for a property, in three forms in two years, and how a schema finds what a spreadsheet has taken away.
authors:
  - Gavin Chait
tags: case study, identifiers, references, leading zeros, Excel, constraints, curation
---
# Thurrock: an identifier is not a number

A reference is the most valuable thing in a list. Names are spelled differently, addresses are abbreviated, and people
move. The reference is what tells you that this property, in this list, is the same one that was in the last.

Thurrock Council publishes a list of the properties that have a relief from business rates. Each has a reference of
fourteen digits. For our [openLocal.uk](https://openlocal.uk) project, we join each list to the one before it by that
reference, to find out what has changed.

Over two years, we received the same reference in three different forms.

!!! abstract "To follow the examples"
    Save these files in a new folder, as `autumn_2024.xlsx` and `autumn_2025.xlsx`:

    - [Business rates reliefs in Thurrock, October 2024](https://github.com/whythawk/whyqd/blob/331a69a4cd459107fd6ebdde969be65e34f49c12/tests/data/sample/thurrock/business-rates-20241021-reliefs.xlsx)
      and [November 2025](https://github.com/whythawk/whyqd/blob/331a69a4cd459107fd6ebdde969be65e34f49c12/tests/data/sample/thurrock/business-rates-20251123-reliefs.xlsx),
      five columns of the lists from Thurrock Council, without names and addresses. The council didn't date these lists,
      so the dates are when each workbook was created

    And this one, as `reliefs.json`. It is the destination schema:

    ```json title="reliefs.json"
    {
      "name": "reliefs",
      "title": "Business rates reliefs",
      "description": "Each property that has a relief, and since when.",
      "fields": [
        {
          "name": "reference",
          "type": "string",
          "title": "Reference",
          "description": "The council's reference for the property, of fourteen digits.",
          "constraints": {"required": true, "minLength": 14, "maxLength": 14}
        },
        {
          "name": "property",
          "type": "string",
          "title": "Property",
          "description": "The last seven digits of the reference."
        },
        {"name": "relief", "type": "string", "title": "Relief"},
        {"name": "start", "type": "date", "title": "Start"}
      ]
    }
    ```

## What we found

This is one property, in the four lists that we collected:

| List | Reference | Stored as |
|---|---|---|
| January 2024 | `15652100058344` | One number |
| May 2024 | `15652100058344` | One number |
| October 2024 | `1565`, `210`, `0058344` | Text, in three columns |
| November 2025 | `1565`, `210`, `58344` | Three numbers, in three columns |

Only the first of the three columns has a name. Give all of them one as you import the lists, and look at the last two:

=== "Python"

    ```python
    import whyqd as qd

    NAMES = ["Scheme", "Area", "Property", "Relief", "Start"]
    sources = {}
    for name in ["autumn_2024", "autumn_2025"]:
        sources[name] = qd.DataSourceDefinition()
        sources[name].derive_model(source=f"{name}.xlsx", mimetype="xlsx", names=NAMES)
        sources[name].save(path=f"{name}.data")
        for row in sources[name].get_data().select(NAMES).rows()[:3]:
            print(row)
    ```

    ```text
    ('1565', '210', '0058344', 'Small Business Relief', '2020-11-07')
    ('1565', '130', '0187451', 'Small Business Relief', '2023-09-08')
    ('1565', '130', '0187495', 'Small Business Relief', '2022-08-09')
    ('1565', '210', '58344', 'Small Business Relief', '14/05/2024')
    ('1565', '130', '187451', 'Small Business Relief', '2023-08-09')
    ('1565', '130', '187495', 'Small Business Relief', '2022-09-08')
    ```

=== "Command line"

    ```bash
    whyqd source derive autumn_2024.xlsx --name Scheme --name Area --name Property --name Relief --name Start
    whyqd source show autumn_2024.data --rows 2:4
    ```

    ```text
    Row  Index  A Scheme  B Area  C Property  D Relief               E Start
    2    0      1565      210     0058344     Small Business Relief  2020-11-07
    3    1      1565      130     0187451     Small Business Relief  2023-09-08
    4    2      1565      130     0187495     Small Business Relief  2022-08-09
    ```

    ```bash
    whyqd source derive autumn_2025.xlsx --name Scheme --name Area --name Property --name Relief --name Start
    whyqd source show autumn_2025.data --rows 2:4
    ```

    ```text
    Row  Index  A Scheme  B Area  C Property  D Relief               E Start
    2    0      1565      210     58344       Small Business Relief  14/05/2024
    3    1      1565      130     187451      Small Business Relief  2023-08-09
    4    2      1565      130     187495      Small Business Relief  2022-09-08
    ```

(The names are ours. The council doesn't say what the parts are.)

In 2025, the zeros have gone, and so has something else. The second property's relief started on 8 September 2023, and is
now on 9 August. **One event can do both.** Open the list from a CSV, on a computer set to American dates, and Excel
decides what every cell is. `0187451` looks like a number, so it becomes one, and a number has no zeros in front of it. The dates are
[swapped](../strategies/reading.md#dates-that-excel-has-swapped) at the same time, as they were
[in Stockport](stockport.md).

### Why it changed at all

The reference itself never changed. It is the same fourteen digits, for the same property. What changed is how the list
was taken out of the council's system, and what it passed through afterwards.

You can see the same thing elsewhere in the council's data. In May 2024, we also had its list of what each property
pays. Every amount in it begins with `ú`, as in `ú20,750.00`. In the encoding that Windows uses, the number 163 is a
pound sign. In the one that MS-DOS used, it is `ú`. Somewhere on its way to us, that list had passed through software
that still used an encoding from the 1980s.

## What it could have cost

Put the three parts together, and you have a reference. It is easy, and in 2025 it would have been wrong for 833 of the
2,569 rows, a third of them. `1565`, `210`, and `58344` make `156521058344`, which looks like a reference, and belongs
to nothing.

This is what happens when you then join that list to the one before it. Of the 2,088 properties in it:

| | Found in the 2024 list | Not found |
|---|---|---|
| As the workbook has them | 1,266 | 822 |
| With the zeros restored | 1,856 | 232 |

**590 properties would have lost their history.** Each would have appeared to give up its relief in 2024, and a new
property would have appeared in its place. If you were studying whether small businesses were surviving, you would have
found a disaster, and it would have been a spreadsheet.

There is no error in any of this. A reference that is not found is perfectly normal, because properties do come and go.

## What we decided

### Say what a reference is, and let the schema find the rest

A field that is a `string` accepts any text. So say what you know about it. The destination schema has a
[constraint](../workflow/destination-schema.md): a reference has exactly fourteen characters. Then try the easy way:

=== "Python"

    ```python
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=sources["autumn_2025"].get)
    schema_source.set(schema={"name": "autumn_2025"})
    schema_source.fields.update(
        term={
            "name": "Start",
            "type": "date",
            "policy": {"format": "dd/MM/yyyy", "rules": {"cellFormats": {"d": "yyyy-dd-MM"}}},
        }
    )
    schema_source.save(path="autumn_2025.schema")
    schema_destination = qd.SchemaDefinition(source="reliefs.json")
    joined = qd.CrosswalkDefinition()
    joined.set(schema_source=schema_source, schema_destination=schema_destination)
    joined.actions.add_multi(
        terms=[
            "UNITE > 'reference' < ''::['Scheme', 'Area', 'Property']",
            "RENAME > 'relief' < ['Relief']",
            "RENAME > 'start' < ['Start']",
        ]
    )
    joined.save(path="joined.crosswalk")
    transform = qd.TransformDefinition(crosswalk=joined, data_source=sources["autumn_2025"].get)
    for finding in transform.diagnose().findings:
        print(finding.kind, finding.code, finding.field)
    ```

    ```text
    error constraint-min-length reference
    warning stored-as-other-type Scheme
    warning stored-as-other-type Area
    warning stored-as-other-type Property
    ```

=== "Command line"

    ```bash
    whyqd schema derive autumn_2025.data
    whyqd schema field autumn_2025.schema Start --type date --format dd/MM/yyyy --cell-format yyyy-dd-MM
    whyqd crosswalk new --source autumn_2025.schema --destination reliefs.json --output joined.crosswalk
    whyqd crosswalk add joined.crosswalk "UNITE > 'reference' < ''::['Scheme', 'Area', 'Property']"
    whyqd crosswalk add joined.crosswalk "RENAME > 'relief' < ['Relief']"
    whyqd crosswalk add joined.crosswalk "RENAME > 'start' < ['Start']"
    ```

    ```bash
    whyqd transform run joined.crosswalk autumn_2025.data --output reliefs.parquet
    ```

    ```text
    Error: `autumn_2025.xlsx::non-domestic_rates_reliefs_-_bu` does not conform to `reliefs`: 1 error in 1 field. Correct each error in the report, and run the transform again. [whyqd:transform-failed]
      `reference`: 833 cells, first at row 2 (constraint-min-length)
    `whyqd transform diagnose` shows each, and prints cells of the data.
    ```

**The transform fails, and that is what you want.** An error in 833 cells is far better than 590 lost histories that
nobody notices. One constraint did that.

**whyqd** also [warns you](../strategies/reading.md#what-you-are-warned-about) that the workbook stores all three parts as
numbers. That warning would have been there without the constraint. But it says only that something *may* have been lost,
and it's easy to pass over.

### Restore the zeros, from evidence

How many zeros? We didn't have to guess, because the 2024 list has them. Every one of its 2,399 references has a first
part of four digits, a second of three, and a third of seven. When we restore the 2025 list's third part to seven digits,
most of its properties are found in 2024's, which is what you would expect of the same council a year later.

If you have no earlier list, ask the publisher. Don't count the digits of the longest one you have, and hope.

**whyqd** has no action that restores zeros, so this needs an [extension](../strategies/extend.md). It is one short file,
and another to describe it:

!!! abstract "The extension"
    Save these in the same folder:

    ```toml title="pyproject.toml"
    [project]
    name = "whyqd-references"
    version = "1.0.0"
    dependencies = ["whyqd>=2.0"]

    [project.entry-points."whyqd.actions"]
    EXT_PAD_SEVEN = "whyqd_references:PadSeven"

    [build-system]
    requires = ["hatchling"]
    build-backend = "hatchling.build"
    ```

    ```python title="whyqd_references.py"
    import polars as pl

    from whyqd.crosswalk.base import BaseSchemaAction
    from whyqd.models import FieldModel


    class PadSeven(BaseSchemaAction):
        """Restore the leading zeros of a number of seven digits."""

        def __init__(self):
            super().__init__()
            self.name = "EXT_PAD_SEVEN"
            self.title = "Pad to seven digits"
            self.description = "Restore the leading zeros of a number of seven digits."
            self.structure = [FieldModel]

        def transform(self, *, df, script):
            padded = pl.col(script.source[0].name).str.zfill(7)
            return df.with_columns(padded.alias(script.destination.name))
    ```

Install it from that folder, with `pip install .`, and use it before `UNITE`:

=== "Python"

    ```python
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(
        crosswalk={
            "name": "autumn_2025",
            "extensions": [
                {
                    "name": "EXT_PAD_SEVEN",
                    "kind": "action",
                    "distribution": "whyqd-references",
                    "version": ">=1.0.0,<2",
                }
            ],
        },
        schema_source=schema_source,
        schema_destination=schema_destination,
    )
    crosswalk.actions.add_multi(
        terms=[
            "EXT_PAD_SEVEN > 'property' < ['Property']",
            "UNITE > 'reference' < ''::['Scheme', 'Area', 'property']",
            "RENAME > 'relief' < ['Relief']",
            "RENAME > 'start' < ['Start']",
        ]
    )
    crosswalk.save(path="autumn_2025.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=sources["autumn_2025"].get)
    transform.process()
    transform.save(path="reliefs.parquet")
    for row in transform.data.select("reference", "start").rows()[:3]:
        print(row[0], row[1])
    ```

    ```text
    15652100058344 2024-05-14
    15651300187451 2023-09-08
    15651300187495 2022-08-09
    ```

=== "Command line"

    ```bash
    whyqd crosswalk new --source autumn_2025.schema --destination reliefs.json --extension EXT_PAD_SEVEN --output autumn_2025.crosswalk
    whyqd crosswalk add autumn_2025.crosswalk "EXT_PAD_SEVEN > 'property' < ['Property']"
    whyqd crosswalk add autumn_2025.crosswalk "UNITE > 'reference' < ''::['Scheme', 'Area', 'property']"
    whyqd crosswalk add autumn_2025.crosswalk "RENAME > 'relief' < ['Relief']"
    whyqd crosswalk add autumn_2025.crosswalk "RENAME > 'start' < ['Start']"
    whyqd transform run autumn_2025.crosswalk autumn_2025.data --output reliefs.parquet
    ```

    ```text
    2569 rows, 4 columns.
    Field      Type    Rows filled
    reference  string  2569
    property   string  2569
    relief     string  2569
    start      date    2569
    Warning: `stored-as-other-type` in 3 fields, 7707 cells: `Scheme`, `Area`, and `Property`.
    `whyqd transform diagnose autumn_2025.crosswalk autumn_2025.data` describes each, and prints cells of the data.
    Wrote reliefs.parquet.
    Wrote reliefs.transform.
    ```

Every reference has fourteen digits again, and the second property's relief starts on 8 September, as it did in 2024.

We used to do this in a separate program, before **whyqd** saw the file. It is better here. Anyone who reads the
crosswalk can see that the references were changed, how, and in what order.

## If this is your organisation

You have identifiers of your own, for customers, products, assets, or people. Each of them is somewhere in a
spreadsheet.

- **An identifier is a name.** It may be made of digits, but you'll never add two of them together. Store it as text,
  everywhere, and in every export.
- **Keep it in one piece.** If its parts mean something, publish them in columns of their own, *as well as* the whole.
- **Write down what a valid one looks like**, and check it wherever data arrive. Its length is a good start, and it is
  usually enough to find lost zeros.
- **If you are designing a new one, don't begin it with a zero.** Begin it with a letter, and no spreadsheet will ever
  mistake it for a number.
- **Join before you trust.** When a new list arrives, count how many identifiers were in the last one. If that number
  falls suddenly, look at the identifiers before you look for a reason in the world.

[Common gotchas](../strategies/gotchas.md#a-reference-has-lost-its-zeros) has the short version. Thurrock's other two
lists are used in [Reusing crosswalks](../strategies/reuse.md), which shows how to use one list's definitions for the
next.
