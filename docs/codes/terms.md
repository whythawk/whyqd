---
title: Term lists and correspondences
summary: The codes whyqd reports as a term list is imported and referenced, as a correspondence maps terms or columns, and as a transform checks the terms it assigns.
authors:
  - Gavin Chait
tags: codes, errors, warnings, facts, term list, correspondence, reference, terms
---
# Term lists and correspondences

A **term list** is a published list of terms at one version, such as an ontology's, which a destination field
references for its categories. A **correspondence** maps source terms, or column names, onto a term list or a schema.
These codes are reported as a term list is imported, as a definition references one, as a correspondence is prepared
and used, and as a transform checks the terms it assigns. How each is prepared: [Define the
terms](../workflow/destination-schema.md#define-the-terms), and [Prepare a correspondence](../workflow/correspondence.md).

## Referencing a term list or a correspondence

A definition references a term list or a correspondence by its version and its checksum, and does not contain it.
Every definition that references one needs a copy each time it is read.

### `reference-missing`

A definition references a term list or a correspondence, and no copy of it was specified, stored, or fetched. **This
surprises everyone once**: a schema that was read yesterday is an error today, as yesterday the list was specified,
or the work was on another computer.

A definition does not contain the list it references, as the list is published on its own, at its own versions, and
is often far larger than the definition. The reference records which version was used, and its checksum identifies which
copy: a reference, not a copy, is what lets anyone confirm that the same terms were meant.

Do one of these:

| | Python | Command line |
|---|---|---|
| **Store a copy once**, in the folder the environment variable `WHYQD_STORE` specifies, where every command looks | `termlist.store()`, or `correspondence.store()` | `whyqd termlist store FILE`, or `whyqd correspondence store FILE` |
| Specify the saved file each time | `term_lists=[...]`, or `correspondences=[...]` | `--reference FILE` |
| Fetch it from its IRI, if it is published | `fetch=True` | `--fetch` |

Storing it is the usual choice: [Store the term list](../workflow/destination-schema.md#store-the-term-list), and
[Installation](../installation.md) for `WHYQD_STORE`. If you send a definition to someone, send the lists it
references too.

### `reference-changed`

A copy of the term list or correspondence was found, specified, or fetched, but its checksum differs from the one
referenced: it is another copy, perhaps edited, or another version under the same name. The message reports where it
was found. Find the copy referenced, or, if this one is meant, reference it instead.

### `reference-source`

A private term list or correspondence, with no IRI, has no `source`, the path to its file, so a reference cannot
locate it. Specify its `source`.

### `reference-folder`

A term list or correspondence is to be stored, and no folder is specified. Specify one, as `directory`, or set
`WHYQD_STORE`.

### `reference-kind`

A file given as a reference, by `--reference`, is neither a term list nor a correspondence, judged by the ending of
its name. The message lists the endings. Specify the saved file.

### `term-list-unpinned`

A field references a term list without its checksum, so it is not clear which copy is meant. Add the checksum to the
reference, as referencing the saved list adds it for you.

### `correspondence-unpinned`

A correspondence references its term list without its checksum, so it is not clear which terms it maps to. Add the
checksum to its `object`.

### `references-unrecorded`

The transform records term lists other than those its crosswalk references, so the transform has been edited by hand.
Run it again, and save it. The command line exits with 4, as for every record that is not what was saved.

## Importing a term list

A term list is derived from a published file, such as an ontology in OWL or a SKOS concept scheme: `derive_model` in
Python, or `whyqd termlist derive`.

### `rdf-extra`

Deriving a term list needs a package that **whyqd** installs only with its `rdf` extra: `pip install whyqd[rdf]`.

### `term-list-format`

**whyqd** cannot tell the file's format from its media type or the ending of its name. Specify its media type, such
as `text/turtle` (`--media-type`); the message lists those it reads.

### `term-list-unreadable`

The file is not valid in the format named, with the parser's reason. Check its format, or specify its media type.

### `term-list-scheme`

The file contains several ontologies or concept schemes, so which to derive is not clear. The message lists them.
Specify one by its IRI (`--iri`).

### `term-list-codes`

The terms have codes in several systems, such as ISO 3166's `TUR` and the UN's `792` for one country. The message
lists the systems. Specify the one to use, as `notation` (`--notation ISO_3166_1_ALPHA_3`); whyqd does not choose
one.

### `term-list-version`

The file states one version, and another was specified. Specify none, or the one the file states (`--release`).

### `term-list-root`

The roots specified, to derive a branch of the list, are not classes or concepts in the file. Specify roots among
them (`--root`).

### `term-list-unidentified`

Terms in the list have no IRI or no code, whichever the list identifies its terms by. Add one to each.

### `term-unlabelled`

A term has no term label and is not retired, so nobody can identify it. Add a term label.

### `term-list-repeated`

The list contains terms more than once. Remove the duplicates.

## A field's terms

### `field-no-categories`

The field has no categories, so it has no terms to assign or to map. Specify them in its schema first: derive a source
field's categories from its data, `whyqd schema field SCHEMA FIELD --categories-from DATA`, then update the
crosswalk's copy of the schema, `whyqd crosswalk set CROSSWALK --source SCHEMA`.

### `categories-from-list`

The field takes its categories from a term list, so none can be set on it. Reference another term list, or remove its
`termList`.

### `terms-form`

The `terms` passed to `set_categories` or `source_terms` are not a Polars dataframe, one of its columns, or a list. Pass
the dataframe that `get_data()` returns, or convert a pandas dataframe with `polars.from_pandas`.

### `term-value-no-list`

The field has a `termValue`, which specifies whether its terms are written by term label, code, or IRI, but no term list for
those terms to come from. Remove it, or reference a term list.

### `term-value-missing`

The field writes each term's code, but a term in its list has none. Set its `termValue` to `iri` or `label`.

### `default-unknown`

The field's default is not a term of its term list. Use one of its terms, by term label, code, or IRI.

### `term-boolean`

The field is a boolean, whose terms are `True` and `False`, written without quotes: `'field'::True`.

### `field-not-boolean`

An action assigns `True` or `False` to a field of another type, which has no categories. Change the field's type to
`boolean` in the destination schema. If the field is for text, specify its categories, and assign one of those.

### `term-list-unmatched`

A term list given to move a crosswalk's references to (`moving_to`) is not referenced by any field under that
`source`. Specify it under the `source` its fields reference.

## A new version of a term list

`whyqd termlist changes` compares two versions of a list, and reports each change as a fact.

### `term-deprecated`

The publisher has retired a term, which the version referenced still contains. A transform warns of it where an
action assigns it: assign the term that replaces it, or reference the version you mean.

### `term-removed`

The later version does not contain the term. Where an action assigns it, use another of its terms, or continue to
reference the earlier version.

### `term-relabelled`

The term has a different term label in the later version. Where an action names it by term label, name it by its IRI or code,
which do not change.

### `term-added`

The earlier version does not contain the term. A source term that had no destination term may now have one.

## Mapping terms with a correspondence

A term correspondence maps the terms of a source field onto a term list, and a `CATEGORISE` that references it assigns
them: `CATEGORISE > 'destination' < 'source'`.

### `term-unmapped`

A warning. The correspondence does not map source terms that the field contains. The message lists them. Map each,
and a term that has no destination term to `sssom:NoTermFound`, so that it is mapped to nothing on purpose.
[Find what is unmapped](../workflow/correspondence.md#find-what-is-unmapped).

### `no-term-found`

A fact. The correspondence maps these source terms to `sssom:NoTermFound`: someone decided that each has no
destination term, so its rows have none.

### `term-several`

A warning. The correspondence maps a source term to several destination terms, which only a list field can contain,
each in its own item. Remove all but one mapping for each, unless the field is a list.

### `correspondence-several`

As `term-several`, for a field that contains one value: a `CATEGORISE` references a correspondence that maps a source
term to several destination terms. Remove all but one mapping for each, or specify the field as a list.

### `term-unmatched`

A fact from proposing mappings: the source term matches no subject of the correspondence, by its spelling, its case,
or its punctuation, so no mapping is proposed. Map it yourself.

### `term-mixed`

A warning from proposing mappings: the subjects the source term matches most closely are mapped to different terms, so
no mapping is proposed. Choose which is meant.

### `mapping-not-proposed`

A source term named for review has no proposed mapping. `whyqd correspondence show` lists the mappings.

### `correspondence-unidentified`

Mappings, by their place from 0, do not have exactly one subject and one object. Specify each once, by a term label,
an IRI, or a code.

### `correspondence-unlisted`

The destination field named does not reference a term list, so it has no destination terms to map. Specify a field
that does.

### `correspondence-mismatched`

A `CATEGORISE` references a correspondence that maps to a different term list from the one its destination field
references. Reference a correspondence for that term list.

### `correspondence-not-categorise`

An action other than `CATEGORISE` references a correspondence, which only `CATEGORISE` can use. Remove its
`correspondence`.

### `correspondence-and-terms`

A `CATEGORISE` contains terms as well as a reference to a correspondence, which already maps them. Write it as
`CATEGORISE > 'destination' < 'source'`.

### `correspondence-left-out`

A fact from deriving a correspondence from a crosswalk: an action maps nothing the correspondence can contain, such as
one that assigns by whether a column has a value without a destination field named, so it is left out. The message
reports why, and what to do where there is something.

## Deriving actions from a column correspondence

A column correspondence maps a source's column names onto a destination schema's fields, and a crosswalk's `RENAME`
actions are derived from it, by `derive` or `whyqd crosswalk derive`. Each of these but the first is a fact: no
action is derived for the mapping, and whyqd never guesses one. [Reusing
crosswalks](../strategies/reuse.md#when-you-have-not-saved-a-correspondence).

### `correspondence-schema`

The correspondence maps to another schema, not to this crosswalk's destination schema. Specify a column
correspondence for the destination schema.

### `mapping-unreviewed`

A mapping was proposed by matching text, and you have not reviewed it. Check it, and accept it, by `review` or
`whyqd correspondence review`, if it is right. If it is wrong, replace it, by `add` or `whyqd correspondence add`.

### `mapping-several`

A column is mapped to several fields, or several columns to one field. Keep one mapping.

### `mapping-categorised`

The column maps to a field with categories or a term list, whose terms `CATEGORISE` assigns, so no `RENAME` is
derived. Write its `CATEGORISE`.

### `mapping-in-use`

An action already reads the column, or writes the field, so no action is derived for the mapping.

### `column-term`

A column's name is a term that the term correspondence maps, such as a column `SSB` for small business relief, and no
action reads it. The message names the term, and the destination fields that could take it: whyqd does not choose
one. With one candidate, `diagnose` proposes the `CATEGORISE`; with several, choose. Specify the column's type first,
if it is text. [A column named for a term](../strategies/reuse.md#a-column-named-for-a-term).

## Terms in the data

### `term-unlisted`

A source field that `CATEGORISE` reads contains terms its schema does not list, so no action can assign them. A
warning, but an error in `strict` mode and wherever the action references a correspondence. Derive the field's
categories again, and update the crosswalk's copy of the source schema; then assign each new term, or map it.

### `value-unlisted`

A warning at a transform: a destination field contains values that are none of its categories, copied there from
the source by an action that does not assign terms, such as `RENAME`. Assign its terms with `CATEGORISE`, or correct
the action that copied them.
