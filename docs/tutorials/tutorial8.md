---
title: Tutorial 8 - Standardising country names
summary: Join two sources that spell the names of countries differently, by mapping both to a published list, and decide what to do when the countries themselves have changed.
authors:
  - Gavin Chait
tags: linked data, term list, correspondence, countries, curation, tutorial
---
# Tutorial 8: Standardising country names

Everyone knows what a country is called, until they have to join two spreadsheets.

In [Tutorial 2](tutorial2.md) we restructured the World Bank's data on urban population, and in
[Tutorial 3](tutorial3.md) the UN's *Human Development Report*. Both have a row for each country, and you'd think that
you could now put them side by side.

| World Bank | Human Development Report |
|---|---|
| Korea, Rep. | Korea (Republic of) |
| Egypt, Arab Rep. | Egypt |
| Vietnam | Viet Nam |
| Eswatini | Swaziland |
| Congo, Dem. Rep. | Congo (Democratic Republic of the) |

!!! abstract "Learning outcomes"
    - Map the names in a source to a published list of countries
    - Use the mappings from one source to propose those for the next
    - Recognise when two names are the same, and what they name is not
    - Extend a schema and a crosswalk that you already have

    This continues from both tutorials. Make a new folder, and copy into it:

    - `urban.parquet`, from [Tutorial 2](tutorial2.md)
    - `interim.parquet`, `interim.data`, `interim.json`, `actions.txt`, and `report.json`, from
      [Tutorial 3](tutorial3.md)

    Then save these with them:

    - [The list of countries](https://github.com/whythawk/whyqd/blob/e5183ce84563ae441b8c58ea52d10e48db5f35f3/tests/data/term-lists/countries-20261209.rdf),
      as `countries.rdf`
    - [The World Bank's names, mapped to it](https://github.com/whythawk/whyqd/blob/e5183ce84563ae441b8c58ea52d10e48db5f35f3/tests/data/term-lists/world-bank-countries.json),
      as `world_bank.json`. You don't need it for the **Python** tab, which creates the same mappings.

## Background

There are many lists of countries. We'll use
[Countries and territories](http://publications.europa.eu/resource/dataset/country), from
the Publications Office of the European Union, in the version of 9 December 2026. Its reuse is authorised if you
acknowledge the source. Ours is an excerpt: it has every term, but only the English and French labels, as the whole
file is much larger.

It has an IRI for each country, a label, and the codes that other systems use for it. Those include ISO 3166's
three-letter codes, such as `KOR`, which the World Bank uses too.

Names of countries are political. Whether somewhere is on a list, and what it's called, was decided by whoever
publishes it, and others will disagree. When you choose a list you accept its publisher's decisions, so say which list
you chose. We'll leave it there.

## Strategy

!!! tip "Strategy"
    Don't correct the names in your source, and don't map one source to another. Map each source to the same published
    list, and keep the mappings in a file of their own. Every source you map makes the next one easier.

That file is a [correspondence](../workflow/correspondence.md). It has a mapping for each name, and the reason for it.

As in [Tutorial 7](tutorial7.md), you need `whyqd[rdf]`, and the environment variable `WHYQD_STORE` set to the path of a
folder to store the list in. [Installation](../installation.md) describes both.

## 1. Derive the term list

=== "Python"

    ```python
    import whyqd as qd

    countries = qd.TermListDefinition()
    try:
        countries.derive_model(source="countries.rdf")
    except ValueError as error:
        print(error)
    ```

    ```text
    The terms of `countries.rdf` have codes in 27 systems: `NAC`, `ISO_3166_1_ALPHA_2`, `ISO_3166_1_ALPHA_3`, `EP`, `ISO_3166_1_NUM`, `IANA_DOMAIN`, `TED`, `TED_SCHEMA`, `ISG_COU`, `UNSD_GEOSCHEME`, and 17 more. Specify the one to use by `notation`. [whyqd:term-list-codes]
    ```

=== "Command line"

    ```bash
    whyqd termlist derive countries.rdf
    ```

    ```text
    Error: The terms of `countries.rdf` have codes in 27 systems: `NAC`, `ISO_3166_1_ALPHA_2`, `ISO_3166_1_ALPHA_3`, `EP`, `ISO_3166_1_NUM`, `IANA_DOMAIN`, `TED`, `TED_SCHEMA`, `ISG_COU`, `UNSD_GEOSCHEME`, and 17 more. Specify the one to use by `notation`. [whyqd:term-list-codes]
    ```

=== "Agent"

    **Tell it** what you have, and what you want to end with:

    > Use the whyqd command line. Read `whyqd guide` first, before you open any file.
    >
    > I have two datasets about countries, urban.parquet from the World Bank, and interim.data, which I still have to
    > restructure into report.json using the actions in actions.txt. They spell the countries differently, and I need to
    > join them. countries.rdf is the EU's list of countries. I want both to use the same three-letter codes. Start with
    > the list.

    **It should report** that the list has codes in many systems, and which one it chose. The agent works at the command
    line, so ask it to show you what **whyqd** printed. It should look like the output in the **Command line** tab, here
    and at every step.

    Before a step that shows it cells of your data, it should tell you that they are sent to its model's provider, and
    [ask you first](../installation.md#through-an-agent).

There are 27 ways to write a code for a country, just in this file. We want the one that the World Bank uses:

=== "Python"

    ```python
    countries.derive_model(source="countries.rdf", notation="ISO_3166_1_ALPHA_3")
    countries.save(path="countries.termlist")
    countries.store()
    print(countries.get.release, len(countries.get.terms))
    for term in countries.get.terms:
        if "Sudan" in term.label or "Soviet" in term.label:
            print(term.code, term.label, term.deprecated)
    ```

    ```text
    20261209-0 349
    SDN Sudan False
    SSD South Sudan False
    SUN Soviet Union True
    ```

=== "Command line"

    ```bash
    whyqd termlist derive countries.rdf --notation ISO_3166_1_ALPHA_3
    whyqd termlist store countries.termlist
    whyqd termlist show countries.termlist --matching Soviet
    ```

    ```text
    countries_and_territories 20261209-0: 349 terms, 1 matching.
    Term                                      Label
    http://publications.europa.eu/resource/…  Soviet Union  retired
    ```

=== "Agent"

    **It should report** 349 terms, in version 20261209-0.

    **Ask it** for any countries that no longer exist. There are more than you'd expect.

There are not 349 countries. The list includes territories, regions, and countries that have ended, such as the Soviet
Union. Those are *retired*, and none has a replacement. Which one would you choose?

## 2. Map the World Bank's names

The World Bank's data already have a code for each name, so let the codes do the work. Then look at whatever is left:

=== "Python"

    ```python
    import polars as pl

    names = pl.read_parquet("urban.parquet").select("country_name", "country_code").unique(maintain_order=True)
    terms = {term.code: term for term in countries.get.terms if term.code}
    shared = [(name, code) for name, code in names.rows() if code in terms]
    print(len(names), "names,", len(shared), "with a code in the list")
    print(sum(terms[code].label != name for name, code in shared), "of those are spelt differently")
    print([name for name, code in names.rows() if code not in terms][:5])
    ```

    ```text
    264 names, 215 with a code in the list
    35 of those are spelt differently
    ['Arab World', 'Central Europe and the Baltics', 'Channel Islands', 'Caribbean small states', 'East Asia & Pacific (excluding high income)']
    ```

=== "Command line"

    There is no command to match by code, so we've done it for you, in `world_bank.json`. Open it in a text editor. It
    has 264 mappings like these:

    ```text
    {
      "subjectLabel": "Korea, Rep.",
      "objectId": "http://publications.europa.eu/resource/authority/country/KOR",
      "reason": {
        "comment": "Both publishers use the code KOR."
      }
    }
    ```

=== "Agent"

    **Tell it** how to match them, and where the result is:

    > The World Bank data already have a code for each country, and the EU list has the same ones. The matches are in
    > world_bank.json. Check them, and tell me about any that aren't matched by code.

    **It should report** that 215 are matched by code, and 49 are not.

Of the 264, 215 have a code in the list. The other 49 need a person:

- 47 are not countries, but groups of them, such as *Arab World*.
- Kosovo is `XKX` in the World Bank's data, which is not an ISO code. The list has Kosovo, so we map it ourselves.
- *Channel Islands* is one name in the World Bank's data, and two terms in the list, Guernsey and Jersey. Neither is
  right.

A name with no equivalent is mapped to `sssom:NoTermFound`, with the reason. That's a decision, and it's not the same as
leaving it out, which could mean that nobody has looked.

=== "Python"

    ```python
    scheme = countries.get.iri
    by_hand = {
        "XKX": (f"{scheme}/XKX", "The World Bank uses XKX, which is not an ISO code."),
        "CHI": ("sssom:NoTermFound", "Guernsey and Jersey, which are two terms in the list."),
    }
    mappings = []
    for name, code in names.rows():
        if code in terms:
            target, comment = terms[code].iri, f"Both publishers use the code {code}."
        else:
            target, comment = by_hand.get(code, ("sssom:NoTermFound", "Not a country."))
        mappings.append({"subjectLabel": name, "objectId": target, "reason": {"comment": comment}})

    world_bank = qd.CorrespondenceDefinition(
        source={"name": "world_bank", "release": "1", "object": countries.reference(), "mappings": []}
    )
    world_bank.add(mappings=mappings)
    world_bank.save(path="world_bank.correspondence")
    print(len(world_bank.get.mappings), "mappings")
    ```

    ```text
    264 mappings
    ```

=== "Command line"

    ```bash
    whyqd correspondence new --term-list countries.termlist --release 1 --output world_bank.correspondence
    whyqd correspondence add world_bank.correspondence --mappings world_bank.json --release 1
    ```

    ```text
    Wrote world_bank.correspondence, 264 in all.
    ```

=== "Agent"

    **Tell it** to save them as a correspondence, once you agree with the 49.

    **Check** what it did with *Channel Islands*. An agent asked to match everything will be tempted to choose one.

## 3. Propose mappings for the report

The report has no codes, only names. But we now have 264 names that somebody has already dealt with, so see how many are
the same:

=== "Python"

    ```python
    interim = qd.DataSourceDefinition(source="interim.data")
    schema_interim = qd.SchemaDefinition(source="interim.json")
    schema_interim.fields.set_categories(name="Country", terms=interim.get_data())
    schema_interim.save(path="interim.json")
    source_terms = schema_interim.fields.source_terms(name="Country", terms=interim.get_data())

    report = qd.CorrespondenceDefinition()
    for finding in report.propose_model(
        correspondence=world_bank,
        source_terms=source_terms,
        release="1",
        match="punctuation",
        source="world_bank.correspondence",
    ):
        print(finding.message)
    print(len(report.get.mappings), "proposed, of", len(source_terms))
    ```

    ```text
    Correspondence `world_bank` has no mapping that matches `Hong Kong, China (SAR)`, `Korea (Republic of)`, `Bahamas`, `Saint Kitts and Nevis`, `Libyan Arab Jamahiriya`, `Saint Lucia`, `Venezuela (Bolivarian Republic of)`, `Saint Vincent and the Grenadines`, `Iran (Islamic Republic of)`, `Cape Verde`, `Viet Nam`, `Occupied Palestinian Territories`, `Egypt`, `Lao People's Democratic Republic`, `Congo`, `Swaziland`, `Yemen`, `Gambia`, `Tanzania (United Republic of)`, `Côte d'Ivoire`, and `Congo (Democratic Republic of the)`, in 21 cells, so none is proposed. Map each term yourself.
    105 proposed, of 126
    ```

=== "Command line"

    ```bash
    whyqd schema field interim.json Country --categories-from interim.data
    whyqd correspondence propose world_bank.correspondence --data interim.data --column Country --match punctuation --release 1 --output report.correspondence
    ```

    ```text
    Fact: Correspondence `world_bank` has no mapping that matches `Hong Kong, China (SAR)`, `Korea (Republic of)`, `Bahamas`, `Saint Kitts and Nevis`, `Libyan Arab Jamahiriya`, `Saint Lucia`, `Venezuela (Bolivarian Republic of)`, `Saint Vincent and the Grenadines`, `Iran (Islamic Republic of)`, `Cape Verde`, `Viet Nam`, `Occupied Palestinian Territories`, `Egypt`, `Lao People's Democratic Republic`, `Congo`, `Swaziland`, `Yemen`, `Gambia`, `Tanzania (United Republic of)`, `Côte d'Ivoire`, and `Congo (Democratic Republic of the)`, in 21 cells, so none is proposed. Map each term yourself. [whyqd:term-unmatched]
    Wrote report.correspondence, 105 in all.
    ```

=== "Agent"

    **Tell it** to use what you have:

    > Now do the country names in interim.data. Use the World Bank's matches wherever the names are the same, and give me
    > a list of the rest.

    **It should report** 105 proposed, and the 21 that are not.

    **Check** that it has asked you about the 21, and hasn't matched them itself. It will know most of them, and will be
    very sure of *Congo*.

`punctuation` ignores differences in case and punctuation, and nothing else. **whyqd** doesn't guess that *Viet Nam* is
*Vietnam*, because the same guess would match *Niger* with *Nigeria*.

## 4. Map the rest

!!! abstract "Save the mappings"
    Write these in a text editor. They are the same however you work:

    ```json title="names.json"
    [
      {"subjectLabel": "Hong Kong, China (SAR)", "objectId": "http://publications.europa.eu/resource/authority/country/HKG"},
      {"subjectLabel": "Korea (Republic of)", "objectId": "http://publications.europa.eu/resource/authority/country/KOR"},
      {"subjectLabel": "Bahamas", "objectId": "http://publications.europa.eu/resource/authority/country/BHS"},
      {"subjectLabel": "Saint Kitts and Nevis", "objectId": "http://publications.europa.eu/resource/authority/country/KNA"},
      {"subjectLabel": "Libyan Arab Jamahiriya", "objectId": "http://publications.europa.eu/resource/authority/country/LBY",
       "reason": {"comment": "Libya's name until 2011."}},
      {"subjectLabel": "Saint Lucia", "objectId": "http://publications.europa.eu/resource/authority/country/LCA"},
      {"subjectLabel": "Venezuela (Bolivarian Republic of)", "objectId": "http://publications.europa.eu/resource/authority/country/VEN"},
      {"subjectLabel": "Saint Vincent and the Grenadines", "objectId": "http://publications.europa.eu/resource/authority/country/VCT"},
      {"subjectLabel": "Iran (Islamic Republic of)", "objectId": "http://publications.europa.eu/resource/authority/country/IRN"},
      {"subjectLabel": "Cape Verde", "objectId": "http://publications.europa.eu/resource/authority/country/CPV",
       "reason": {"comment": "Cabo Verde's name in English until 2013."}},
      {"subjectLabel": "Viet Nam", "objectId": "http://publications.europa.eu/resource/authority/country/VNM"},
      {"subjectLabel": "Occupied Palestinian Territories", "objectId": "http://publications.europa.eu/resource/authority/country/PSE"},
      {"subjectLabel": "Egypt", "objectId": "http://publications.europa.eu/resource/authority/country/EGY"},
      {"subjectLabel": "Lao People's Democratic Republic", "objectId": "http://publications.europa.eu/resource/authority/country/LAO"},
      {"subjectLabel": "Congo", "objectId": "http://publications.europa.eu/resource/authority/country/COG",
       "reason": {"comment": "The report lists the Democratic Republic of the Congo separately."}},
      {"subjectLabel": "Swaziland", "objectId": "http://publications.europa.eu/resource/authority/country/SWZ",
       "reason": {"comment": "Eswatini's name until 2018."}},
      {"subjectLabel": "Yemen", "objectId": "http://publications.europa.eu/resource/authority/country/YEM"},
      {"subjectLabel": "Gambia", "objectId": "http://publications.europa.eu/resource/authority/country/GMB"},
      {"subjectLabel": "Tanzania (United Republic of)", "objectId": "http://publications.europa.eu/resource/authority/country/TZA"},
      {"subjectLabel": "Côte d'Ivoire", "objectId": "http://publications.europa.eu/resource/authority/country/CIV"},
      {"subjectLabel": "Congo (Democratic Republic of the)", "objectId": "http://publications.europa.eu/resource/authority/country/COD"}
    ]
    ```

Most are only spelt differently. Some countries have changed their names since 2007, and those have a reason, as whoever
reads this next may never have heard of Swaziland.

=== "Python"

    ```python
    import json
    from pathlib import Path

    report.add(mappings=json.loads(Path("names.json").read_text(encoding="utf-8")))
    print(len(report.get.mappings), "mappings")
    ```

    ```text
    126 mappings
    ```

=== "Command line"

    ```bash
    whyqd correspondence add report.correspondence --mappings names.json --release 1
    ```

    ```text
    Wrote report.correspondence, 126 in all.
    ```

=== "Agent"

    **Tell it** what each of the 21 is, or give it `names.json`.

    **It should report** 126 mappings.

    **Check** the two Congos. They are different countries.

## 5. Review what matched

That's all 126, and it would be easy to stop here. But we have only looked at the names that *didn't* match.

The report was published in 2007. In 2011, South Sudan became independent. *Sudan* in the report is spelt exactly as it
is in the list, and is not the same place: a quarter of its land, and millions of its people, are now in another
country.

So a perfect match can be wrong, and no software comparing names can tell you. Borders change, countries divide and
unite, and sometimes there is no direct map from an older place to a newer one. Nothing in the list is the Sudan of
2007, so say so. Your mapping replaces the one proposed:

=== "Python"

    ```python
    reason = "Includes what became South Sudan in 2011, so it is not the Sudan in the list."
    report.add(
        mappings=[{"subjectLabel": "Sudan", "objectId": "sssom:NoTermFound", "reason": {"comment": reason}}]
    )
    report.review(release="1")
    report.save(path="report.correspondence")
    report.store()
    print(len(report.get.mappings), "mappings")
    for finding in report.diagnose(source_terms=source_terms):
        print(finding.message)
    ```

    ```text
    126 mappings
    Correspondence `world_bank_proposed` maps `Sudan`, in 1 cell to `sssom:NoTermFound`, so each deliberately has no destination term.
    ```

=== "Command line"

    ```bash
    whyqd correspondence add report.correspondence --source-term Sudan --no-term --reason "Includes what became South Sudan in 2011, so it is not the Sudan in the list." --release 1
    whyqd correspondence review report.correspondence --all --release 1
    whyqd correspondence store report.correspondence
    whyqd correspondence diagnose report.correspondence interim.data Country
    ```

    ```text
    Fact: Correspondence `report` maps `Sudan`, in 1 cell to `sssom:NoTermFound`, so each deliberately has no destination term. [whyqd:no-term-found]
    ```

=== "Agent"

    **Ask it** the question that matching can't answer:

    > This report is from 2007. Have any of these countries had their borders change since then, so the name is the same
    > but the place isn't?

    **Tell it** what you've decided:

    > Leave Sudan without a code, and say why. I'm happy with the others.

    **Check** that it asked you before it accepted the proposed mappings. That is your decision, and not the agent's.

`review` accepts the other 104 that were proposed. Until you do that, they are only suggestions. We looked through them
for any other country whose borders had changed as much, and found none.

You may disagree about Sudan. If you're counting countries, it hardly matters. If you're comparing people per square
kilometre, it matters very much. What's important is that the next person can see what we decided, and change it.

## 6. Extend the schema, and the crosswalk

Tutorial 3's schema is a good one, and other people may already be using it. We only need one more field:

=== "Python"

    ```python
    schema_destination = qd.SchemaDefinition(source="report.json")
    schema_destination.fields.add(
        term={
            "name": "country_code",
            "type": "string",
            "description": "The country's ISO 3166 code. Empty if no country in the list is the same.",
            "termList": countries.reference(),
            "termValue": "code",
        }
    )
    schema_destination.save(path="countries.json")
    print([field.name for field in schema_destination.fields.get_all()])
    ```

    ```text
    ['country_name', 'hdi_category', 'indicator_name', 'year', 'publication_year', 'values', 'reference', 'country_code']
    ```

=== "Command line"

    Open `report.json` in a text editor, add `country_code` after the last field, and save it as `countries.json`:

    ```json title="countries.json"
    {
      "formatVersion": "2.0",
      "name": "human_development",
      "title": "UN Human Development Report 2007 - 2008",
      "description": "Human and income poverty in developing countries, by country and indicator.",
      "missingValues": ["..", "<2"],
      "fields": [
        {
          "name": "country_name",
          "type": "string",
          "description": "The country's name, as the report spells it.",
          "constraints": {"required": true}
        },
        {
          "name": "hdi_category",
          "type": "string",
          "description": "The report's category for the country, by its human development index.",
          "constraints": {"required": true}
        },
        {
          "name": "indicator_name",
          "type": "string",
          "description": "What was measured, and its unit.",
          "constraints": {"required": true}
        },
        {
          "name": "year",
          "type": "string",
          "description": "The year or period of the data, if the report states one."
        },
        {
          "name": "publication_year",
          "type": "year",
          "description": "The year the report was published, and not the year of the data.",
          "constraints": {"required": true}
        },
        {
          "name": "values",
          "type": "number",
          "description": "The indicator's value. Empty if there are no data, or if the report has only <2."
        },
        {
          "name": "reference",
          "type": "string",
          "description": "The report's footnotes for the country, across all of its indicators."
        },
        {
          "name": "country_code",
          "type": "string",
          "description": "The country's ISO 3166 code. Empty if no country in the list is the same."
        }
      ]
    }
    ```

    Then reference the list:

    ```bash
    whyqd schema field countries.json country_code --term-list countries.termlist --term-value code
    ```

    ```text
    country_code
      type: string
      description: The country's ISO 3166 code. Empty if no country in the list is the same.
      term list: http://publications.europa.eu/resource/authority/country 20261209-0
      categories: 349
    ```

=== "Agent"

    **Tell it** what to add, and what to leave alone:

    > Add a country_code to the report, with the three-letter code from the list. Keep the original name as well, and save
    > the schema as a new file.

    **Check** that `report.json` hasn't changed.

By default, a field that references a published list contains each term's IRI, as in [Tutorial 7](tutorial7.md).
`termValue` specifies the code instead, as that's what the World Bank's data have.

The crosswalk needs one more action too. [`CATEGORISE`](../actions/categorise.md) assigns all 126, and names none of
them, as they're in the correspondence:

=== "Python"

    ```python
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(schema_source="interim.json", schema_destination="countries.json")
    crosswalk.actions.add_multi(terms=Path("actions.txt").read_text().splitlines())
    crosswalk.actions.add(
        term={
            "script": "CATEGORISE > 'country_code' < 'Country'",
            "correspondence": report.reference(source="report.correspondence"),
        },
        before=1,
    )
    crosswalk.save(path="countries.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=interim.get)
    transform.process()
    transform.save(path="countries.parquet")
    print(transform.data.shape, transform.data["country_code"].null_count(), "without a code")
    ```

    ```text
    (1386, 8) 11 without a code
    ```

=== "Command line"

    ```bash
    whyqd crosswalk new --source interim.json --destination countries.json --output countries.crosswalk
    whyqd crosswalk add countries.crosswalk --file actions.txt
    whyqd crosswalk add countries.crosswalk "CATEGORISE > 'country_code' < 'Country'" --correspondence report.correspondence --before 1
    whyqd transform run countries.crosswalk interim.data --output countries.parquet
    ```

    ```text
    1386 rows, 8 columns.
    Field             Type    Rows filled
    country_name      string  1386
    hdi_category      string  1386
    indicator_name    string  1386
    year              string  882
    publication_year  year    1386
    values            number  1078
    reference         string  561
    country_code      string  1375
    Wrote countries.parquet.
    Wrote countries.transform.
    ```

=== "Agent"

    **Tell it** to use the actions you already have, and add the code.

    **It should report** 1,386 rows, as before, of which 1,375 have a code.

    **Ask it** which 11 don't. They should all be Sudan, once for each indicator.

It goes before the `PIVOT_LONGER`, while each country is still one row. The name stays exactly as the report spelt it,
so anyone can check the code against it.

## 7. Join them

=== "Python"

    ```python
    ours = pl.read_parquet("countries.parquet").unique("country_name")
    theirs = pl.read_parquet("urban.parquet").unique("country_name")
    for column in ("country_name", "country_code"):
        print(column, ours.join(theirs, on=column).height, "of", ours.height)
    validated = qd.TransformDefinition()
    print(
        validated.validate(
            transform="countries.transform",
            data_destination="countries.parquet",
            mimetype_destination="parquet",
        )
    )
    ```

    ```text
    country_name 105 of 126
    country_code 125 of 126
    True
    ```

=== "Command line"

    ```bash
    whyqd transform validate countries.transform
    ```

    ```text
    The source, the actions, and the output `countries.parquet` are those recorded.
    ```

    Then open `countries.parquet` and `urban.parquet` in any data software, and join them by `country_code`. The
    **Python** tab uses [Polars](https://docs.pola.rs/).

=== "Agent"

    **Ask it** to join the two, once by name and once by code, and to tell you how many countries match each time.

    **It should report** 105 by name, and 125 by code.

By name, 105 countries match. The 21 others would have disappeared, without an error, and Egypt and the Democratic
Republic of the Congo are not countries you want to lose by accident. And Sudan would have matched, and been wrong.

By code, 125 match, and we know why the other doesn't.

When you [share your data](../workflow/share.md#share-it), include the term list and the correspondence. They are how
anyone else can see what you decided, and use it for data of their own.

## 8. Translate them

A good published list has more in it than you came for. Here is one term from `countries.rdf`, without its codes:

```xml
<skos:Concept rdf:about="http://publications.europa.eu/resource/authority/country/EGY">
  <skos:prefLabel xml:lang="en">Egypt</skos:prefLabel>
  <skos:prefLabel xml:lang="fr">Égypte</skos:prefLabel>
</skos:Concept>
```

The whole list has labels in more than 30 languages. Map your data to it once, in whatever language they're in, and you
get the translations for free.

**whyqd** doesn't translate your data, but you can read the labels in Python with
[rdflib](https://rdflib.readthedocs.io/), which is installed with `whyqd[rdf]`:

=== "Python"

    ```python
    import rdflib

    graph = rdflib.Graph().parse("countries.rdf")
    prefLabel = rdflib.SKOS.prefLabel
    for code in ("EGY", "KOR", "LBY"):
        labels = graph.objects(rdflib.URIRef(f"{scheme}/{code}"), prefLabel)
        print(code, *[label for label in labels if label.language == "fr"])
    ```

    ```text
    EGY Égypte
    KOR République de Corée
    LBY Libye
    ```

## Extending the tutorial

You now have two correspondences, and more names than when you started. *Viet Nam*, *Swaziland*, and *Korea (Republic
of)* are all in there. Tutorial 3's report has about 50 tables. Propose mappings for another of them from
`report.correspondence`, and see how many you have to do by hand.

Then find a dataset from before 1991, and think about what to do with *Yugoslavia*, *Czechoslovakia*, and the *Soviet
Union*. All three are in the list, and retired. If your data are about the Soviet Union, then that is the right term,
and **whyqd** will only warn you that it's retired. What you can't do is decide that it means Russia.
