---
title: Validate and share
summary: Cite your source and your work, validate that one came from the other, and share what anyone needs to confirm it.
authors:
  - Gavin Chait
tags: workflow, validation, citation, provenance, data probity, sharing
---
# Validate and share

Researchers may disagree on conclusions derived from analytical results. What they should not have cause for
disagreement on is the probity of the underlying data used to produce those analytical results.

**Data probity** means that anyone can identify the source, see what was done to it, and repeat it to produce the same
data. A saved transform is a record of all three, and **whyqd** can validate it.

!!! abstract "To follow the examples"
    Continue in the same folder, with `portsmouth.xlsx`, `portsmouth.data`, and `portsmouth.crosswalk`, and with
    `WHYQD_STORE` set.

## Cite the source, and your work

**whyqd** is designed to support a research process, and that includes credit for the work done by others. Two people
deserve it: whoever published the source data, and you. Cite the source in its data source, so that
every transform of it has the citation too:

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition(source="portsmouth.data")
    datasource.set_citation(
        citation={"author": "Portsmouth City Council", "title": "Business rates in Portsmouth"}
    )
    datasource.save(path="portsmouth.data")
    ```

=== "Command line"

    ```bash
    whyqd cite portsmouth.data --author "Portsmouth City Council" --title "Business rates in Portsmouth"
    ```

    ```text
    `portsmouth.data`, a data source
      author: Portsmouth City Council
      title: Business rates in Portsmouth
    ```

=== "Agent"

    **Tell it** who published the data, where, and under what licence, if you know. Do not let it guess, as an agent can
    invent a convincing citation.

    **Check** that any link opens the page you expect.

Then run the transform again with that data source, and cite it as your own work:

=== "Python"

    ```python
    transform = qd.TransformDefinition(
        crosswalk="portsmouth.crosswalk", data_source=datasource.get
    )
    transform.process()
    transform.set_citation(
        citation={
            "author": "A. N. Author",
            "title": "Business rates relief in Portsmouth, by type",
            "year": 2026,
            "licence": "Attribution 4.0 International (CC BY 4.0)",
        }
    )
    transform.save(path="portsmouth.parquet")
    print(transform.get_citation()["title"])
    ```

    ```text
    Business rates relief in Portsmouth, by type
    ```

    Set a transform's citation before you save it.

=== "Command line"

    ```bash
    whyqd transform run portsmouth.crosswalk portsmouth.data --output portsmouth.parquet --replace
    whyqd cite portsmouth.transform --author "A. N. Author" --title "Business rates relief in Portsmouth, by type" --year 2026 --licence "Attribution 4.0 International (CC BY 4.0)"
    ```

    ```text
    `portsmouth.transform`, a transform
      author: A. N. Author
      title: Business rates relief in Portsmouth, by type
      year: 2026
      licence: Attribution 4.0 International (CC BY 4.0)
    ```

=== "Agent"

    **Tell it** your name, and the licence you want others to use your data under. That choice is yours.

A citation needs an `author` and a `title`. Everything else is optional:

| Part | Is |
|---|---|
| `author` | The name of the author. If there are several, separate them with `and` |
| `title` | The title of the work |
| `year`, `month` | When it was published, or created if it has not been. Write the month as three letters, such as `feb` |
| `licence` | The terms on which others may reuse it |
| `url` | The address of the web page, or the file |
| `doi` | Its digital object identifier. Write the DOI alone, and not a link |
| `publisher` | The publisher's name |
| `institution` | The institution involved in publishing it, if it is not the publisher |
| `note` | Anything else |

You can cite any definition, so if you design a schema that others might use, cite that too.

## Validate the transform

=== "Python"

    ```python
    validated = qd.TransformDefinition()
    print(
        validated.validate(
            transform="portsmouth.transform",
            data_destination="portsmouth.parquet",
            mimetype_destination="parquet",
        )
    )
    ```

    ```text
    True
    ```

=== "Command line"

    ```bash
    whyqd transform validate portsmouth.transform
    ```

    ```text
    The source, the actions, and the output `portsmouth.parquet` are those recorded.
    ```

=== "Agent"

    **Ask it** to validate the transform, and to show you what **whyqd** printed. This does not depend on the agent.
    Anyone can run the same command, and must get the same answer.

**whyqd** confirms three things:

1. The source data are the file you recorded.
2. The output is the file you saved.
3. Performing the crosswalk on that source again produces that output.

!!! warning "What validation does not mean"
    It confirms that your output came from your source, by your actions. It does not confirm that the source was right,
    or that your actions were the right ones. Anyone who wants to know that can read them, which is why they are
    written to be read.

## Share it

Send everything a person needs to confirm your work:

| Share | Because |
|---|---|
| `portsmouth.parquet` | It is the data |
| `portsmouth.transform` | It is the record: both schemas, the actions and your reasons, the citations, and the checksums |
| `portsmouth.xlsx`, or a link to it | Validation performs the crosswalk on the source again |
| `relief_types.termlist` and `reliefs.correspondence` | The transform references them, and does not contain them |

With those, they can validate it on any computer, with `--source` and `--output` if the files are somewhere else, and
`--reference` for each of the last two.

**If you save a CSV**, share the `.csv-metadata.json` file saved beside it. A CSV contains only text, and that file
records each column's type, in the [CSV on the Web](https://www.w3.org/TR/tabular-metadata/) standard. If any of your
fields is a `list`, share Parquet or Feather instead, as a CSV cannot distinguish a missing list from an empty one.

**For other software to read**, export the transform's provenance: what it used, what it produced, and when, in the
[PROV-O](https://www.w3.org/TR/prov-o/) standard:

=== "Python"

    ```python
    provenance = transform.provenance()
    ```

=== "Command line"

    ```bash
    whyqd transform provenance portsmouth.transform
    ```

=== "Agent"

    **Ask it** for the provenance, if whoever receives your data needs it.

## When the next file arrives

You have finished the workflow, and will not need to repeat it all. The schemas, the correspondence, and the crosswalk
are there to [use again](../strategies/reuse.md).

!!! abstract "API"
    For every parameter, see [TransformDefinition](../api/transform.md), or `whyqd transform --help`.
