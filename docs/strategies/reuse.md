---
title: Reusing crosswalks and correspondences
summary: Use the definitions and mappings you have already written for the next file, whoever published it, and find only what is new.
authors:
  - Gavin Chait
tags: strategies, reuse, crosswalk, correspondence, schema, policy
---
# Reusing crosswalks and correspondences

The last strategy in [data curation](curation.md) is to make the others worth doing only once.

The first source takes the most work. You learn what its columns mean, what its publisher calls things, and how they
write a date, and then you record each decision in a definition. The next source should need only the decisions you
have not made yet.

Crosswalks are deliberately distinct from transforms. A crosswalk contains only the definitions of two schemas, and the
actions that relate them, so it works on any source data that conform to its source schema. How much you can reuse
depends on what has changed:

| Your next source | Reuse | What is left to do |
|---|---|---|
| The same columns, and the same terms | The whole crosswalk | Run it |
| The same columns, and a [new term](#the-next-file-from-the-same-publisher) | The crosswalk, with its source schema updated | Map the term |
| The same publisher, and a column added | The whole crosswalk, which ignores the new column | Run it, or add an action for the column |
| The same publisher, and a column renamed or removed, reported as [`column-missing`](../codes/crosswalks.md#column-missing) | The crosswalk, with its source schema updated | [Correct any action](../workflow/crosswalk.md#repair-a-saved-crosswalk) that uses that column |
| [Another publisher](#a-file-from-another-publisher) | The destination schema, its term list, and your correspondence | Derive a source schema, write a crosswalk, and map the new terms |

!!! tip "Strategy"
    If you expect more than one source, define your terms in a [term list](../workflow/destination-schema.md#define-the-terms),
    and map them in a [correspondence](../workflow/correspondence.md), even if the first source has only a few.

    It is more work once, and it is safer every time after. If a new source has a term that a correspondence does not
    map, the transform fails. If the terms are written in the crosswalk's scripts instead, a new one is only a warning,
    and its rows have no term.

!!! abstract "To follow the examples"
    Continue in the folder you used for the [workflow](../workflow/correspondence.md), with `rates.json`,
    `reliefs.correspondence`, and `portsmouth.crosswalk`, and with `WHYQD_STORE` set. Save these files there, as
    `thurrock_january.xlsx`, `thurrock_may.xlsx`, and `south_hams.xlsx`:

    - [Business rates reliefs in Thurrock, January 2024](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/sample/thurrock/business-rates-20240112-reliefs.xlsx)
      and [May 2024](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/sample/thurrock/business-rates-20240523-reliefs.xlsx),
      three columns of the lists published by Thurrock Council
    - [Business rates in South Hams](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/sample/south-hams/south-hams-source.XLSX),
      published by South Hams District Council

## A file from another publisher

You have transformed Portsmouth's data, and now you have Thurrock's. Its columns are different, so it needs a source
schema and a crosswalk of its own. Import it, and derive the schema:

=== "Python"

    ```python
    import whyqd as qd

    COLUMNS = ["Property reference number", "Relief type", "Relief start date"]
    january = qd.DataSourceDefinition()
    january.derive_model(source="thurrock_january.xlsx", mimetype="xlsx", names=COLUMNS)
    january.save(path="thurrock_january.data")
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=january.get)
    schema_source.set(schema={"name": "thurrock"})
    schema_source.fields.set_categories(name="Relief type", terms=january.get_data())
    schema_source.fields.update(
        term={
            "name": "Relief start date",
            "type": "date",
            "policy": {"format": "dd/MM/yyyy", "rules": {"cellFormats": {"d": "yyyy-dd-MM"}}},
        }
    )
    schema_source.save(path="thurrock.schema")
    ```

=== "Command line"

    ```bash
    whyqd source derive thurrock_january.xlsx --name "Property reference number" --name "Relief type" --name "Relief start date"
    whyqd schema derive thurrock_january.data --output thurrock.schema
    whyqd schema field thurrock.schema "Relief type" --categories-from thurrock_january.data
    whyqd schema field thurrock.schema "Relief start date" --type date --format dd/MM/yyyy --cell-format yyyy-dd-MM
    ```

=== "Agent"

    **Tell it** what you have done before, and what is different about this file:

    > This is the same kind of list as Portsmouth's, but from Thurrock. I want it in the same form, using the relief
    > mappings we already have. Some of the start dates look wrong to me. A lot of reliefs seem to start on the 4th of
    > January, and I'd expect the 1st of April.

    **It should report** that the dates have probably been swapped, its evidence, and what it would specify.

    **Check** one of those dates with the council before you agree.

The names are the file's own, without a line break in the last one. The policy corrects dates that
[Excel has swapped](reading.md#dates-that-excel-has-swapped), which `whyqd source diagnose --propose` finds.

Now ask what your correspondence does not know:

=== "Python"

    ```python
    reliefs = qd.CorrespondenceDefinition(source="reliefs.correspondence")
    source_terms = schema_source.fields.source_terms(name="Relief type", terms=january.get_data())
    for finding in reliefs.diagnose(source_terms=source_terms):
        print(finding.message)
    ```

    ```text
    Correspondence `reliefs` does not map `Small Business Relief`, `Charitable Relief`, and `Empty Property Relief`, in 1666 cells. Map each term, to `sssom:NoTermFound` if it has no destination term.
    ```

=== "Command line"

    ```bash
    whyqd correspondence diagnose reliefs.correspondence thurrock_january.data "Relief type"
    ```

    ```text
    Warning: Correspondence `reliefs` does not map `Small Business Relief`, `Charitable Relief`, and `Empty Property Relief`, in 1666 cells. Map each term, to `sssom:NoTermFound` if it has no destination term. [whyqd:term-unmapped]
    ```

=== "Agent"

    **Ask it** which of Thurrock's reliefs you have not mapped before.

    **It should report** three of the five.

Thurrock has five types of relief. Two are written exactly as Portsmouth writes them, and are already mapped. Map the
other three, and save a new version:

=== "Python"

    ```python
    reliefs.add(
        mappings=[
            {"subjectLabel": "Small Business Relief", "objectCode": "SBR"},
            {"subjectLabel": "Charitable Relief", "objectCode": "CHA"},
            {"subjectLabel": "Empty Property Relief", "objectCode": "EMP"},
        ],
        release="2",
    )
    reliefs.save(path="reliefs.correspondence")
    reliefs.store()
    ```

=== "Command line"

    ```bash
    whyqd correspondence add reliefs.correspondence --source-term "Small Business Relief" --to SBR --release 2
    whyqd correspondence add reliefs.correspondence --source-term "Charitable Relief" --to CHA --release 2
    whyqd correspondence add reliefs.correspondence --source-term "Empty Property Relief" --to EMP --release 2
    whyqd correspondence store reliefs.correspondence
    ```

=== "Agent"

    **Tell it** what each of the three means.

    **It should report** that it saved them as version 2, and stored a copy.

The correspondence now knows the terms of two councils. Write the crosswalk, and transform the data:

=== "Python"

    ```python
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(
        crosswalk={"name": "thurrock"},
        schema_source=schema_source,
        schema_destination="rates.json",
    )
    crosswalk.actions.add_multi(
        terms=[
            "RENAME > 'ba_ref' < ['Property reference number']",
            {
                "script": "CATEGORISE > 'relief' < 'Relief type'",
                "correspondence": reliefs.reference(source="reliefs.correspondence"),
            },
            "RENAME > 'relief_start' < ['Relief start date']",
        ]
    )
    crosswalk.save(path="thurrock.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=january.get)
    transform.process()
    transform.save(path="thurrock_january.parquet")
    print(transform.data.shape, transform.data["relief"].null_count())
    ```

    ```text
    (2436, 3) 0
    ```

=== "Command line"

    ```bash
    whyqd crosswalk new --source thurrock.schema --destination rates.json --output thurrock.crosswalk
    whyqd crosswalk add thurrock.crosswalk "RENAME > 'ba_ref' < ['Property reference number']"
    whyqd crosswalk add thurrock.crosswalk "CATEGORISE > 'relief' < 'Relief type'" --correspondence reliefs.correspondence
    whyqd crosswalk add thurrock.crosswalk "RENAME > 'relief_start' < ['Relief start date']"
    whyqd transform run thurrock.crosswalk thurrock_january.data --output thurrock_january.parquet
    ```

    ```text
    2436 rows, 3 columns.
    Field         Type    Rows filled
    ba_ref        string  2436
    relief        string  2436
    relief_start  date    2436
    ...
    ```

=== "Agent"

    **Tell it** to go ahead, and to show you the crosswalk first.

    **It should report** 2,436 rows, with a relief and a start date in every one.

## The next file from the same publisher

In May, Thurrock publishes its list again. The columns are the same, so the crosswalk should be too. Matching names are
not enough to tell you, so ask:

=== "Python"

    ```python
    may = qd.DataSourceDefinition()
    may.derive_model(source="thurrock_may.xlsx", mimetype="xlsx", names=COLUMNS)
    may.save(path="thurrock_may.data")
    for finding in crosswalk.diagnose(data_source=may.get).findings:
        print(finding.kind, finding.message)
    ```

    ```text
    error Field `Relief type` has source terms that correspondence `reliefs.correspondence` does not map: `Supporting Small Business Relief (SSB)`, in 177 cells. Map each term, and reference the correspondence's new version in action 1.
    error Field `Relief type` has source terms that its schema does not list, so no action can assign them: `Supporting Small Business Relief (SSB)`, in 177 cells. Derive the field's categories again, and update the crosswalk's source schema.
    ```

=== "Command line"

    ```bash
    whyqd source derive thurrock_may.xlsx --name "Property reference number" --name "Relief type" --name "Relief start date"
    whyqd crosswalk diagnose thurrock.crosswalk --data thurrock_may.data
    ```

    ```text
    Error, action 1: Field `Relief type` has source terms that correspondence `reliefs.correspondence` does not map: `Supporting Small Business Relief (SSB)`, in 177 cells. Map each term, and reference the correspondence's new version in action 1. [whyqd:term-unmapped]
    Error: Field `Relief type` has source terms that its schema does not list, so no action can assign them: `Supporting Small Business Relief (SSB)`, in 177 cells. Derive the field's categories again, and update the crosswalk's source schema. [whyqd:term-unlisted]
    ```

=== "Agent"

    **Tell it** that this is the next file from Thurrock, and that nothing should have changed.

    **It should report** that one thing has: a relief with a new name, on 177 rows.

If nothing were reported, you would run the crosswalk and be finished. Here, the council has added an abbreviation to
one name, so neither your correspondence nor your source schema has it. Map the new term, with your reason, as a new
version:

=== "Python"

    ```python
    reliefs.add(
        mappings=[
            {
                "subjectLabel": "Supporting Small Business Relief (SSB)",
                "objectCode": "SBR",
                "reason": {"comment": "The same relief. Thurrock added its abbreviation."},
            }
        ],
        release="3",
    )
    reliefs.save(path="reliefs.correspondence")
    reliefs.store()
    ```

=== "Command line"

    ```bash
    whyqd correspondence add reliefs.correspondence --source-term "Supporting Small Business Relief (SSB)" --to SBR --reason "The same relief. Thurrock added its abbreviation." --release 3
    whyqd correspondence store reliefs.correspondence
    ```

=== "Agent"

    **Tell it** what the new name means, and how you know.

Then update the crosswalk. Its source schema must list the new term, and its action must reference the new version of the
correspondence:

=== "Python"

    ```python
    schema_source.fields.set_categories(name="Relief type", terms=may.get_data())
    schema_source.save(path="thurrock.schema")
    crosswalk.set(schema_source=schema_source)
    categorise = crosswalk.actions.get_all()[1]
    crosswalk.actions.update(
        term={
            "uuid": categorise.uuid,
            "script": categorise.script,
            "correspondence": reliefs.reference(source="reliefs.correspondence"),
        }
    )
    crosswalk.save(path="thurrock.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=may.get)
    transform.process()
    transform.save(path="thurrock_may.parquet")
    print(transform.data.shape, transform.data["relief"].null_count())
    ```

    ```text
    (2381, 3) 0
    ```

=== "Command line"

    ```bash
    whyqd schema field thurrock.schema "Relief type" --categories-from thurrock_may.data
    whyqd crosswalk set thurrock.crosswalk --source thurrock.schema
    whyqd crosswalk remove thurrock.crosswalk 1
    whyqd crosswalk add thurrock.crosswalk "CATEGORISE > 'relief' < 'Relief type'" --correspondence reliefs.correspondence --before 1
    whyqd transform run thurrock.crosswalk thurrock_may.data --output thurrock_may.parquet
    ```

    ```text
    2381 rows, 3 columns.
    Field         Type    Rows filled
    ba_ref        string  2381
    relief        string  2381
    relief_start  date    2381
    ...
    ```

=== "Agent"

    **Tell it** to update the crosswalk, and run it.

    **It should report** 2,381 rows, and a relief in every one.

    **Check** that number. If any row has no relief, ask why.

You made one decision, and reused the rest. The dates in May's file are swapped too, and the policy you specified in
January has corrected them. January's output is unaffected, as its transform has its own copy of the crosswalk, and
references the version of the correspondence that it used.

## When the same terms are written differently

A correspondence maps only terms that are written exactly as they are in it. South Hams writes *Empty Property Rate :
Industrial*, where Portsmouth writes *Empty Property Rate Industrial*. Ask for proposals that ignore capitals and
punctuation:

=== "Python"

    ```python
    south_hams = qd.DataSourceDefinition()
    south_hams.derive_model(source="south_hams.xlsx", mimetype="xlsx")
    south_hams.save(path="south_hams.data")
    schema_south_hams = qd.SchemaDefinition()
    schema_south_hams.derive_model(data=south_hams.get)
    proposal = qd.CorrespondenceDefinition()
    findings = proposal.propose_model(
        correspondence=reliefs,
        source_terms=schema_south_hams.fields.source_terms(
            name="Relief Type 1", terms=south_hams.get_data()
        ),
        release="1",
        match="punctuation",
        source="reliefs.correspondence",
    )
    proposal.save(path="south_hams.correspondence")
    for mapping in proposal.get.mappings:
        print(mapping.subject, "->", mapping.target)
    ```

    ```text
    Empty Property Rate: Industrial -> EMP
    Small Business Relief England -> SBR
    Empty Property Rate: Non Industrial -> EMP
    Empty Property Rate : Industrial -> EMP
    Empty Property Rate : Non-Industrial -> EMP
    Empty Property Rate : Charitable -> EMP
    ```

=== "Command line"

    ```bash
    whyqd source derive south_hams.xlsx
    whyqd correspondence propose reliefs.correspondence --data south_hams.data --column "Relief Type 1" --match punctuation --release 1 --output south_hams.correspondence
    whyqd correspondence show south_hams.correspondence
    ```

    ```text
    south_hams 1, onto relief_types.termlist 2026: 6 mappings.
    From                                  Relation         To   Reason
    Empty Property Rate: Industrial       skos:exactMatch  EMP
    Small Business Relief England         skos:exactMatch  SBR
    Empty Property Rate: Non Industrial   skos:exactMatch  EMP
    Empty Property Rate : Industrial      skos:exactMatch  EMP
    Empty Property Rate : Non-Industrial  skos:exactMatch  EMP
    Empty Property Rate : Charitable      skos:exactMatch  EMP
    ```

=== "Agent"

    **Tell it** that South Hams seems to use the same names with different punctuation, and ask what it would map.

    **It should report** six mappings that **whyqd** proposes, separately from any that are its own suggestions.

**A proposal is never a decision.** whyqd compares only the text, and the same words can mean different things to two
publishers. Review each mapping, then add those you accept to your own correspondence, with a reason that records who
decided. The proposal also reports every term that it could not match, and those are yours to map.

## When you have not saved a correspondence

If you wrote your terms in a crosswalk's scripts, derive a correspondence from it, and begin there. Specify the
destination field, which must reference a term list: `derive_model(crosswalk=…, field="relief", release="1")`, or
`whyqd correspondence derive FILE --field relief --release 1`.

Without a field, it derives the column names instead, which help you find your way in a file with many columns:

=== "Python"

    ```python
    columns = qd.CorrespondenceDefinition()
    portsmouth = qd.CrosswalkDefinition(crosswalk="portsmouth.crosswalk")
    for finding in columns.derive_model(crosswalk=portsmouth, release="1"):
        print(finding.code)
    columns.save(path="columns.correspondence")
    matched = qd.CorrespondenceDefinition()
    matched.propose_model(
        correspondence=columns,
        source_terms=COLUMNS,
        release="1",
        match="case",
        source="columns.correspondence",
    )
    matched.save(path="thurrock_columns.correspondence")
    print([(mapping.subject, mapping.target) for mapping in matched.get.mappings])
    ```

    ```text
    correspondence-left-out
    [('Property reference number', 'ba_ref')]
    ```

=== "Command line"

    ```bash
    whyqd correspondence derive portsmouth.crosswalk --release 1 --output columns.correspondence
    whyqd correspondence propose columns.correspondence --schema thurrock.schema --match case --release 1 --output thurrock_columns.correspondence
    ```

    ```text
    Fact: Correspondence `columns` has no mapping that matches `Relief type` and `Relief start date`, so none is proposed. Map each term yourself. [whyqd:term-unmatched]
    Wrote thurrock_columns.correspondence, 1 in all.
    ```

=== "Agent"

    **Ask it** which of Thurrock's columns match the ones you used from Portsmouth.

    **It should report** one, the property's reference, and leave the others for you to decide.

A proposal is never a decision, as above. Once you have checked a mapping, accept it, and derive a `RENAME` action from
each mapping you accepted, here for a crosswalk of Thurrock's that has no actions yet:

=== "Python"

    ```python
    matched.review(release="2", source_terms=["Property reference number"])
    matched.save(path="thurrock_columns.correspondence")
    derived = qd.CrosswalkDefinition(schema_source=schema_source, schema_destination="rates.json")
    derived.derive_actions(correspondence=matched, source="thurrock_columns.correspondence")
    derived.save(path="thurrock_derived.crosswalk")
    print([action.script for action in derived.get.actions])
    ```

    ```text
    ["RENAME > 'ba_ref' < ['Property reference number']"]
    ```

=== "Command line"

    ```bash
    whyqd correspondence review thurrock_columns.correspondence --source-term "Property reference number" --release 2
    whyqd crosswalk new --source thurrock.schema --destination rates.json --output thurrock_derived.crosswalk
    whyqd crosswalk derive thurrock_derived.crosswalk --correspondence thurrock_columns.correspondence
    ```

    ```text
    Added:
    0  RENAME > 'ba_ref' < ['Property reference number']
    ```

=== "Agent"

    **Tell it** which of the proposed mappings you accept.

    **It should report** that it added a `RENAME` for the property's reference, and that the other columns are yours to
    map.

Each action has its mapping's reason, which references the correspondence, so the crosswalk records where its names came
from. A crosswalk does not read the correspondence when it runs. A mapping you have not accepted is left out and
reported, and so is one to a field with categories, whose terms a `CATEGORISE` assigns. An action that reads several
columns together is not in the correspondence at all, as Portsmouth's `SELECT` is here.

### A column named for a term

Some publishers have a column for each term, such as `SSB`, with an amount wherever small business relief applies. The
same judgement applies as to a cell: `SSB` means `SBR`. So map it in the same correspondence of terms, and
`CrosswalkDefinition.diagnose(correspondences=[…], propose=True)`, or `whyqd crosswalk diagnose FILE --propose
--reference reliefs.correspondence`, reports each column whose name the correspondence maps, with the destination fields
that can have its term. You choose the field. Where only one can, it proposes the action, such as
`CATEGORISE > 'relief'::'SBR' < 'SSB'::[True]`. Specify the column's type first: in a text column, `0` and `N` count as
values.

## Automate what does not change

Once a publisher's files are predictable, you can harvest them automatically, assign each its crosswalk, and import the
output into a database. Validate the crosswalk with each new file before you run it. If a correspondence does not map a
term, the crosswalk is not valid, and a person decides what the term means. That decision is then in your
correspondence for every source that follows. If your terms are written in the scripts, run each transform with
`strict=True`, or `--strict` at the command line, so that a new term stops it too.

To find the new terms in many files at once, `CrosswalkDefinition.unmapped` and `CrosswalkDefinition.unlisted` return
them for each file, with the number of cells that contain each.

!!! abstract "API"
    For every parameter, see [CorrespondenceDefinition](../api/correspondence.md) and
    [CrosswalkDefinition](../api/crosswalk.md), or `whyqd correspondence --help`.
