---
title: Tutorial 7 - Updating linked data term lists
summary: Conform to a published ontology, find what changes when its next version is released, and update a crosswalk without changing your data.
authors:
  - Gavin Chait
tags: linked data, term list, ontology, crosswalks, curation, tutorial
---
# Tutorial 7: Updating linked data term lists

If your data are to be useful to anyone else, you need to use the same words for things that they do. So you conform to
a published list of terms: an ontology, a classification, or a list of countries.

And then its publisher releases a new version.

!!! abstract "Learning outcomes"
    - Derive a term list from a published ontology, and reference it in a schema
    - Explain the difference between a term, and its label
    - Find which changes in a new version affect your crosswalk, before you use it
    - Update a crosswalk, and confirm that your data are the same

    The source data are a small table of genomic tracks, which we made up. The ontology is real. Save these files in a
    folder of its own:

    - [The tracks](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/term-lists/source.csv),
      as `tracks.csv`
    - [Ten terms from EDAM 1.24](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/term-lists/edam-1.24.owl),
      released in January 2020, as `edam-1.24.owl`
    - [The same ten from EDAM 1.25](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/term-lists/edam-1.25.owl),
      released in June 2020, as `edam-1.25.owl`

## Background

[Tutorial 5](tutorial5.md) described tracks with terms from [EDAM](https://edamontology.org/), an ontology of data
analysis and data management in the life sciences. We wrote them into the crosswalk as links, such as
`http://edamontology.org/operation_0362`, and never asked where they came from, or whether they would still mean the
same thing next year.

That link is an **IRI**, and it identifies a term. It's designed for software, and never to change. The **label**,
*Genome annotation*, is for people. Publishers improve labels all the time, and are right to, as people read them.

**Linked data** are data which use such identifiers, so that two datasets which have never heard of each other can be
joined, because they mean the same thing by the same IRI.

EDAM has thousands of terms, so we've made an excerpt of ten from each version. What changes between them is what really
changed.

## Strategy

!!! tip "Strategy"
    A new version of a term list is a new source, and you treat it the same way. Don't replace the old one and see what
    breaks. Keep both, ask what is different, decide what to do about each difference that affects you, and only then
    use it.

We'll do this in two parts. First, conform the tracks to EDAM 1.24, as if it were January 2020. Then 1.25 is released.

You need two things before you start:

- `whyqd[rdf]`, the [extra](../installation.md) that opens an ontology.
- A folder for **whyqd** to store term lists in, with the environment variable `WHYQD_STORE` set to its path, as
  [Installation](../installation.md) describes.

## 1. Derive the term list

An ontology is a large and complicated file. A **term list** is what you need from it: each term's IRI, its label, and
whether it is still in use, at one version.

=== "Python"

    ```python
    import whyqd as qd

    edam = qd.TermListDefinition()
    edam.derive_model(source="edam-1.24.owl")
    edam.save(path="edam-1.24.termlist")
    edam.store()
    print(edam.get.release)
    for term in edam.get.terms:
        print(term.iri, term.label)
    ```

    ```text
    1.24
    http://edamontology.org/format_1975 GFF3
    http://edamontology.org/format_2306 GTF
    http://edamontology.org/format_3003 BED
    http://edamontology.org/format_3616 tabix
    http://edamontology.org/format_3700 Tabix index file format
    http://edamontology.org/operation_0323 Phylogenetic tree construction
    http://edamontology.org/operation_0362 Genome annotation
    http://edamontology.org/topic_3077 Data acquisition
    http://edamontology.org/topic_3263 Data security
    http://edamontology.org/topic_3361 Laboratory techniques
    ```

=== "Command line"

    ```bash
    whyqd termlist derive edam-1.24.owl
    whyqd termlist store edam-1.24.termlist
    whyqd termlist show edam-1.24.termlist
    ```

    ```text
    bioinformatics_operations,_data_types,_formats,_identifiers_and_topics 1.24: 10 terms.
    Term                                    Label
    http://edamontology.org/format_1975     GFF3
    http://edamontology.org/format_2306     GTF
    http://edamontology.org/format_3003     BED
    http://edamontology.org/format_3616     tabix
    http://edamontology.org/format_3700     Tabix index file format
    http://edamontology.org/operation_0323  Phylogenetic tree construction
    http://edamontology.org/operation_0362  Genome annotation
    http://edamontology.org/topic_3077      Data acquisition
    http://edamontology.org/topic_3263      Data security
    http://edamontology.org/topic_3361      Laboratory techniques
    ```

=== "Agent"

    **Tell it** what you have, and what you want to end with:

    > Use the whyqd command line. Read `whyqd guide` first, before you open any file.
    >
    > tracks.csv is a list of genomic tracks, and how each was made. I need to publish it with EDAM's terms for the
    > technique, so other people can find it. The terms are in edam-1.24.owl. Ignore the 1.25 file for now. Start with
    > the terms, and show me what's in there.

    **It should report** ten terms, and that this is version 1.24. The agent works at the command line, so ask it to
    show you what **whyqd** printed. It should look like the output in the **Command line** tab, here and at every step.

    Before a step that shows it cells of your data, it should tell you that they are sent to its model's provider, and
    [ask you first](../installation.md#through-an-agent).

    **Check** that it took the terms from your file, and not from memory. An agent has read about EDAM, and will not
    know which version it remembers.

`store` saves a copy for **whyqd** to find. A schema *references* a term list, and doesn't contain it, so anything that
uses the schema needs the list as well. If you see [`reference-missing`](../codes/terms.md#reference-missing), a list
was never stored, or `WHYQD_STORE` is not set. It surprises everyone once.

## 2. Reference it in the destination schema

!!! abstract "Save the destination schema"
    Write this in a text editor. It is the same however you work:

    ```json title="destination.json"
    {
      "formatVersion": "2.0",
      "name": "tracks",
      "title": "Genomic tracks",
      "description": "Each track, and the technique that produced it.",
      "fields": [
        {
          "name": "track",
          "type": "string",
          "description": "Name of the track.",
          "constraints": {"required": true}
        },
        {
          "name": "technique",
          "type": "string",
          "description": "The technique that produced the track, as a term of EDAM."
        }
      ]
    }
    ```

Then add the reference:

=== "Python"

    ```python
    schema_destination = qd.SchemaDefinition(source="destination.json")
    technique = {
        "name": "technique",
        "type": "string",
        "description": "The technique that produced the track, as a term of EDAM.",
    }
    schema_destination.fields.update(term=technique | {"termList": edam.reference()})
    schema_destination.save(path="destination.json")
    reference = schema_destination.fields.get(name="technique").termList
    print(reference.source, reference.version)
    ```

    ```text
    http://edamontology.org 1.24
    ```

=== "Command line"

    ```bash
    whyqd schema field destination.json technique --term-list edam-1.24.termlist
    ```

    ```text
    technique
      type: string
      description: The technique that produced the track, as a term of EDAM.
      term list: http://edamontology.org 1.24
      categories: 10
    ```

=== "Agent"

    **Tell it** what the terms are for:

    > destination.json describes what I want to publish. The technique has to be one of those terms.

    **It should report** that it now has to be, and which version of EDAM they are from.

The schema now says exactly which EDAM it means: where it is from, its version, and a checksum of its terms.

## 3. Transform the data

=== "Python"

    ```python
    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="tracks.csv", mimetype="csv")
    datasource.save(path="tracks.data")
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    schema_source.fields.set_categories(name="method", terms=datasource.get_data())
    schema_source.save(path="tracks.schema")
    print(schema_source.fields.source_terms(name="method", terms=datasource.get_data()))
    ```

    ```text
    {'genome annotation': 8, 'phylogenetic tree construction': 1}
    ```

=== "Command line"

    ```bash
    whyqd source derive tracks.csv
    whyqd schema derive tracks.data
    whyqd schema field tracks.schema method --categories-from tracks.data
    whyqd source values tracks.data method
    ```

    ```text
    method: 2 distinct, 0 empty.
    Cells  Value
    8      genome annotation
    1      phylogenetic tree construction
    ```

=== "Agent"

    **Tell it** which column matters:

    > The method column is the technique. What's in it, and which EDAM terms do they match?

    **Check** its matches. Here they are obvious. They won't always be.

There are only two methods, and both are nearly the same as EDAM's own labels. So we use the labels, as they're much
easier to read:

!!! abstract "Save the actions"
    ```text title="actions.txt"
    RENAME > 'track' < ['track']
    CATEGORISE > 'technique'::'Genome annotation' < 'method'::['genome annotation']
    CATEGORISE > 'technique'::'Phylogenetic tree construction' < 'method'::['phylogenetic tree construction']
    ```

=== "Python"

    ```python
    from pathlib import Path

    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(schema_source=schema_source, schema_destination="destination.json")
    crosswalk.actions.add_multi(terms=Path("actions.txt").read_text().splitlines())
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    transform.save(path="tracks-1.24.parquet")
    for row in transform.data.rows()[-2:]:
        print(row)
    ```

    ```text
    ('Indexed gene track', 'http://edamontology.org/operation_0362')
    ('Species tree', 'http://edamontology.org/operation_0323')
    ```

=== "Command line"

    ```bash
    whyqd crosswalk new --source tracks.schema --destination destination.json --output tracks.crosswalk
    whyqd crosswalk add tracks.crosswalk --file actions.txt
    whyqd transform run tracks.crosswalk tracks.data --output tracks-1.24.parquet
    ```

    ```text
    9 rows, 2 columns.
    Field      Type    Rows filled
    track      string  9
    technique  string  9
    Wrote tracks-1.24.parquet.
    Wrote tracks-1.24.transform.
    ```

=== "Agent"

    **Tell it** to go ahead, once you agree with the matches.

    **It should report** nine rows, each with a technique.

    **Ask it** to show you the last two. The technique should be a link, and not a name.

We wrote the label in the action, and **whyqd** saved the IRI in the data. That's the default for a published list.
Now publish it, and forget about it.

## 4. A new version is released

It's June 2020, and EDAM is at 1.25. Derive a term list from it, as before, and compare the two:

=== "Python"

    ```python
    edam_next = qd.TermListDefinition()
    edam_next.derive_model(source="edam-1.25.owl")
    edam_next.save(path="edam-1.25.termlist")
    edam_next.store()
    for finding in edam.changes(to=edam_next):
        print(finding.message)
    ```

    ```text
    From `bioinformatics_operations,_data_types,_formats,_identifiers_and_topics` 1.24 to 1.25-20200618T0915Z, `http://edamontology.org/operation_0323` is relabelled from `Phylogenetic tree construction` to `Phylogenetic inference`.
    ```

=== "Command line"

    ```bash
    whyqd termlist derive edam-1.25.owl
    whyqd termlist store edam-1.25.termlist
    whyqd termlist changes edam-1.24.termlist edam-1.25.termlist
    ```

    ```text
    Fact: From `bioinformatics_operations,_data_types,_formats,_identifiers_and_topics` 1.24 to 1.25-20200618T0915Z, `http://edamontology.org/operation_0323` is relabelled from `Phylogenetic tree construction` to `Phylogenetic inference`. [whyqd:term-relabelled]
    ```

=== "Agent"

    **Tell it** what has happened:

    > EDAM 1.25 is out, and it's in edam-1.25.owl. What's changed?

    **It should report** one term with a new label.

    **Check** that it hasn't started to change anything. You only asked.

One term has [a new label](../codes/terms.md#term-relabelled). It's still the same term, `operation_0323`, and EDAM's
editors decided that *Phylogenetic inference* describes it better.

They also kept the old label as a synonym. Open `edam-1.25.owl` in a text editor, and you'll find it:

```xml
<oboInOwl:hasExactSynonym>Phlyogenetic tree construction</oboInOwl:hasExactSynonym>
```

It's misspelled. Anyone who was counting on finding the old label in there won't. This is not a criticism of EDAM. It's
what happens to text that people type, and it's why we don't identify anything by its label.

## 5. Find what it affects

A list of every change is useful when there is one. In a real release there may be hundreds, and most have nothing to do
with you. Ask instead what would happen to *your crosswalk* if you moved it to the new version:

=== "Python"

    ```python
    report = crosswalk.diagnose(moving_to={"http://edamontology.org": edam_next}, propose=True)
    for finding in report.findings:
        print(finding.kind, finding.code, "in action", finding.action)
    for proposal in report.proposals:
        print(proposal.value)
    ```

    ```text
    error term-relabelled in action 2
    http://edamontology.org/operation_0323
    ```

=== "Command line"

    ```bash
    whyqd crosswalk diagnose tracks.crosswalk --moving-to edam-1.25.termlist --propose
    ```

    ```text
    Error, action 2: Action 2 uses `Phylogenetic tree construction` of field `technique` by a label `bioinformatics_operations,_data_types,_formats,_identifiers_and_topics` 1.25-20200618T0915Z changes to `Phylogenetic inference`. Use its IRI or code. [whyqd:term-relabelled]
    Proposed, action 2: name `http://edamontology.org/operation_0323`.
    ```

=== "Agent"

    **Ask it** whether the change matters to you:

    > Does that affect what we did? What would break if we moved to 1.25?

    **It should report** which action uses the old label, and what **whyqd** proposes.

Nothing has changed yet. Action 2 would fail, as it uses a label that EDAM 1.25 doesn't have. **whyqd** proposes that we
use the IRI, which is what we should have done to begin with.

We could write the new label instead, and it would work until the next time.

## 6. Update the crosswalk

The order matters. The IRI is right in *both* versions, so correct the action first, while the crosswalk still
references 1.24. Then move the schema to 1.25, and the crosswalk with it:

=== "Python"

    ```python
    action = crosswalk.get.actions[2]
    script = (
        "CATEGORISE > 'technique'::'http://edamontology.org/operation_0323' "
        "< 'method'::['phylogenetic tree construction']"
    )
    crosswalk.actions.update(term={"uuid": action.uuid, "script": script})

    schema_destination.fields.update(term=technique | {"termList": edam_next.reference()})
    schema_destination.save(path="destination.json")
    crosswalk.set(schema_destination="destination.json")
    crosswalk.save(path="tracks.crosswalk")
    print(len(crosswalk.get.actions), "actions")
    print(crosswalk.diagnose(data_source=datasource.get).findings)
    ```

    ```text
    3 actions
    []
    ```

=== "Command line"

    ```bash
    whyqd crosswalk remove tracks.crosswalk 2
    whyqd crosswalk add tracks.crosswalk "CATEGORISE > 'technique'::'http://edamontology.org/operation_0323' < 'method'::['phylogenetic tree construction']"
    whyqd schema field destination.json technique --term-list edam-1.25.termlist
    whyqd crosswalk set tracks.crosswalk --destination destination.json
    whyqd crosswalk diagnose tracks.crosswalk --data tracks.data
    ```

    ```text
    `tracks` has no error.
    ```

=== "Agent"

    **Tell it** what you've decided:

    > Use the IRI for that one, so this can't happen again. Then move everything to 1.25.

    **It should report** that the crosswalk still has three actions, and no errors.

`Genome annotation` is still there by its label, and is just as likely to change one day. You could correct that too. If
it does change, `--moving-to` will tell you.

## 7. Confirm that your data are the same

=== "Python"

    ```python
    import polars as pl

    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    transform.save(path="tracks-1.25.parquet")
    print(pl.read_parquet("tracks-1.24.parquet").equals(pl.read_parquet("tracks-1.25.parquet")))
    for version in ("1.24", "1.25"):
        validated = qd.TransformDefinition()
        print(
            version,
            validated.validate(
                transform=f"tracks-{version}.transform",
                data_destination=f"tracks-{version}.parquet",
                mimetype_destination="parquet",
            ),
        )
    ```

    ```text
    True
    1.24 True
    1.25 True
    ```

=== "Command line"

    ```bash
    whyqd transform run tracks.crosswalk tracks.data --output tracks-1.25.parquet
    whyqd transform validate tracks-1.24.transform
    ```

    ```text
    The source, the actions, and the output `tracks-1.24.parquet` are those recorded.
    ```

    ```bash
    whyqd transform validate tracks-1.25.transform
    ```

    ```text
    The source, the actions, and the output `tracks-1.25.parquet` are those recorded.
    ```

    To compare the two outputs, open both in any data software. The **Python** tab uses
    [Polars](https://docs.pola.rs/).

=== "Agent"

    **Ask it** to compare the old data with the new, and to validate both.

    **It should report** that they are the same, and that both are valid.

**Your data haven't changed at all.** They contain the IRI, which means the same as it did in January. If they had
contained labels, then *Phylogenetic tree construction* in January's data and *Phylogenetic inference* in June's would
look like two different techniques, to anyone who joined them.

And the old transform still validates, because it references 1.24, and you still have it. Anyone who has already used
your data can confirm what you did, with the terms as they were at the time. Share both term lists with your data, or whoever
receives them won't be able to.

## Extending the tutorial

A new label is the kindest thing that can happen to a term. Save
[the same terms from June 2026](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/term-lists/edam-live.owl)
as `edam-2026.owl`, derive a term list from it, and compare it with 1.25. Three terms are
[retired](../codes/terms.md#term-deprecated):

- Two of them say which term replaces them.
- *Data security* has been split in two, *Data protection* and *Cybersecurity*. EDAM can only suggest that you consider
  them. No software can tell you which of the two your data meant.

The source has columns called `format` and `topic`. Add both to the destination schema, conform them to EDAM 1.25, and
then move to 2026. `Repeats masked` is the one to think about.
