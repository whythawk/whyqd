# whyqd: simplicity, transparency, speed

[![Documentation Status](https://readthedocs.org/projects/whyqd/badge/?version=latest)](https://whyqd.readthedocs.io/en/latest/)
[![Build Status](https://github.com/whythawk/whyqd/actions/workflows/python-package.yml/badge.svg)](https://github.com/whythawk/whyqd/actions)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.4195046.svg)](https://doi.org/10.5281/zenodo.4195046)

> More research, less wrangling

[**whyqd**](https://whyqd.com) (/wɪkɪd/) is a curatorial toolkit intended to produce well-structured and predictable
data for research analysis. It provides an intuitive method for creating schema-to-schema crosswalks for restructuring
messy data to conform to a standardised metadata schema.

You write, save, and share the definitions that perform the transformation, so that anyone can read what you decided,
and validate that your output is the product of your source data.

Work in Python, at the command line, or through an AI agent. Read the
[documentation](https://whyqd.readthedocs.io/en/latest/), or, if you have definitions or code from **whyqd** 1.x, start
with [migrating to 2.0](https://whyqd.readthedocs.io/en/latest/migration/).

## Why use it?

**whyqd** allows you to get to work without requiring you to achieve buy-in from anyone or change your existing code.
Use it when you don't want to spend days or weeks slogging through data just to test whether they are even useful, or
to change your code every time your source data change.

It takes a [Cthulhu dataset](https://whyqd.readthedocs.io/en/latest/tutorials/tutorial3/) like this:

![UNDP Human Development Index 2007-2008](https://raw.githubusercontent.com/whythawk/whyqd/master/docs/images/undp-hdi-2007-8.jpg)
*UNDP Human Development Index 2007-2008: a beautiful example of messy data.*

To this, shown here for one country:

| country_name | hdi_category | indicator_name | year | publication_year | values | reference |
|:---|:---|:---|:---|:---|---:|:---|
| Sierra Leone | LOW HUMAN DEVELOPMENT | HDI rank | | 2007 | 177 | e, e |
| Sierra Leone | LOW HUMAN DEVELOPMENT | Human poverty index (HPI-1) - Rank | | 2007 | 102 | e, e |
| Sierra Leone | LOW HUMAN DEVELOPMENT | Human poverty index (HPI-1) - Value (%) | | 2007 | 51.7 | e, e |
| Sierra Leone | LOW HUMAN DEVELOPMENT | Probability at birth of not surviving to age 40 (% of cohort) | 2000-05 | 2007 | 45.6 | e, e |

## Installation

You need Python 3.12 or later. Install **whyqd** with your favourite package manager:

```bash
pip install whyqd
```

[Installation](https://whyqd.readthedocs.io/en/latest/installation/) describes how to install the `whyqd` command on its
own, and the extras for pandas, XLSX, PDFs, and published term lists.

## An example

A council has published a list of tax relief, `council.csv`:

```csv
Property Ref,Relief Type,Start Date,RV
0000130842,Small Business Relief,13/04/2024,"8,600"
0000130850,Retail Discount,01/05/2024,"12,250"
```

Describe the source, define the destination, and write an action for each change between them:

```python
import whyqd as qd

datasource = qd.DataSourceDefinition()
datasource.derive_model(source="council.csv", mimetype="csv")

schema_source = qd.SchemaDefinition()
schema_source.derive_model(data=datasource.get)
schema_source.fields.update(term={"name": "Start Date", "type": "date", "policy": {"format": "dd/MM/yyyy"}})
schema_source.fields.update(
    term={"name": "RV", "type": "number", "policy": {"format": {"decimalChar": ".", "groupChar": ","}}}
)
schema_source.fields.set_categories(name="Relief Type", terms=datasource.get_data())

schema_destination = qd.SchemaDefinition(
    source={
        "name": "reliefs",
        "fields": [
            {"name": "ba_ref", "type": "string", "constraints": {"required": True}},
            {
                "name": "relief",
                "type": "string",
                "constraints": {"enum": [{"name": "small_business"}, {"name": "retail"}]},
            },
            {"name": "relief_start", "type": "date"},
            {"name": "rateable_value", "type": "number"},
        ],
    }
)

crosswalk = qd.CrosswalkDefinition()
crosswalk.set(schema_source=schema_source, schema_destination=schema_destination)
crosswalk.actions.add_multi(
    terms=[
        "RENAME > 'ba_ref' < ['Property Ref']",
        "CATEGORISE > 'relief'::'small_business' < 'Relief Type'::['Small Business Relief']",
        "CATEGORISE > 'relief'::'retail' < 'Relief Type'::['Retail Discount']",
        "RENAME > 'relief_start' < ['Start Date']",
        "RENAME > 'rateable_value' < ['RV']",
    ]
)

transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
transform.process()
transform.save(path="council.parquet")
for row in transform.data.rows():
    print(*row)
```

```text
0000130842 small_business 2024-04-13 8600.0
0000130850 retail 2024-05-01 12250.0
```

It also saves `council.transform`, a record of the source, the actions, and the output, by which anyone can validate
that one came from the other.

The [quick start](https://whyqd.readthedocs.io/en/latest/quickstart/) explains each step, and does the same at the
command line and through an agent.

## How does it work?

> Crosswalks are mappings of the relationships between fields defined in different metadata
> [schemas](https://whyqd.readthedocs.io/en/latest/workflow/destination-schema/). Ideally, these are one-to-one, where a
> field in one has an exact match in the other. In practice, it's more complicated than that.

Your workflow is:

1. [Import your source data](https://whyqd.readthedocs.io/en/latest/workflow/import/), and review their structure,
2. [Derive a source schema](https://whyqd.readthedocs.io/en/latest/workflow/source-schema/),
3. [Define a destination schema](https://whyqd.readthedocs.io/en/latest/workflow/destination-schema/),
4. [Prepare a correspondence](https://whyqd.readthedocs.io/en/latest/workflow/correspondence/), if your source data have
   categories to map to a list of terms,
5. [Define a crosswalk](https://whyqd.readthedocs.io/en/latest/workflow/crosswalk/), as a series of actions,
6. [Transform your source data](https://whyqd.readthedocs.io/en/latest/workflow/transform/),
7. [Validate your output, and share it](https://whyqd.readthedocs.io/en/latest/workflow/share/) with its definitions and
   a citation.

Eight tutorials guide you through typical scenarios:

- [Aligning multiple sources of local government data from a many-headed Excel spreadsheet to a single schema](https://whyqd.readthedocs.io/en/latest/tutorials/tutorial1/)
- [Pivoting wide-format data into archival long-format](https://whyqd.readthedocs.io/en/latest/tutorials/tutorial2/)
- [Wrangling Cthulhu data without losing your mind](https://whyqd.readthedocs.io/en/latest/tutorials/tutorial3/)
- [Transforming data containing American dates, currencies as strings and misaligned columns](https://whyqd.readthedocs.io/en/latest/tutorials/tutorial4/)
- [Derive a convenience schema from a formal hierarchical metadata definition](https://whyqd.readthedocs.io/en/latest/tutorials/tutorial5/)
- [Correcting a malformed source data structure](https://whyqd.readthedocs.io/en/latest/tutorials/tutorial6/)
- [Updating linked data term lists](https://whyqd.readthedocs.io/en/latest/tutorials/tutorial7/)
- [Standardising country names](https://whyqd.readthedocs.io/en/latest/tutorials/tutorial8/)

## Changelog

The [changelog](https://whyqd.readthedocs.io/en/latest/changelog/) lists what each release changed.

## Background and funding

**whyqd** was created to serve a continuous data wrangling process, including collaboration on more complex messy
sources, ensuring the integrity of the source data, and producing a complete audit trail from data imported to our
database, back to source. You can see the product of that at [openLocal.uk](https://openlocal.uk).

**whyqd** [received initial funding](https://eoscfuture-grants.eu/meet-the-grantees/implementation-no-code-method-schema-schema-data-transformations-interoperability)
from the European Union's Horizon 2020 research and innovation programme under grant agreement No 101017536. Technical
development support is from [EOSC Future](https://eoscfuture.eu/) through the
[RDA Open Call mechanism](https://eoscfuture-grants.eu/provider/research-data-alliance), based on evaluations of
external, independent experts.

The "backronym" for **whyqd** /wɪkɪd/ is *Whythawk Quantitative Data*. [Whythawk](https://whythawk.com) is an open data
science and open research technical consultancy.

## Licence

The [**whyqd** Python distribution](https://github.com/whythawk/whyqd) is licensed under the terms of the
[BSD 3-Clause license](https://github.com/whythawk/whyqd/blob/master/LICENSE). All documentation is released under
[Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). **whyqd** tradenames and
marks are copyright [Whythawk](https://whythawk.com).
