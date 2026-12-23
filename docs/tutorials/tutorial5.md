---
title: Tutorial 5 - Derive a convenience schema from a formal hierarchical metadata definition
summary: Reconciling hierarchical source data with hierarchical destination schemas where individual tables may not map in any organic way
authors:
  - Gavin Chait
  - Sveinung Gundersen
tags: wrangling, crosswalks, curation, tutorial
---
# Tutorial 5: Derive a convenience schema from a formal hierarchical metadata definition

!!! quote
    Everything simple is false. Everything which is complex is unusable. -
    [Paul Valéry](https://en.wikipedia.org/wiki/Paul_Val%C3%A9ry "Paul Valéry")

It is rare for data to be captured in a single flat table.

You may find that a schema you need to use is presented to you as a hierarchical set of definitions.
[JSON Schema](https://json-schema.org/), for example, supports development of
[complex and hierarchical data structures](https://json-schema.org/understanding-json-schema/structuring) allowing parts
to be reused and referenced as subschemas. [Linked data](https://en.wikipedia.org/wiki/Linked_data) permits standardised
ontologies of terms to be explicitly and unambiguously referenced, which includes the use of controlled vocabularies.

An individual experiment may consist of multiple tasks, each with multiple measurements captured in cross-referenced
tables. A research project may consist of many experiments across geographically dispersed locations, and repeated over
time.

And people are people. We don't all see information in the same way and will structure it in any number of ways.
Different organisations - completely reasonably - may capture data in different structures from the schemas used for
research data interoperability.

As the data we capture become more complex, and where the benefits of interoperability amongst diverse data become ever
more important, such distribution of the complexity of managing conversion between schemas and metadata are inevitable.

How do you reconcile hierarchical source data with hierarchical destination schemas where individual tables may not map
in any organic way?

!!! abstract "Learning outcomes"
    - Assess research workflows and systems to decide on appropriate strategies for mapping from complex source data to
      a defined hierarchical destination schema
    - Develop techniques for defining minimal metadata to support genome annotations as FAIR objects
    - Derive a `convenience schema` from the hierarchical
      [FAIRtracks model](https://github.com/fairtracks/fairtracks_standard#overview-of-structure-of-the-fairtracks-standard)
      and use this as a model for adapting to other formally-defined schemas
    - Develop interoperable executable mappings from a bioinformatics project to the convenience schema

    The source data are the metadata of a research project that annotated 49 diatom genomes. Save
    [this copy](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/tutorial-5-metadata-49-diatom-protein-coding-gene-annotations.xlsx)
    in a folder of its own, as `diatoms.xlsx`, and
    [the convenience schema](https://github.com/whythawk/whyqd/blob/b4b6ee5e18eca11658aec84156f029f3d953288a/tests/data/tutorial-5-fairtracks-convenience-schema.SCHEMA)
    beside it, as `fairtracks.json`.

## Background

Data scientists often support specialists in other research domains where they have no prior knowledge. This tutorial
presents an opportunity to identify and isolate the objectives for data interoperability even when immersed in a field -
here genomics - where you may have no context.

Advances in genetic sequencing technologies and assembly algorithms have enabled an explosion in diverse reference
genomes across the tree of life, together with a need to annotate functional and structural features. There is no
current set of minimal metadata to support genome annotations as "FAIR objects", limiting their reproducibility and
reliability.

FAIR data are data which follow the [FAIR principles](https://en.wikipedia.org/wiki/FAIR_data), a set of guidelines to
improve [Findability](https://en.wikipedia.org/wiki/Findability "Findability"), Accessibility,
[Interoperability](https://en.wikipedia.org/wiki/Interoperability "Interoperability"), and
[Reusability](https://en.wikipedia.org/wiki/Reusability "Reusability") of scientific data.

!!! note "The source"
    [Annotation of protein-coding genes in 49 diatom genomes from the Bacillariophyta clade](https://docs.google.com/spreadsheets/d/1_1wKibSXbi8MQCTqpK03ytuQH71yn28xKuRS1i-mVSw/edit?gid=643002219#gid=643002219)

    Abstract of [pre-print manuscript](https://doi.org/10.48550/arXiv.2410.05467): Diatoms, a major group of microalgae,
    play a critical role in global carbon cycling and primary production. Despite their ecological significance,
    comprehensive genomic resources for diatoms are limited. To address this, we have annotated previously unannotated
    genome assemblies of 49 diatom species. Genome assemblies were obtained from NCBI Datasets and processed for repeat
    elements using RepeatModeler2 and RepeatMasker. For gene prediction, BRAKER2 was employed in the absence of
    transcriptomic data, while BRAKER3 was utilised when transcriptome short read data were available from the Sequence
    Read Archive. The quality of genome assemblies and predicted protein sets was evaluated using BUSCO, ensuring
    high-quality genomic resources. Functional annotation was performed using EnTAP, providing insights into the
    biological roles of the predicted proteins. Our study enhances the genomic toolkit available for diatoms,
    facilitating future research in diatom biology, ecology, and evolution.

The
[FAIRification of Genomic Annotations Working Group (FGA-WG)](https://www.rd-alliance.org/groups/fairification-genomic-annotations-wg/)
in the Research Data Alliance (RDA) will develop a harmonised metadata model and recommended infrastructure to improve
discovery and reuse of publicly available genomic annotations/tracks, supporting harmonised metadata for
[GFF3 files](https://en.wikipedia.org/wiki/General_feature_format). Such metadata exists in e.g. project-specific
databases or spreadsheets, workflow systems, repositories, exchange formats, and linked data.

Harmonising metadata according to a unified data model requires the extraction, transformation and integration of data
sourced in different research contexts, including messy data, using schema mappings or *crosswalks*. These operations
are time-consuming and may introduce opaque errors. FAIR principles emphasise reproducibility and trust in data analyses
with persisted and shared accessible, auditable and executable data transformation and validation methods.

[Omnipy](https://omnipy.readthedocs.io/) and **whyqd** (/wɪkɪd/) are independently-developed Python libraries offering
general functionality for auditable and executable metadata mappings. Each is pragmatically designed to ensure
transformations are executable on real-world data, with validation and feedback. They differ in scope and users, and
provide complementary functionalities.

This tutorial offers a guide through the process of assessing research resources to develop an appropriate strategy for
mapping to the
[FAIRtracks model](https://github.com/fairtracks/fairtracks_standard#overview-of-structure-of-the-fairtracks-standard).

While a specific use-case is demonstrated here, the objective is to gain a more general understanding of ensuring data
interoperability, irrespective of the schema definitions or software chosen for implementation.

The source is extremely domain-specific but simply illustrates the degree of complexity involved in any research project
and how ensuring interoperability always leads to trade-offs between source fidelity, and data reuse and discovery.

## Minimal metadata for discovery and interoperability

!!! quote
    *The map is not the territory* - [Alfred Korzybski](https://en.wikipedia.org/wiki/Alfred_Korzybski)

Just as research is a product of what was measured, how those measurements were produced, and how data derived from
these measurements were interpreted, any conversion of research outputs into different formats is an act of
interpretation.

Some degree of information loss is inevitable when diverse data are remapped into an alternative schema. The trade-off
between what is lost has to be balanced by the intention of what is gained through interoperability. After all, as long
as the original source is maintained, any loss of fidelity should be recoverable.

A [reference genome](https://en.wikipedia.org/wiki/Reference_genome) - the assembled sequence of (typically) DNA in one
idealised example of a species - may be abstracted as a line-based coordinate system. The terms `genome annotation` or
`genomic track`, as described by [UCSC Genome Browser](https://genome.ucsc.edu/goldenPath/help/hgTracksHelp.html#What),
are used to refer to a series of data units positioned on such a line and referring to "known- or predicted genes, ESTs,
mRNAs, CpG islands, assembly gaps and coverage, chromosomal bands, mouse homologies," and so on (Figure 1).

![Example of genome annotations/tracks visualised in the UCSC Genome Browser](../images/tutorial-5-genome-browser.jpeg)

_Figure 1: Example of genome annotations/tracks visualised in the [UCSC Genome Browser](https://genome.ucsc.edu/).
From [Rosenbloom et. al. (2011)](https://doi.org/10.1093/nar/gkr1012). Nucleic acids research. 40. D912-7. License:
[CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/)_

Knowledge of this isn't necessary to understand the source or schema in this tutorial, but it should be clear that
describing such annotations - and cross-referencing them from a research project, with its specific research
methodology, to online repositories of known genomes - is inherently complex. Given the geographic and research domain
distribution of investigations, ensuring that research can be found and reused is as important as maintaining the
original source data.

If you do want to learn more, this
[F1000 research blog post about FAIRtracks](https://blog.f1000.com/2021/12/07/fairtracks/) and the
[case statement of the FGA-WG initiative](https://www.rd-alliance.org/groups/fairification-genomic-annotations-wg/work-statement/?sow=169894)
offers some insight. However, the domain of overlap between different research made available in a universal explorable
repository is always going to be a subset.

The draft [FAIRtracks Standard](https://github.com/fairtracks/fairtracks_standard/tree/master) consists of a
hierarchical series of individual schemas which cross-reference each other, and include defined ontologies with
reference terms, intended as a minimal standard for genomic track metadata.

- The main [FAIRtracks JSON Schema](https://github.com/fairtracks/fairtracks_standard/blob/master/docs/fairtracks.md),
- This top-level schema contains four arrays of JSON sub-documents for the four main object types in FAIRtracks:
  [`studies`](https://github.com/fairtracks/fairtracks_standard/blob/master/docs/fairtracks_study.md),
  [`experiments`](https://github.com/fairtracks/fairtracks_standard/blob/master/docs/fairtracks_experiment.md),
  [`samples`](https://github.com/fairtracks/fairtracks_standard/blob/master/docs/fairtracks_sample.md), and
  [`tracks`](https://github.com/fairtracks/fairtracks_standard/blob/master/docs/fairtracks_track.md).

FAIRtracks uses [EDAM](https://bioportal.bioontology.org/ontologies/EDAM), a domain ontology of data analysis and data
management in bio- and other sciences. It comprises concepts related to analysis, modelling, optimisation, and the
research data life cycle. Targeting usability by diverse users, the structure of EDAM is relatively simple, divided into
four main sections: Topic, Operation, Data (incl. Identifier), and Format.

This model offers a flexible approach for describing the genomic annotations in a project, albeit one with a stiff
learning curve.

Any conversion from a source schema to FAIRtracks will involve tradeoffs and development of a crosswalk, or
interoperable mapping, between them.

## Strategies for developing interoperable mappings

Not all research projects have the same scale, and any workflow to produce interoperable *FAIRified* metadata that
describes a project must be calibrated to what is appropriate.

For the purposes of this tutorial, the diversity of research capacity and workflows will be reduced to two broad
alignments:

- **Bigs** are teams with a diversity of skills and resources, and an intention to automate conversion of their output
  data between schema definitions and submission objectives,
- **Smalls** are teams with focused or less diverse skills or resources, and an acceptance for manual (or semi-manual)
  conversion of their output data for alternative uses.

The path from project data and resources to interoperable / publication-ready metadata comes down to that team's
capacity to develop and execute conversion processes.

A big research project with predefined metadata structure reduced to a relational database, with a dedicated data
scientist or software engineer to produce automated scripts for export is very different from a small research team
working off ad-hoc spreadsheets and documents.

These constraints imply two different paths towards implementing an interoperable mapping (Figure 2):

- **Direct**, using some general scripting language or a more specialised tool like Omnipy,
- **Convenience**, where simpler scripts or manual operations are performed to convert source to a simplified
  schema with an already-coded set of executable scripts to convert to the final model.

![Research workflows for varying project complexity](../images/tutorial-5-workflow.png)

_Figure 2: Research workflows for varying project complexity_

This tutorial is a guide to the approach a **small** team may take using semi-structured data to produce
FAIRtracks-conformant metadata. Instead of developing software to go direct from source to a formal hierarchical schema,
a more calibrated approach is to work towards a
[convenience schema](../concepts/schemas.md#the-convenience-schema) which has much the same metadata definitions as the
full destination schema, but without the same validation enforcement, and with a simplified structure.

This incremental approach permits data to be transformed and validated via more manageable steps.

## Deriving a convenience schema from a hierarchical model

A **convenience** process works towards producing a single, flattened tabular version of a hierarchical schema, with
*visual* or *tacit* validation, rather than strict enforcement of schema requirements.

This could be as simple as downloading a CSV template with header columns and copying/pasting source data across, or
using **whyqd** to manage the process. The flattened schema should include all information from the hierarchical schema,
and should also be permissive so that incomplete / partial data from multiple spreadsheets can be progressively merged
without issues of validation or completeness blocking individual steps.

Once in this format, an automated executable crosswalk can validate and convert the data into the formal hierarchy as
defined.

The objectives of a *flattened* version of this hierarchy:

- Ideally one - and **only** one - convenience schema definition,
- Accessible as a single CSV with a header-row containing terms from across the original hierarchical version,
- Accessible as a JSON-Schema form for use in **whyqd** or alternative software,
- With definitions for each term adjusted to reflect a more permissive approach to data validation *in this step* -
  validation will still happen before conversion to the standard model,
- A standard script which maps the convenience schema to its final form.

These flattened forms will be available as:

- CSV with header-row
- **whyqd** schema

There are always going to be compromises and one obvious way where this shows up is with sub-tables. Say we had a
top-level table like this:

| Reference | Topic       |
| --------- | ----------- |
| 0001      | New topic A |
| 0002      | New topic B |

Which references sub-level terms like this:

| Reference | Measurement A | Measurement B |
| --------- |---------------|---------------|
| 0001      | 20            | 2.4           |
| 0002      | 24            | 1.8           |

Also, say we need to flatten these data into a convenience table where different types of measurements must be merged.
This would necessitate lists as values in the new table:

| Reference | Topic       | Measurement types | Measurements |
| --------- | ----------- |-------------------|--------------|
| 0001      | New topic A | [A, B]            | [20, 2.4]    |
| 0002      | New topic B | [A, B]            | [24, 1.8]    |

The order of the two sets of lists must correspond to ensure appropriate labelling of the measurements. And, obviously,
it can get more complex than this. However, we have two types of column here:

- *Extracted values* in `Measurements` are extracted directly from the source data. You can write a crosswalk for this
  using **whyqd's** `COLLATE` action.
- *Constant terms* in `Measurement types` are a constant derived from the column headers (here, but the definitions in
  the convenience schema may call for completely different terms). You can add these using the `NEW` action ... however,
  is this appropriate?

**whyqd's** primary purpose is auditable source data extraction into a destination schema. Missing data - whether
constants or derived algorithmically from these source data - are beyond the scope and objective of a **whyqd**
crosswalk.

`NEW` exists primarily to add a cross-reference value to a new table for assembling multiple source tables afterwards.
Certainly, it can be used to add additional data, but using **whyqd** to do this may add additional complexity without
improving audit quality.

Whether you choose to add it via a post-crosswalk script, or in the script itself makes no real difference as it is not
derived from the source.

The implication for designing the convenience schema is that it should give flexibility to the user. All fields should
be optional so that they can be iteratively built up from diverse source data which may be scattered across multiple
source tables, or added in as constants or calculated values later on.

This supports the iterative workflow of transforming into a convenience schema.

Most of the work that follows is in deciding what these metadata mean, and in what happens after **whyqd** has finished.
That is yours to do, so this tutorial has no **Agent** tab.

## 1. Import the source data

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="diatoms.xlsx", mimetype="xlsx")
    sheets = {source.dialect.sheet: source for source in datasource.get}
    for name, source in sheets.items():
        print(name, source.index, len(source.columns))
    ```

    ```text
    Input_data_accession_numbers 49 9
    EnTAP_functional_annotation_sum 49 15
    Software_and_container_versions 66 3
    annotations_descriptive_statist 49 6
    Repeats 49 2
    BUSCO_scores 49 3
    OMArk_scores 49 3
    BUSCO_version_dependencies 7 2
    ```

=== "Command line"

    ```bash
    whyqd source derive diatoms.xlsx
    ```

    ```text
    Error: `diatoms.xlsx` has 8 sheets: `Input_data_accession_numbers`, `EnTAP_functional_annotation_sum`, `Software_and_container_versions`, `annotations_descriptive_statist`, `Repeats`, `BUSCO_scores`, `OMArk_scores`, `BUSCO_version_dependencies`. Specify one as `sheet`. [whyqd:sheet-several]
    Sheet                            Header  Rows  Index  Columns
    Input_data_accession_numbers     row 1   2:50  0:48   A:I (9)
    EnTAP_functional_annotation_sum  row 1   2:50  0:48   A:O (15)
    Software_and_container_versions  row 1   2:67  0:65   A:C (3)
    annotations_descriptive_statist  row 1   2:50  0:48   A:F (6)
    Repeats                          row 1   2:50  0:48   A:B (2)
    BUSCO_scores                     row 1   2:50  0:48   A:C (3)
    OMArk_scores                     row 1   2:50  0:48   A:C (3)
    BUSCO_version_dependencies       row 1   2:8   0:6    A:B (2)
    ```

    Each sheet is a source of its own, and the command line works with one at a time.

Open the spreadsheet as well, and orientate yourself. Six of the eight sheets have 49 rows, one for each species. What
joins them is some variation of `Species name`.

However, while useable data are scattered throughout the sheets, only a subset has a place in FAIRtracks. After
evaluation, these are the four we need, and what we'll call each:

| Sheet                             | Name        | Contains                                                            |
|:----------------------------------|:------------|:--------------------------------------------------------------------|
| `Input_data_accession_numbers`    | `sequences` | What was annotated, from what evidence, and where the results are    |
| `EnTAP_functional_annotation_sum` | `protocols` | The functional annotation, which we reference and don't copy         |
| `BUSCO_scores`                    | `busco`     | The quality of each genome, and of its predicted proteins            |
| `OMArk_scores`                    | `omark`     | The quality of the predicted proteins, by another method             |

## 2. Derive the source schemas

Each sheet needs a source schema:

=== "Python"

    ```python
    names = {
        "sequences": "Input_data_accession_numbers",
        "protocols": "EnTAP_functional_annotation_sum",
        "busco": "BUSCO_scores",
        "omark": "OMArk_scores",
    }
    schemas = {}
    for name, sheet in names.items():
        qd.DataSourceDefinition(source=sheets[sheet]).save(path=f"{name}.data")
        schemas[name] = qd.SchemaDefinition()
        schemas[name].derive_model(data=sheets[sheet])
        schemas[name].save(path=f"{name}.schema")
    print([field.name for field in schemas["busco"].fields.get_all()])
    ```

    ```text
    ['Species name', 'BUSCO scores genome level', 'BUSCO scores protein level']
    ```

=== "Command line"

    ```bash
    whyqd source derive diatoms.xlsx --sheet Input_data_accession_numbers --output sequences.data
    whyqd source derive diatoms.xlsx --sheet EnTAP_functional_annotation_sum --output protocols.data
    whyqd source derive diatoms.xlsx --sheet BUSCO_scores --output busco.data
    whyqd source derive diatoms.xlsx --sheet OMArk_scores --output omark.data
    whyqd schema derive sequences.data
    whyqd schema derive protocols.data
    whyqd schema derive busco.data
    whyqd schema derive omark.data
    whyqd schema show busco.schema
    ```

    ```text
    Field                       Type    Required  Categories  Policy
    Species name                string
    BUSCO scores genome level   string
    BUSCO scores protein level  string
    ```

The destination schema is `fairtracks.json`, which you have already saved. It has 38 fields, and none of them is
required.

## 3. Define a crosswalk for each sheet

!!! tip "Strategy"
    `NEW` actions are best for supporting cross-referencing between related tables, rather than ubiquitously adding
    missing constants. **whyqd** is a curation and audit transparency tool between *source* and *destination*, rather
    than a means for adding or manipulating data to create new or derived fields.

!!! abstract "Save the actions"
    Write each of these in a text editor. They are the same however you work:

    ```text title="sequences.txt"
    SELECT > 'local_id' < ['Species name']
    SELECT > 'track_assembly_id' < ['Genome assembly accession number']
    NEW > 'track_feature' < ['http://purl.obolibrary.org/obo/SO_0000704']
    COLLATE > 'experiment_evidence_global_id' < ['RNAseq Libraries used for annotation', 'Legacy genome assembly accession number or protein source (protein sequence source used for annotation)', 'OrthoDB Proteins']
    COLLATE > 'experiment_annotation_method_name' < ['Annotation method']
    COLLATE > 'study_publication' < ['Data Zenodo DOI', 'Publication with Methods Descripton']
    SELECT > 'track_file_url' < ['Data File on Zenodo']
    NEW > 'study_study_name' < ['Annotation of protein-coding genes in 49 diatom genomes from the Bacillariophyta clade']
    NEW > 'study_contact_name' < ['Katharina Hoff']
    NEW > 'study_contact_email' < ['katharina.hoff@uni-greifswald.de']
    NEW > 'study_contact_orcid' < ['orcid:0000-0002-7333-8390']
    NEW > 'experiment_technique' < ['http://edamontology.org/operation_0362']
    NEW > 'track_file_format' < ['http://edamontology.org/format_1975']
    ```

    ```text title="protocols.txt"
    SELECT > 'local_id' < ['Species']
    NEW > 'experiment_compute_protocol_description' < ['https://docs.google.com/spreadsheets/d/1_1wKibSXbi8MQCTqpK03ytuQH71yn28xKuRS1i-mVSw/edit?gid=52185137#gid=52185137']
    ```

    ```text title="busco.txt"
    SELECT > 'local_id' < ['Species name']
    COLLATE > 'track_evaluation_method_value' < ['BUSCO scores genome level', 'BUSCO scores protein level']
    ```

    ```text title="omark.txt"
    SELECT > 'local_id' < ['Species name']
    COLLATE > 'track_evaluation_method_value' < ['OMArk sum']
    ```

The first action of each crosswalk identifies the reference field, `local_id`, which we need to join them afterwards.
With only one source field, [`SELECT`](../actions/select.md) does the same as the [`RENAME`](../actions/rename.md) of
the
previous tutorials.

We have added a number of static terms (e.g. `'Katharina Hoff'` in the `study_contact_name` destination field), but this
did not need to be done here. The ones that are links, such as `http://edamontology.org/format_1975`, are terms from
EDAM and the [Sequence Ontology](http://www.sequenceontology.org/). That one is GFF3.

[`COLLATE`](../actions/collate.md) produces the lists. `Descripton` is how the source spells it, so it's how we spell it
too.

=== "Python"

    ```python
    from pathlib import Path

    crosswalks = {}
    for name, sheet in names.items():
        crosswalks[name] = qd.CrosswalkDefinition()
        crosswalks[name].set(schema_source=schemas[name], schema_destination="fairtracks.json")
        crosswalks[name].actions.add_multi(terms=Path(f"{name}.txt").read_text().splitlines())
        crosswalks[name].save(path=f"{name}.crosswalk")
    report = crosswalks["sequences"].diagnose(data_source=sheets[names["sequences"]])
    print(report.findings[0].message)
    ```

    ```text
    Field `experiment_evidence_global_id` has 3 items, from action 3: 1 `RNAseq Libraries used for annotation`, 2 `Legacy genome assembly accession number or protein source (protein sequence source used for annotation)`, and 3 `OrthoDB Proteins`.
    ```

=== "Command line"

    ```bash
    whyqd crosswalk new --source sequences.schema --destination fairtracks.json --output sequences.crosswalk
    whyqd crosswalk new --source protocols.schema --destination fairtracks.json --output protocols.crosswalk
    whyqd crosswalk new --source busco.schema --destination fairtracks.json --output busco.crosswalk
    whyqd crosswalk new --source omark.schema --destination fairtracks.json --output omark.crosswalk
    whyqd crosswalk add sequences.crosswalk --file sequences.txt
    whyqd crosswalk add protocols.crosswalk --file protocols.txt
    whyqd crosswalk add busco.crosswalk --file busco.txt
    whyqd crosswalk add omark.crosswalk --file omark.txt
    whyqd crosswalk diagnose sequences.crosswalk --data sequences.data
    ```

    ```text
    Fact: Field `experiment_evidence_global_id` has 3 items, from action 3: 1 `RNAseq Libraries used for annotation`, 2 `Legacy genome assembly accession number or protein source (protein sequence source used for annotation)`, and 3 `OrthoDB Proteins`. [whyqd:list-items]
    ...
    ```

Note what is at each position of `experiment_evidence_global_id`. We'll need it when we add what type of evidence each
one
is.

## 4. Transform each sheet

=== "Python"

    ```python
    outputs = {
        "sequences": "sequences.parquet",
        "protocols": "protocols.csv",
        "busco": "busco.parquet",
        "omark": "omark.parquet",
    }
    for name, sheet in names.items():
        transform = qd.TransformDefinition(crosswalk=crosswalks[name], data_source=sheets[sheet])
        transform.process()
        transform.save(path=outputs[name])
        print(name, transform.data.shape)
    ```

    ```text
    sequences (49, 13)
    protocols (49, 2)
    busco (49, 2)
    omark (49, 2)
    ```

=== "Command line"

    ```bash
    whyqd transform run sequences.crosswalk sequences.data --output sequences.parquet
    whyqd transform run busco.crosswalk busco.data --output busco.parquet
    whyqd transform run omark.crosswalk omark.data --output omark.parquet
    ```

    ```bash
    whyqd transform run protocols.crosswalk protocols.data --output protocols.csv
    ```

    ```text
    49 rows, 2 columns.
    Field                                    Type    Rows filled
    local_id                                 string  49
    experiment_compute_protocol_description  string  49
    Wrote protocols.csv.
    Wrote protocols.transform.
    Wrote protocols.csv-metadata.json.
    ```

Three of these contain lists, so we save them as Parquet. `protocols` has none, so it can be a CSV, which anyone can
open. A CSV contains only text, so **whyqd** saves a second file beside it, `protocols.csv-metadata.json`, which records
the type of each column. [Share both](../workflow/share.md#share-it).

## 5. Merge them into one table

This leaves us with four files which need to be merged into our single convenience schema. That is no longer a
crosswalk,
so use whichever data software you prefer. Here we use [pandas](https://pandas.pydata.org/), which
[`pip install "whyqd[pandas]"`](../installation.md) installs with what it needs to read Parquet.

There are three special cases:

- `track_evaluation_method_value` is in both `busco` and `omark`. Each is a list, and we need one list of all three
  values.
- A list of values needs a corresponding list of what each one is. `track_evaluation_method_name` names the scores, and
  `experiment_evidence_evidence_type` is the type of each item of evidence. Both are constants.
- `track_file_name` is not in the source, but it is the last part of `track_file_url`.

=== "Python"

    ```python
    import pandas as pd

    sequences = pd.read_parquet("sequences.parquet")
    protocols = pd.read_csv("protocols.csv")
    busco = pd.read_parquet("busco.parquet")
    omark = pd.read_parquet("omark.parquet")

    # 1. Join the two lists of scores for each species into one
    scores = busco.merge(omark, on="local_id", suffixes=("_busco", "_omark"), validate="1:1")
    scores["track_evaluation_method_value"] = [
        [*first, *second]
        for first, second in zip(
            scores["track_evaluation_method_value_busco"], scores["track_evaluation_method_value_omark"]
        )
    ]
    scores = scores[["local_id", "track_evaluation_method_value"]]

    # 2. Merge the four into one
    fairtracks = sequences.merge(protocols, how="outer", on="local_id", validate="1:1")
    fairtracks = fairtracks.merge(scores, how="outer", on="local_id", validate="1:1")

    # 3. Add the lists that name the items of another, in the same order
    count = len(fairtracks)
    fairtracks["track_evaluation_method_name"] = [
        ["BUSCO scores genome level", "BUSCO scores protein level", "OMArk sum"]
    ] * count
    fairtracks["experiment_evidence_evidence_type"] = [["RNA", "proteins", "protein database"]] * count

    # 4. Derive the name of each file from its link
    fairtracks["track_file_name"] = fairtracks["track_file_url"].str.extract(r"/files/([^?]+)", expand=False)

    print(fairtracks.shape)
    first = fairtracks.iloc[0]
    print(first["local_id"], first["track_file_name"])
    for name, value in zip(first["track_evaluation_method_name"], first["track_evaluation_method_value"]):
        print(name, "|", value.splitlines()[0])
    for name, value in zip(first["experiment_evidence_evidence_type"], first["experiment_evidence_global_id"]):
        print(name, "|", value)
    ```

    ```text
    (49, 18)
    Asterionella formosa Asterionella_formosa.gff3.gz
    BUSCO scores genome level | C:95.0%[S:94.0%,D:1.0%],F:1.0%,M:4.0%,n:100,E:1.1%
    BUSCO scores protein level | C:98.0%[S:81.0%,D:17.0%],F:1.0%,M:1.0%,n:100
    OMArk sum | #The selected clade was Ochrophyta
    RNA | SRR5749612
    proteins | None
    protein database | Viridiplantae+Stramenopiles (https://bioinf.uni-greifswald.de/bioinf/partitioned_odb11/)
    ```

=== "Command line"

    **whyqd** has no command for this. The code in the **Python** tab reads only the four files you have just saved, so
    you can run it as it is.

There are still 49 rows, so every species was in every sheet, and each only once. `validate="1:1"` would have stopped us
if not.

The second item of evidence for *Asterionella formosa* is `None`, and it must stay there. Remove it, and the protein
database moves up to where `proteins` should be.

If there are any other constant fields you wish to add, you can do so now, and then save the file with
`fairtracks.to_parquet("diatoms.parquet")`. **Save this code as well.** **whyqd** has a record of the four crosswalks,
and knows nothing of what you did here.

## 6. Validate, and share

=== "Python"

    ```python
    for name, output in outputs.items():
        validated = qd.TransformDefinition()
        print(
            name,
            validated.validate(
                transform=f"{name}.transform",
                data_destination=output,
                mimetype_destination=output.split(".")[-1],
            ),
        )
    ```

    ```text
    sequences True
    protocols True
    busco True
    omark True
    ```

=== "Command line"

    ```bash
    whyqd transform validate sequences.transform
    whyqd transform validate protocols.transform
    whyqd transform validate busco.transform
    ```

    ```bash
    whyqd transform validate omark.transform
    ```

    ```text
    The source, the actions, and the output `omark.parquet` are those recorded.
    ```

Share the four transforms and their outputs, the source, and the code that merges them. With those, anyone can get from
the original spreadsheet to your table, and confirm each step.

## Expanding from `convenience` to a formal schema

The convenience schema is a formally defined data structure. The formal FAIRtracks model is, likewise, defined. While
complex - and beyond the scope of this tutorial - a standardised mapping script can be written which converts (or
expands) the convenience method to its final form.

Not only does such a script only need to be written once, it only needs to be written once *at all*. Meaning that the
FAIRtracks team will do this once the schemas are finalised and you would be able to run this automatically.

!!! tip "Strategy"
    The `convenience` schema did not fully validate all the terms and values. The next step, going into the formal
    schema, will run these checks and will raise exceptions if there are any problems. That means converting to the
    convenience schema supports the transformation process, but is not the final step just yet.

The process of going from *schemas in use* to *schemas for interoperability* is slow and needs to be done carefully and
methodically.

If such work is to be performed regularly, and you have the resources, then it makes sense to formalise your source data
schema and script the validation and conversion process in advance. That way the transformation happens automatically,
and is invisible to your daily work.

If not, then the approach detailed here is likely to be the most useful to you.
