# Defining and saving

Found as a definition is built, read, saved, or changed: a schema's fields, citations, the file, its format, and extensions.

## `output-exists`

A command's output is already there; name another, or add `--replace`.

## `citation-month`

The month is not one of BibTeX's three-letter months; write it as one.

## `citation-year`

The year is not four digits; write it in full.

## `constraint-bounds`

A maximum, or a maximum length, is below its minimum; change one.

## `category-repeated`

Categories named more than once, each named; remove the repeats.

## `field-repeated`

The schema names fields more than once, each named; rename or remove the repeats.

## `type-undeclared`

Fields typed by an extension the schema does not declare, each named; declare each in `extensions`.

## `type-unknown`

A field's type is neither whyqd's nor an extension's (`ext_…`); use one of whyqd's. For `array`, which whyqd keeps for a JSON array not yet read, declare a `list` with its `itemType`.

## `item-type-not-list`

A field that is not a `list` declares `itemType`; remove it, or make the field a `list`.

## `item-type`

A list's `itemType` is not one Table Schema allows a list's items; use one of the seven.

## `columns-unknown`

`preserve` or `key` names columns the data source does not have; correct it.

## `extension-specifier`

An extension's `version` is not a version specifier; correct it.

## `extension-prefix`

An extension's name does not begin `ext_`, in any case; name it so, in its package too.

## `usdate-deprecated`

A warning, a `FutureWarning`: a current definition declares `usdate`, kept for 1.x; declare `date` with a month-first `policy`.

## `currency-unknown`

A field states a currency that is not an ISO 4217 code in whyqd's list (`whyqd/config/currencies.json`); write one such as `GBP`.

## `currency-type`

A field that is neither a `number`, an `integer`, nor a `list` of either states a currency; remove it, or change the field's type.

## `iri-not-absolute`

A mapping's `subjectId` or `objectId` is not an absolute IRI (a scheme then `//`, or a URN), so a reader of linked data would take it for a path, the `…Code` key to use named; or a schema's `iri` is not one, or holds a `#`, which a field's IRI adds; write a private code as the code key, or the schema's IRI as one such as `https://example.org/schemas/rates`.

## `language-tag`

A text in several languages has a key that is not a well-formed language tag by RFC 5646, or has no entry; write a tag such as `en` or `de-CH`.

## `definition-source`

A definition cannot be built from what was given, or a file is no kind of definition; give a saved definition's path, a dictionary, or the model.

## `definition-not-json`

The file is not JSON, with where it fails, or is not text at all, as a source or an output given in a definition's place; open the saved definition.

## `definition-other-kind`

A saved file is a definition of another kind, such as a data source where a schema is wanted, with both kinds named; specify a saved one of the kind wanted. The command line adds which command saves each kind.

## `definition-kind`

Not a kind of definition; name one of the five.

## `format-version`

A format version this whyqd does not know; a newer one needs a newer whyqd.

## `context-foreign`

A definition names a JSON-LD context other than whyqd's for its format (a 1.x definition names none), which could change what a key means to another reader; remove `@context`, or name whyqd's.

## `format-1x-unsupported`

A part 1.x cannot hold: something new in 2.0, no `table-1x` checksum, a time of day, a list of typed items, a length bound it cannot express, a text in several languages, a category's `title`, or a field's `currency`; or a whole kind 1.x never had, a term list or a correspondence, to save or to have a JSON Schema for; save in, or name, format 2.0.

## `extension-not-provided`

No installed package, or not the one declared, provides the action or type; install it, or correct `distribution`.

## `extension-ambiguous`

Several installed packages provide it; name one as `distribution`.

## `extension-repeated`

An extension declared more than once; declare it once.

## `extension-missing`

The declared package is not installed; install it.

## `extension-version`

The installed version is outside the declared range; install one inside it.

## `extension-interface`

An extension action subclasses none of whyqd's three action bases, or an extension type does not subclass `BaseExtensionType`; its package must.

## `extension-name`

An extension action names itself otherwise than its entry point; its package must give it that name.

## `definition-empty`

The definition is empty; set or derive it first.

## `citation-none`

No citation yet; give it one first.

## `term-repeated`

A field of that name is already there; update it, or name this one differently.

## `term-missing`

No such field or step to update or read; add it, or correct the name.
