---
title: Prepare a correspondence
summary: Map the terms in your source data to a term list, with a reason for each, so that you can use the mapping again.
authors:
  - Gavin Chait
tags: workflow, correspondence, term list, mapping, categories
---
# Prepare a correspondence

Portsmouth calls it *Sbre Extension For 12 Months*. Your term list calls it *Small business*. Deciding that they are the
same is a judgement, and you will need it again: for next year's file, and for any other council that uses the same
name.

A **correspondence** saves those judgements: a mapping from each source term to a term in your list, with your reason
for it. A crosswalk then references the correspondence, instead of listing the terms itself.

You need this step only if a field in your destination schema references a [term list](destination-schema.md#define-the-terms).
If not, assign the terms in the [crosswalk](crosswalk.md).

A correspondence can also map a source's column names onto the destination schema's fields, and so derive the next
source's `RENAME` actions. That is for a source after the first, as [Reusing crosswalks and
correspondences](../strategies/reuse.md#when-you-have-not-saved-a-correspondence) describes.

!!! abstract "To follow the examples"
    Continue in the same folder, with `portsmouth.data`, `portsmouth.schema`, and `relief_types.termlist`, and with
    `WHYQD_STORE` set.

## Map the terms

Start from the term list, and map each source term to the code of a term in it:

=== "Python"

    ```python
    import whyqd as qd

    relief_types = qd.TermListDefinition(source="relief_types.termlist")
    correspondence = qd.CorrespondenceDefinition(
        source={
            "name": "reliefs",
            "release": "1",
            "object": relief_types.reference(source="relief_types.termlist"),
            "mappings": [],
        }
    )
    correspondence.add(
        mappings=[
            {"subjectLabel": "Small Business Relief England", "objectCode": "SBR"},
            {"subjectLabel": "Supporting Small Business Relief", "objectCode": "SBR"},
            {"subjectLabel": "Sbre Extension For 12 Months", "objectCode": "SBR"},
            {"subjectLabel": "Retail Discount", "objectCode": "RET"},
            {"subjectLabel": "Sports Club (Registered CASC)", "objectCode": "CAS"},
            {"subjectLabel": "Empty Property Rate Non-Industrial", "objectCode": "EMP"},
            {"subjectLabel": "Empty Property Rate Industrial", "objectCode": "EMP"},
            {"subjectLabel": "Empty Property Rate Charitable", "objectCode": "EMP"},
        ]
    )
    ```

=== "Command line"

    Write the mappings in a text editor:

    ```json title="mappings.json"
    [
      {"subjectLabel": "Small Business Relief England", "objectCode": "SBR"},
      {"subjectLabel": "Supporting Small Business Relief", "objectCode": "SBR"},
      {"subjectLabel": "Sbre Extension For 12 Months", "objectCode": "SBR"},
      {"subjectLabel": "Retail Discount", "objectCode": "RET"},
      {"subjectLabel": "Sports Club (Registered CASC)", "objectCode": "CAS"},
      {"subjectLabel": "Empty Property Rate Non-Industrial", "objectCode": "EMP"},
      {"subjectLabel": "Empty Property Rate Industrial", "objectCode": "EMP"},
      {"subjectLabel": "Empty Property Rate Charitable", "objectCode": "EMP"}
    ]
    ```

    ```bash
    whyqd correspondence new --term-list relief_types.termlist --release 1 --output reliefs.correspondence
    whyqd correspondence add reliefs.correspondence --mappings mappings.json --release 1
    ```

    ```text
    Wrote reliefs.correspondence, 8 in all.
    ```

=== "Agent"

    **Tell it** what each term means, and say when you are not sure:

    > Anything with small business in it is small business, and so is "Sbre", which is the same scheme. Retail Discount
    > is retail. The three empty property ones are all empty property. I don't know what "Mandatory" is.

    **It should report** each mapping, and ask about any term you did not mention.

    **Check** every one. An agent will probably suggest mappings before you ask, and they may well be right, but this is
    a judgement about your domain, and it is yours. Ask for its reasons, and correct what is wrong.

The **subject** is the source term, exactly as the publisher wrote it. The **object** is the term it is mapped to: by
`objectCode`, as this list is private, or by `objectId`, its IRI, if the list is published.

## Find what is unmapped

Compare the correspondence with the source data:

=== "Python"

    ```python
    datasource = qd.DataSourceDefinition(source="portsmouth.data")
    schema_source = qd.SchemaDefinition(source="portsmouth.schema")
    source_terms = schema_source.fields.source_terms(
        name="Current Relief Type", terms=datasource.get_data()
    )
    for finding in correspondence.diagnose(source_terms=source_terms):
        print(finding.message)
    ```

    ```text
    Correspondence `reliefs` does not map `Mandatory`, in 332 cells. Map each term, to `sssom:NoTermFound` if it has no destination term.
    ```

=== "Command line"

    ```bash
    whyqd correspondence diagnose reliefs.correspondence portsmouth.data "Current Relief Type"
    ```

    ```text
    Warning: Correspondence `reliefs` does not map `Mandatory`, in 332 cells. Map each term, to `sssom:NoTermFound` if it has no destination term. [whyqd:term-unmapped]
    ```

=== "Agent"

    **Ask it** what is left, and how much of the data it affects.

    **It should report** one term, `Mandatory`, on 332 rows.

There is always one. `Mandatory` is a real type of relief, but councils disagree on what it means, so the name alone
does not tell you what Portsmouth means by it. Neither can any software, so ask the publisher. Suppose the council
replies that it is the relief it must award to charities. Map the term, and record how you know:

=== "Python"

    ```python
    correspondence.add(
        mappings=[
            {
                "subjectLabel": "Mandatory",
                "objectCode": "CHA",
                "reason": {"comment": "The council confirmed that it is for charities."},
            }
        ]
    )
    print(correspondence.diagnose(source_terms=source_terms))
    correspondence.save(path="reliefs.correspondence")
    ```

    ```text
    []
    ```

=== "Command line"

    ```bash
    whyqd correspondence add reliefs.correspondence --source-term Mandatory --to CHA --reason "The council confirmed that it is for charities." --release 1
    whyqd correspondence diagnose reliefs.correspondence portsmouth.data "Current Relief Type"
    ```

    ```text
    Nothing found.
    ```

=== "Agent"

    **Tell it** what you found, and where, so that it is saved as the reason:

    > I asked the council. Mandatory relief is the one they have to give charities, so map it to charity, and say why.

    **Check** that the reason is in the correspondence, and not only in the conversation.

!!! tip "Strategy"
    Not every term has an equivalent, and forcing one loses information.

    - **If your list has nothing like it**, say so. Map the term to `sssom:NoTermFound`, as `objectId`, or with
      `--no-term`, and give your reason. Its rows then have no value, on purpose.
    - **If the nearest term is only close**, use a broader `predicate`, such as `skos:broadMatch`, so that nobody
      mistakes it for an exact match.

    A term you have not mapped is different from both. It is an error when you transform the data, so a new term in next
    year's file cannot be missed.

## Store it

A crosswalk references a correspondence by its version and checksum, as a schema does a term list, so store a copy:

=== "Python"

    ```python
    correspondence.store()
    ```

=== "Command line"

    ```bash
    whyqd correspondence store reliefs.correspondence
    ```

=== "Agent"

    **Ask it** to store the correspondence.

Once a crosswalk uses a correspondence, do not change that version. Add to it with a new `release`, such as `2`, store
that, and reference it in the crosswalk. Any transform you have shared still refers to the version it used.

!!! abstract "API"
    For every parameter, see [CorrespondenceDefinition](../api/correspondence.md), or `whyqd correspondence --help`.
