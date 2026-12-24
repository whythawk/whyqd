---
title: Defining and saving
summary: The codes whyqd reports as a definition is created, read, saved, or changed, and as it specifies an extension.
authors:
  - Gavin Chait
tags: codes, errors, warnings, definitions, schema, fields, citation, format, extensions
---
# Defining and saving

A definition is a saved schema, data source, crosswalk, transform, term list, or correspondence. These codes are
reported as one is created from what you wrote, as it is read from its file or saved, as its fields or actions are
changed, and as it specifies an extension. Each is checked as it is created, so a definition with an error is never
saved.

## A definition's file

### `definition-source`

What was given is not a definition **whyqd** can read: not a saved definition's path, a dictionary, or a model. Or,
for `whyqd cite`, the file is no kind of definition. Specify a saved definition.

### `definition-not-json`

The file is not JSON, so it is not a definition; the message reports where it fails. This is most often a source file,
or an output, given where its definition was meant: `reliefs.csv` where `reliefs.data` was. Specify the saved
definition.

### `definition-other-kind`

The file is a definition of another kind, such as a data source where a schema was wanted. The message names both.
Each command saves one kind: `whyqd source derive` a data source, `whyqd schema derive` a source schema from that
data source, `whyqd crosswalk new` a crosswalk between two schemas, and `whyqd transform run` a transform.

### `key-unknown`

A warning. The definition has a key that **whyqd** does not know, and ignores, so what you wrote there has no effect.
The message says where the key is. Look for one of these:

- **It is misspelt**, such as `constraint` for `constraints`. A field that you meant to be required is not. If a key of
  that part of the definition is spelt almost the same, the message names it.
- **It is in the wrong place.** `required` belongs in a field's `constraints`, and `format` in its `policy`. If the
  key belongs one level further in, the message says where.
- **It is from a newer version of whyqd**, or from another tool. Install the newer version, or remove the key.

Correct the file, and not only the definition you imported from it: a definition that **whyqd** saves again does not
have the key. Inside a `policy`, an unknown key is an error.

### `definition-kind`

A kind of definition was named that does not exist, such as for a JSON Schema. The message lists the six.

### `definition-empty`

The definition has nothing in it yet, so there is nothing to read, save, or validate. Set or derive it first.

### `output-exists`

A command would save a file where one already exists. Specify another `--output`, or add `--replace` to overwrite it.

## The definition's format

### `format-version`

The definition's format is one this version of **whyqd** does not know: it was saved by a newer one. Install the newer
version.

### `context-foreign`

The definition names a JSON-LD context other than **whyqd**'s for its format. Another reader would then take its keys
to mean something other than **whyqd** does. Remove `@context`, or name **whyqd**'s.

### `format-1x-unsupported`

A definition is to be saved in format 1.x, but it contains something 1.x cannot contain: something new in 2.0, such as a
time of day, a list of typed items, a category's title, or a field's currency; or a whole kind 1.x never had, a term
list or a correspondence. Save it in format 2.0. 1.x reads only what it had.

## Fields and schemas

### `field-repeated`

The schema has fields of the same name more than once. Rename or remove the duplicates.

### `category-repeated`

The field's categories contain a term more than once. Remove the duplicates. `Retail` and `retail` are two terms, so
this is a repetition exactly as written. If they are from a term list, two of the terms it still uses have the same
label. A retired term does not cause this, as **whyqd** names it by its IRI, or its code, if another term has its label.

### `type-unknown`

The field's type is one **whyqd** does not have. `array`, which 1.x named, is now `list`, with an `itemType` for its
items. Specify one of the types `whyqd schema field --help` lists, or an extension's.

### `type-undeclared`

The schema has fields of an extension's type, which the schema does not specify. Specify each in its `extensions`,
by `whyqd schema set --extension`. [Extending whyqd](../strategies/extend.md#use-it).

### `item-type-not-list`

The field has an `itemType`, but is not a `list`, so it has no items to describe. Remove it, or make the field a
`list`.

### `item-type`

A list's `itemType` is a type a list cannot contain, such as another list. The message lists those it can.

### `usdate-deprecated`

A warning. The field is `usdate`, which is only for definitions from 1.x. Specify `date`, with a month-first policy,
such as `MM/dd/yyyy`: [Reading a cell as a type](types.md).

### `currency-unknown`

The field's currency is not an ISO 4217 code. Write one such as `GBP` or `EUR`.

### `currency-type`

The field has a currency, but is not a type with amounts. Remove it, or make the field a `number`, an `integer`, or a
`list` of either.

### `constraint-bounds`

A field's minimum is above its maximum, or its shortest length above its longest. Change one.

### `columns-unknown`

A data source names columns, in a setting, that are not among its columns. Correct the setting.

## Identifiers and citations

### `iri-not-absolute`

An identifier is not an absolute IRI, such as `https://…`, so it would be interpreted as a path. A code of your own, such as
`SO:0000147`, is written in the key the message names, not as an IRI.

### `language-tag`

A text given in several languages names none. Specify at least one, such as `en`.

### `citation-month`

The citation's month is not one of BibTeX's three-letter months. Write it as one, `jan` to `dec`.

### `citation-year`

The citation's year is not four digits. Write it in full, such as `2024`.

### `citation-none`

The definition has no citation yet, so there is none to show. Set it first, by `whyqd cite`, or `set_citation`.
[Cite the source, and your work](../workflow/share.md#cite-the-source-and-your-work).

## Changing a definition

### `term-repeated`

A field of that name already exists in the schema. Update it, or name the new one differently.

### `term-missing`

There is no such field, or no such action, to update or read. Add it first, or correct the name.

### `order-mismatch`

The order specified for the fields or the actions leaves one out, repeats one, or has one that is not there. Nothing has
changed. Specify each one once.

## Extensions

An extension provides an action or a type that **whyqd** does not, from a package installed beside it, and a
definition specifies each that it uses: [Extending whyqd](../strategies/extend.md).

### `extension-missing`

The package that provides an extension the definition specifies is not installed. Install it. The command line exits with 3, as for an
extra not installed.

### `extension-not-provided`

No installed package provides the action or type, or not the one specified. Install the package that does, or correct
the extension's `distribution`. The command line exits with 3.

### `extension-version`

The installed version of the package is outside the range the definition specifies. Install a version inside it.

### `extension-ambiguous`

Several installed packages provide the same action or type. The message lists them. Specify the one to use, as
`distribution`.

### `extension-repeated`

The definition specifies an extension more than once. Specify it once.

### `extension-specifier`

An extension's `version` is not a version specifier. Write one such as `>=1.2.3,<2`.

### `extension-prefix`

An extension's name does not begin with `ext_`, which sets an extension apart from **whyqd**'s own actions and types.
Name it so, in its package too.

### `extension-interface`

For the extension's author: the extension's class does not subclass the base **whyqd** requires, one of its three
action bases, or `BaseExtensionType` for a type. Its package must.

### `extension-name`

For the extension's author: the action names itself otherwise than its entry point does. Its package must name it
as its entry point does.
