---
title: Define a destination schema
summary: Define the fields, types, constraints, and terms that your destination data must conform to.
authors:
  - Gavin Chait
tags: workflow, schema, constraints, categories, term list
---
# Define a destination schema

A **destination schema** describes the structural organisation of the data you need. If your data conform to it, you can
develop your software and analysis without any data being present.

The objective is not only to define a structure for your data, but also to provide reference and contextual information
for anyone using it. In a research context, definitions are critical to avoid ambiguity, ensure replication, and build
trust.

A schema is a choice, and it is yours. Where there is a standard for your kind of data, start from it, as data that
conform to a shared schema can be combined with anyone else's.

You define a destination schema once, and use it for every source. We'll define one for business rates, to which the
data from Portsmouth, West Berkshire, or any other council could conform:

| ba_ref       | relief | relief_start | rateable_value |
|:-------------|:-------|:-------------|---------------:|
| 177500080710 | RET    | 2019-04-01   |           8600 |

## Define the fields

A schema needs a `name`, and at least one field. Each field needs a `name` and a `type`. Everything else is optional,
but try and be as helpful as possible to "future-you". You'll thank yourself later.

=== "Python"

    ```python
    import whyqd as qd

    schema_destination = qd.SchemaDefinition()
    schema_destination.set(
        schema={
            "name": "rates",
            "title": "Business rates",
            "description": "The relief awarded to each business property, from any council.",
        }
    )
    schema_destination.fields.add_multi(
        terms=[
            {
                "name": "ba_ref",
                "type": "string",
                "description": "The council's reference for the property. It may be on several rows.",
                "constraints": {"required": True},
            },
            {
                "name": "relief",
                "type": "string",
                "description": "The type of relief, if there is one.",
            },
            {
                "name": "relief_start",
                "type": "date",
                "description": "When the relief, or otherwise the account, started.",
            },
            {
                "name": "rateable_value",
                "type": "number",
                "description": "The property's value for tax.",
                "currency": "GBP",
            },
        ]
    )
    schema_destination.save(path="rates.json")
    ```

=== "Command line"

    A destination schema is a JSON file. Write this one in a text editor:

    ```json title="rates.json"
    {
      "formatVersion": "2.0",
      "name": "rates",
      "title": "Business rates",
      "description": "The relief awarded to each business property, from any council.",
      "fields": [
        {
          "name": "ba_ref",
          "type": "string",
          "description": "The council's reference for the property. It may be on several rows.",
          "constraints": {"required": true}
        },
        {
          "name": "relief",
          "type": "string",
          "description": "The type of relief, if there is one."
        },
        {
          "name": "relief_start",
          "type": "date",
          "description": "When the relief, or otherwise the account, started."
        },
        {
          "name": "rateable_value",
          "type": "number",
          "description": "The property's value for tax.",
          "currency": "GBP"
        }
      ]
    }
    ```

    Then confirm that it is as you intended:

    ```bash
    whyqd schema show rates.json
    ```

    ```text
    Field           Type    Required  Categories  Policy
    ba_ref          string  yes
    relief          string
    relief_start    date
    rateable_value  number
    ```

=== "Agent"

    If you have a destination schema already, name its file. If not, work it out together, in your own terms.

    **Tell it** what each row of your data is, what each field means, and what must always be there:

    > I want one list of business rates relief from every council, starting with Portsmouth. Each row is a property,
    > with the council's reference, the type of relief, when it started, and the rateable value. There's always a
    > reference. The rest may be missing.

    **It should report** a schema for you to review, with its reasons for anything you did not say.

    **Check** the descriptions. They are for whoever uses the data next, so they should say what you mean, in your
    words.

By convention, names are in *snake_case* (`field_1`) or *camelCase* (`fieldOne`), but that can only be a recommendation.

### Types

| Type | Contains |
|---|---|
| `string` | Any text. References are text too, even if they have only digits, so that `0000130842` keeps its zeros |
| `number`, `integer` | Any number, or only whole ones. `currency` describes what its amounts are in |
| `boolean` | `true` or `false` |
| `date`, `datetime`, `time` | A date, a date with a time, or a time of day, in ISO 8601 format |
| `year`, `quarter`, `month` | A period of time |
| `list` | Several values in each row, all of one type, which is its `itemType` |

[Types](../api/dtypes.md) describes each of them.

### Constraints

| Constraint | Means |
|---|---|
| `required` | Every row must have a value |
| `unique` | No two rows can have the same value |
| `minimum`, `maximum` | The least and greatest numbers allowed |
| `minLength`, `maxLength` | The fewest and most characters allowed |
| `enum` | The field's categories, which are the terms its values may be. In Python, read them as `constraints.category` |
| `default` | The category for a row that has none of the source terms you assign |

!!! warning
    Constrain only what must be true. If a value does not meet a constraint, the transform fails, and nothing is saved.

## Define the terms

