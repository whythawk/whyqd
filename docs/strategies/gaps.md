---
title: Source data gaps, ranges, and inconsistency
summary: Preserve what gaps, ranges, and approximations tell you, while still producing a field of valid numbers.
authors:
  - Gavin Chait
tags: strategies, missing values, ranges, approximations, validation
---
# Source data gaps, ranges, and inconsistency

When you [specify a type](reading.md), some values will not fit it. Your destination field is a `number`, and most of the
column is. Then there is a `..`, and a `<0.2`.

It is tempting to make them go away. But anything you do to force data into compliance risks making them less accurate,
and each of these is telling you something:

| You see | It may mean | If you force it |
|---|---|---|
| `..`, `-`, `n/a`, or nothing | Nobody knows. Or nobody asked, or it does not apply | A zero says that somebody measured it, and found none |
| `<2`, `>100` | The instrument, or the survey, cannot measure beyond that. Or a small number was hidden, to protect people | `2` is wrong, and so is `0` |
| `20-30` | The value was collected as a range, or put into one on purpose | The middle of the range was never measured |
| `2007-2008` | A financial year, a school year, or a survey that took two years | Either year is wrong by half |
| `approx. 500`, `500*` | There is a condition, and probably a note that explains it | The condition is lost |

**whyqd** will not do it for you. If it cannot coerce a value to its field's type, the transform fails, and says which
values and how many. What happens next is your decision, and there are three you can defend.

## Decide what the field is for

**Preserve the text**, if people will read it. Make the destination field a `string`. Nothing is lost, and nothing can be
added up.

**Specify them as missing values**, if the number is all that matters. Every value that is not a number is then empty,
and the reason is lost.

**Use two fields**, if both matter: one for the number, and one for why there is none. It takes one more action, and is
usually the right answer.

## Use two fields

These are four invented rows, of the sort that a health survey publishes:

| Country | Prevalence (%) |
|---|---|
| A | 0.4 |
| B | <0.2 |
| C | .. |
| D | 24.1 |

!!! abstract "To follow the examples"
    Save these rows in a new folder, as `survey.csv`:

    ```csv title="survey.csv"
    Country,Prevalence (%)
    A,0.4
    B,<0.2
    C,..
    D,24.1
    ```

Import the data, and derive a source schema. Then define a destination schema, with a number and a note:

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="survey.csv", mimetype="csv")
    datasource.save(path="survey.data")
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    schema_source.set(schema={"name": "survey"})
    schema_source.fields.set_categories(name="Prevalence (%)", terms=datasource.get_data())
    schema_source.save(path="survey.schema")

    prevalence = qd.SchemaDefinition(
        source={
            "name": "prevalence",
            "missingValues": ["..", "<0.2"],
            "fields": [
                {"name": "country", "type": "string"},
                {"name": "prevalence", "type": "number", "description": "Per cent of adults."},
                {
                    "name": "note",
                    "type": "string",
                    "description": "Why there is no number.",
                    "constraints": {"enum": [{"name": "not known"}, {"name": "below 0.2"}]},
                },
            ],
        }
    )
    prevalence.save(path="prevalence.json")
    ```

=== "Command line"

    ```bash
    whyqd source derive survey.csv
    whyqd schema derive survey.data
    whyqd schema field survey.schema "Prevalence (%)" --categories-from survey.data
    ```

    Write the destination schema in a text editor:

    ```json title="prevalence.json"
    {
      "formatVersion": "2.0",
      "name": "prevalence",
      "missingValues": ["..", "<0.2"],
      "fields": [
        {"name": "country", "type": "string"},
        {"name": "prevalence", "type": "number", "description": "Per cent of adults."},
        {
          "name": "note",
          "type": "string",
          "description": "Why there is no number.",
          "constraints": {"enum": [{"name": "not known"}, {"name": "below 0.2"}]}
        }
      ]
    }
    ```

=== "Agent"

    **Tell it** what each of them means, and that it matters:

    > In the prevalence column, two dots means nobody knows, and <0.2 means it was too low to measure. Those aren't the
    > same, and I don't want to lose either. I still need to be able to average the numbers.

    **It should report** two fields: one for the number, and one that says why a number is missing.

    **Check** that it has not replaced either with a zero, or with `0.2`.

The **destination** schema specifies the missing values, and not the source schema. Its number is then empty for both,
while the source still has the text for an action to read:

=== "Python"

    ```python
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(
        crosswalk={"name": "survey"}, schema_source=schema_source, schema_destination=prevalence
    )
    crosswalk.actions.add_multi(
        terms=[
            "RENAME > 'country' < ['Country']",
            "RENAME > 'prevalence' < ['Prevalence (%)']",
            "CATEGORISE > 'note'::'not known' < 'Prevalence (%)'::['..']",
            "CATEGORISE > 'note'::'below 0.2' < 'Prevalence (%)'::['<0.2']",
        ]
    )
    crosswalk.save(path="survey.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    transform.save(path="survey.parquet")
    for row in transform.data.rows():
        print(row)
    ```

    ```text
    ('A', 0.4, None)
    ('B', None, 'below 0.2')
    ('C', None, 'not known')
    ('D', 24.1, None)
    ```

=== "Command line"

    ```bash
    whyqd crosswalk new --source survey.schema --destination prevalence.json --output survey.crosswalk
    whyqd crosswalk add survey.crosswalk "RENAME > 'country' < ['Country']"
    whyqd crosswalk add survey.crosswalk "RENAME > 'prevalence' < ['Prevalence (%)']"
    whyqd crosswalk add survey.crosswalk "CATEGORISE > 'note'::'not known' < 'Prevalence (%)'::['..']"
    whyqd crosswalk add survey.crosswalk "CATEGORISE > 'note'::'below 0.2' < 'Prevalence (%)'::['<0.2']"
    whyqd transform run survey.crosswalk survey.data --output survey.parquet
    ```

    ```text
    4 rows, 3 columns.
    Field       Type    Rows filled
    country     string  4
    prevalence  number  2
    note        string  2
    Wrote survey.parquet.
    Wrote survey.transform.
    ```

=== "Agent"

    **Check** the totals. Every row should have a number, or a note, and none should have both.

The field can be averaged, and anyone who does so can see what they have left out.

This suits a column with a few such values. If every other cell is different, such as a range for each row, preserve the
text, and tell whoever uses it.

## What counts as valid

There is no universal standard. If *you* declare a dataset valid, it may not be valid for *my* requirements. What
**whyqd** validates is that the data conform to the schema you defined, and came from the source you cited. Whether the
schema asks the right question is yours to judge.

So describe what you decided, in the field's `description`, or as the action's `reason`. It is difficult to predict every
use for your data. The least you can do is tell people what you did to them.
