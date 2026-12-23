---
title: Extending whyqd
summary: Write a type or an action of your own, for something that whyqd does not do, and have it validated and recorded like any other.
authors:
  - Gavin Chait
tags: strategies, extension, types, actions, Python, packages
---
# Extending whyqd

**whyqd** has fifteen actions, and a dozen types. That is a limit on purpose, as a crosswalk that anybody can read is
worth more than one that can do anything. But your field has its own kinds of value, such as a postcode, a gene, or a
grid reference, and its own ways of writing them.

An **extension** is a type or an action that you write, in a Python package of its own. A definition that uses it says
so, and a transform records exactly which version ran.

## Do you need one?

Usually not. An extension is software, and somebody has to maintain it. Consider these first:

| You need to | Try |
|---|---|
| Use text that has an unusual number or date in it | A [policy](reading.md). It may accept more than you think |
| Change the structure of a table in an unusual way | Two crosswalks, with a [convenience schema](convenience.md) between them |
| Correct one value in one file | Nothing. [Ask the publisher](files.md), or leave it as it is |
| Calculate, summarise, or filter | Whatever uses your output. That is [analysis](curation.md), and not curation |
| Something that everyone would need | [Open an issue](https://github.com/whythawk/whyqd/issues), and it may become part of **whyqd** |

Write one if you will need it again and again, and if you can say exactly what it does in one sentence.

!!! tip "Strategy"
    An extension must do the same thing every time. **whyqd** validates a transform by running it again, so if your
    extension depends on today's date, a random number, or a website, nobody can confirm your output, and neither can you.

## Write a type

A type says which values are valid, and how to write each in one way. This one is for a UK postcode, which people write
as `po5 2se`, `PO52SE`, and `PO5 2SE`.

There are two files. The first describes the package, and registers what is in it:

!!! abstract "To follow the examples"
    Save these three files in a new folder:

    ```toml title="pyproject.toml"
    [project]
    name = "whyqd-premises"
    version = "1.0.0"
    dependencies = ["whyqd>=2.0"]

    [project.entry-points."whyqd.types"]
    ext_postcode = "whyqd_premises:Postcode"

    [project.entry-points."whyqd.actions"]
    EXT_PAD_REFERENCE = "whyqd_premises:PadReference"

    [build-system]
    requires = ["hatchling"]
    build-backend = "hatchling.build"
    ```

    ```python title="whyqd_premises.py"
    import polars as pl

    from whyqd.crosswalk.base import BaseSchemaAction
    from whyqd.models import FieldModel
    from whyqd.reading.extension import BaseExtensionType


    class Postcode(BaseExtensionType):
        """A UK postcode, in capitals, with one space."""

        dtype = pl.String
        advice = {
            "ext-not-a-postcode": (
                "is not a postcode",
                "ask the publisher, or specify it as a missing value",
            )
        }

        def read(self, *, cells, types, policy):
            text = self.steps(cells).str.to_uppercase().str.replace_all(" ", "")
            fits = text.str.contains("^[A-Z]{1,2}[0-9][A-Z0-9]?[0-9][A-Z]{2}$")
            blank = self.is_blank(cells)
            invalid = self.invalid(
                (
                    (pl.col(self.BLANK), None),
                    (pl.Series(fits.fill_null(False)), None),
                    (pl.lit(True), "ext-not-a-postcode"),
                )
            )
            checked = pl.DataFrame({self.BLANK: blank, self.TYPE: types}).with_columns(invalid)
            spaced = text.str.slice(0, text.str.len_chars() - 3) + " " + text.str.slice(-3)
            return self.outcome(checked, spaced)


    class PadReference(BaseSchemaAction):
        """Restore the leading zeros of a reference of ten digits."""

        def __init__(self):
            super().__init__()
            self.name = "EXT_PAD_REFERENCE"
            self.title = "Pad a reference"
            self.description = "Restore the leading zeros of a reference of ten digits."
            self.structure = [FieldModel]

        def transform(self, *, df, script):
            padded = pl.col(script.source[0].name).str.zfill(10)
            return df.with_columns(padded.alias(script.destination.name))
    ```

    ```csv title="premises.csv"
    Reference,Postcode
    130842,po5 2se
    99310,PO13AX
    ```

Every name begins with `ext_`, in capitals or not. None of **whyqd**'s own do, so yours can never be confused with one
that we add later.

`Postcode` extends `BaseExtensionType`, which needs one method, `read`. It is given a whole column, as a
[Polars](https://docs.pola.rs/) series, and returns an outcome for each cell:

- The blank cells, which are never invalid.
- The cells that fit, and the value of each.
- The cells that do not, with a code for the reason. `advice` has the message for each code: what is wrong, and the one
  thing to do about it.

Install it as you would any package. From the folder it is in:

```bash
pip install .
```

## Use it

A schema that uses an extension type names the package it comes from, and the versions that it accepts:

=== "Python"

    ```python
    import whyqd as qd

    schema_destination = qd.SchemaDefinition(
        source={
            "name": "premises",
            "extensions": [
                {
                    "name": "ext_postcode",
                    "kind": "type",
                    "distribution": "whyqd-premises",
                    "version": ">=1.0,<2",
                }
            ],
            "fields": [
                {"name": "ba_ref", "type": "string"},
                {"name": "postcode", "type": "ext_postcode"},
            ],
        }
    )
    schema_destination.save(path="premises.json")

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="premises.csv", mimetype="csv")
    datasource.save(path="premises.data")
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    schema_source.set(schema={"name": "source"})
    schema_source.save(path="premises.schema")
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(
        crosswalk={"name": "premises"},
        schema_source=schema_source,
        schema_destination=schema_destination,
    )
    crosswalk.actions.add_multi(
        terms=["RENAME > 'ba_ref' < ['Reference']", "RENAME > 'postcode' < ['Postcode']"]
    )
    crosswalk.save(path="premises.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    transform.save(path="premises.parquet")
    print(transform.data.rows())
    ```

    ```text
    [('130842', 'PO5 2SE'), ('99310', 'PO1 3AX')]
    ```

=== "Command line"

    ```json title="premises.json"
    {
      "formatVersion": "2.0",
      "name": "premises",
      "fields": [
        {"name": "ba_ref", "type": "string"},
        {"name": "postcode", "type": "string"}
      ]
    }
    ```

    Specify the extension, which fills in its package and the versions it accepts, and then use its type:

    ```bash
    whyqd schema set premises.json --extension ext_postcode
    whyqd schema field premises.json postcode --type ext_postcode
    whyqd source derive premises.csv
    whyqd schema derive premises.data
    whyqd crosswalk new --source premises.schema --destination premises.json --output premises.crosswalk
    whyqd crosswalk add premises.crosswalk "RENAME > 'ba_ref' < ['Reference']"
    whyqd crosswalk add premises.crosswalk "RENAME > 'postcode' < ['Postcode']"
    whyqd transform run premises.crosswalk premises.data --output premises.parquet
    ```

    ```text
    2 rows, 2 columns.
    Field     Type          Rows filled
    ba_ref    string        2
    postcode  ext_postcode  2
    Wrote premises.parquet.
    Wrote premises.transform.
    ```

=== "Agent"

    An agent can write an extension, and it is a good use of one. **Tell it** what is valid, what is not, and what each
    should look like at the end, with real examples of all three.

    **Check** it as you would any software, with values that should fail. If you cannot review the code, find someone who
    can, as it will change your data every time it runs.

From here, it is like any other type. A value that is not a postcode is an error, in your own words, with the number of
cells and the first row:

```text
Error: Field `postcode`: 1 cell of shape `unknown`, at line 2, is not a postcode. Ask the publisher, or specify it as a missing value. [whyqd:ext-not-a-postcode]
```

## Write an action

An action creates a destination field from source fields. `PadReference`, in the same file, restores the zeros that
Excel removes from a reference. It is right only if every reference has ten digits, which the publisher can tell you.

It needs four descriptions and a method:

| | Is |
|---|---|
| `name` | What you write in a script. It is the name it is registered under |
| `title`, `description` | What it does, for whoever reads the crosswalk |
| `structure` | What its source can be. `[FieldModel]` is a field |
| `transform` | The work. It is given the table so far, and returns it with one more column |

It extends `BaseSchemaAction`, as `RENAME` and `UNITE` do. To assign terms, extend `BaseCategoryAction`, and to remove or
pivot rows, `BaseMorphAction`.

A crosswalk names the extensions that its actions come from, before it uses them:

```python
crosswalk = qd.CrosswalkDefinition()
crosswalk.set(
    crosswalk={
        "name": "premises",
        "extensions": [
            {
                "name": "EXT_PAD_REFERENCE",
                "kind": "action",
                "distribution": "whyqd-premises",
                "version": ">=1.0,<2",
            }
        ],
    },
    schema_source=schema_source,
    schema_destination=schema_destination,
)
crosswalk.actions.add(term="EXT_PAD_REFERENCE > 'ba_ref' < ['Reference']")
```

The reference `130842` is then `0000130842`. At the command line, specify the extension as you create the crosswalk, by
`whyqd crosswalk new … --extension EXT_PAD_REFERENCE`, or for one you have, by `whyqd crosswalk set FILE --extension
EXT_PAD_REFERENCE`, and then add the action.

## Share it

A definition that uses an extension cannot be imported without it. The error names the package, and the versions that
will do, so publish yours where other people can install it.

A transform records the exact version that ran. If somebody validates it with a later one, and the output is different,
validation fails, as it should.

**If your extension uses anything apart from its code**, such as a list of postcodes, or a trained model, that can change
while its version does not. Return something that identifies it, such as its checksum, from a method named `data`. The
transform records that too.