`relief` is a category. The UK government has official names for the
[types of relief](https://www.gov.uk/apply-for-business-rate-relief). Unsurprisingly, only by accident do any local
authorities actually use these terms when awarding a relief, so the destination needs one term for each. There are two
ways to define them.

**List them in the schema**, if nobody else needs them. They are the field's `enum`:

```json
{"name": "relief", "type": "string", "constraints": {"enum": [{"name": "small_business"}, {"name": "charity"}]}}
```

**Reference a term list**, if they are shared, or will change. A **term list** is a list of terms at one version. It may
be a published one, such as an ontology or a list of countries, or your own. The schema records which version it used,
and you can [prepare a correspondence](correspondence.md), which assigns the terms of any number of sources to it.

Types of relief change with every budget, so we'll use a term list:

=== "Python"

    ```python
    relief_types = qd.TermListDefinition()
    relief_types.set(
        term_list={
            "name": "relief_types",
            "title": "Types of business rates relief",
            "release": "2026",
            "terms": [
                {"code": "SBR", "label": "Small business"},
                {"code": "CHA", "label": "Charity"},
                {"code": "RET", "label": "Retail, hospitality and leisure"},
                {"code": "EMP", "label": "Empty property"},
                {"code": "CAS", "label": "Community amateur sports club"},
            ],
        }
    )
    relief_types.save(path="relief_types.termlist")
    ```

=== "Command line"

    Write the list in a text editor:

    ```json title="relief_types.termlist"
    {
      "formatVersion": "2.0",
      "name": "relief_types",
      "title": "Types of business rates relief",
      "release": "2026",
      "terms": [
        {"code": "SBR", "label": "Small business"},
        {"code": "CHA", "label": "Charity"},
        {"code": "RET", "label": "Retail, hospitality and leisure"},
        {"code": "EMP", "label": "Empty property"},
        {"code": "CAS", "label": "Community amateur sports club"}
      ]
    }
    ```

    ```bash
    whyqd termlist show relief_types.termlist
    ```

    ```text
    relief_types 2026: 5 terms.
    Term  Label
    SBR   Small business
    CHA   Charity
    RET   Retail, hospitality and leisure
    EMP   Empty property
    CAS   Community amateur sports club
    ```

=== "Agent"

    **Tell it** which terms you need, and who decides what they are:

    > There are five types of relief I care about: small business, charity, retail, empty property, and amateur sports
    > clubs. The government changes them every year, so I need to know which year's list I used.

    **It should report** a term list with a version, and the terms in it.

    **Check** that it has not added any. If the agent knows of a published list that has the same terms, use that
    instead, but ask where it is, and look at it yourself.

To derive a term list from a published ontology or concept scheme, use `TermListDefinition.derive_model`, or
`whyqd termlist derive`.

### Store the term list

A schema references a term list by its version and its checksum, and does not contain it. So **whoever uses the schema
needs the list too**. Without it, a schema that you imported yesterday is an error today, with the code
[`reference-missing`](../codes/terms.md#reference-missing).

Store a copy, so that **whyqd** always finds it. First, choose a folder, and set the environment variable `WHYQD_STORE`
to its path, as [Installation](../installation.md) describes. Then store the list, and reference it:

=== "Python"

    ```python
    relief_types.store()
    schema_destination.fields.update(
        term={
            "name": "relief",
            "type": "string",
            "termList": relief_types.reference(source="relief_types.termlist"),
            "termValue": "code",
        }
    )
    schema_destination.set(schema={"name": "rates"})
    schema_destination.save(path="rates.json")
    print(len(schema_destination.fields.get(name="relief").constraints.category), "categories")
    ```

    ```text
    5 categories
    ```

    `set` finds the list, and derives the field's categories from it.

=== "Command line"

    ```bash
    whyqd termlist store relief_types.termlist
    whyqd schema field rates.json relief --term-list relief_types.termlist --term-value code
    whyqd schema show rates.json
    ```

    ```text
    Field           Type    Required  Categories  Policy
    ba_ref          string  yes
    relief          string            5
    relief_start    date
    rateable_value  number
    ```

=== "Agent"

    **Tell it** to store a copy of the list, and what you want in your data: the code, such as `SBR`, or the label.

    **It should report** five categories for `relief`, and where it stored the list.

`termValue` is what your data contain for each term: its `iri`, its `code`, or its `label`. This list is private, so its
terms have no IRI, and we use the code.

If you would rather not store a copy, specify the list each time: `term_lists=[relief_types]` in Python, or
`--reference relief_types.termlist` at the command line. If you share the schema, share the list with it.

If no field references a term list, you do not need a correspondence, and can go straight to
[the crosswalk](crosswalk.md).

!!! abstract "API"
    For every parameter, see [SchemaDefinition](../api/schema.md), [Fields](../api/field.md), and
    [TermListDefinition](../api/termlist.md), or `whyqd schema --help` and `whyqd termlist --help`.
