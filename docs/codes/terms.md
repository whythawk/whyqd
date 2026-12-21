# Term lists and correspondences

Found as a term list is imported or referenced, as a correspondence maps terms or columns, and as a transform checks terms.

## `references-unrecorded`

`TransformDefinition.validate`, before the source is checked: the term lists the transform records are not those its crosswalk cites, which only an edit of the record makes; run the transform again, and save it.

## `value-unlisted`

Warning, a fault under `strict`: a destination field with categories holds values, or a list's items, that are none of them, with their count and the first row, never the value; assign the field's terms with `CATEGORISE`, or correct the action that copied the values.

## `term-unlisted`

Warning, an error under `strict`, and always an error where an action references a correspondence for the field: a source field has terms that its schema does not list, each named, with their cells; derive the field's categories again, and update the crosswalk's source schema (`CRUDAction.unlisted_findings`, from a run and from `CrosswalkDefinition.diagnose` with a data source).

## `term-deprecated`

Warning, a fault under `strict`: a step assigns a term its field's list has retired, with the list, its release, and the replacements or terms to consider; assign the replacement, or cite the version meant (`TransformDefinition.warn_retired`). `CrosswalkDefinition.diagnose` finds the same before a run, for a step or a default, in the version cited or the one `moving_to` gives, its one replacement proposed (`terms_named`); and `TermListDefinition.changes` reports a term retired between versions as a fact.

## `correspondence-not-categorise`

A step that is not `CATEGORISE` cites a correspondence; remove it.

## `term-list-unpinned`

A field cites a term list without the checksum of the copy it relies on; cite it with its checksum.

## `term-value-no-list`

A field sets `termValue` with no `termList` whose terms it would write; remove it, or cite a list.

## `term-list-unidentified`

Terms without an IRI where their list has one, or without an IRI or a code in a private list, each named; give each one.

## `term-unlabelled`

A live term with no label; give it one. A retired term may have none, a forwarding address to its replacement. Met on import where a list has no label in the language asked for, which is never guessed.

## `term-list-repeated`

Terms named more than once in a list, by IRI or code, each named; remove the repeats.

## `correspondence-unpinned`

An action references a correspondence without its checksum, or the correspondence references its term list without one, as a file written by hand does; add the checksum, or start the file by `correspondence new`.

## `correspondence-unidentified`

Mappings, by place from 0, without exactly one subject and one object; name each side once, by a label, an IRI, or a code.

## `correspondence-unlisted`

The `field` named is not a destination field citing a term list, so its mappings would name no list's terms; name one that does.

## `term-unmapped`

A source's labels no mapping of the correspondence names, listed, with the cells holding them where counted. As a fault, the step and source field named, read from the source before any step: a run halts on it, as `process`, `preview`, and a transform's `validate` each refuse a crosswalk `diagnose` faults. One action: map each, as `CrosswalkDefinition.unmapped` lists them, as data; the page says the rest: a new release of the correspondence, the step cited again.

## `correspondence-and-terms`

A step citing a correspondence also writes a term or source terms, which the correspondence holds; write it as `CATEGORISE > 'destination' < 'source'`.

## `correspondence-mismatched`

A cited correspondence maps onto another list than the one the destination field cites, or maps none of the source field's labels; cite one mapping that field's labels onto that list.

## `correspondence-several`

A cited correspondence maps labels of the source field each to several terms, listed, for a destination field of one value, which no run can apply; keep one term for each, or make the field a list. A list field takes each term in its own item.

## `no-term-found`

Labels the correspondence maps only to `sssom:NoTermFound`, unmapped on purpose, listed with their cells.

## `term-several`

Labels each mapped to several objects, which only a list field can take, listed with their cells; keep one mapping for each, unless the field is a list.

## `term-unmatched`

A source's labels, or column names, matching no subject of the correspondence given at any level tried, so none is proposed, listed with their cells; map each by hand.

## `term-mixed`

Labels matching, at the first level that matches, subjects mapped to different objects, so the evidence is mixed and none is proposed, listed with their cells; map each by hand.

## `correspondence-left-out`

A step derive maps nothing from, by its place, and why: it reads several columns together; it assigns a term where a column has a value and no field was named, with the field to derive with to keep its term; or it assigns one where a column has no value, which a correspondence cannot record.

## `correspondence-schema`

The correspondence's object does not name the crosswalk's destination schema, by its IRI or its name, both named; specify a column correspondence for that schema.

## `mapping-unreviewed`

Mappings of a column correspondence still justified by `semapv:LexicalMatching`, counted and their columns listed, so no action is derived from them; review each and change its justification.

## `mapping-several`

A column mapped to several fields, or several columns to one field, each named, so no action is derived for them; keep one mapping.

## `mapping-categorised`

A column mapped to a field with categories or a term list, so no `RENAME` is derived; assign its terms with `CATEGORISE`.

## `column-term`

A source field no action reads is named for a term the correspondence maps, its term and the candidate destination fields named, "Choose one." where several; and, where so, that the column correspondence also maps it to a field, that its type is text, and that its categories are not yet `True` and `False`. With one candidate, `propose` gives the `CATEGORISE` as setting `action`.

## `mapping-not-proposed`

A source term named for review has no proposed mapping, each listed; `correspondence show` lists the mappings.

## `mapping-in-use`

An action, by its place, already reads the mapping's column or writes its field, so no action is derived for it.

## `categories-from-list`

The field takes its categories from a term list, so none are set on it; cite another list, or remove its `termList`.

## `field-no-categories`

The field has no categories, so neither it nor a category action can read its terms; set them in its schema. At the command line `Terminal.ADVICE` adds the two commands that do, as it adds the options to `rows-numbering`.

## `term-boolean`

A step names a boolean field's term in quotes; its terms are `True` and `False`, written without, each shown as the step writes it.

## `reference-source`

A private one, with no IRI, cited with no `source`, the message naming its kind; give the path where it is kept.

## `reference-folder`

No folder named to hold a copy, its kind named; give a `directory`, or set `WHYQD_STORE`. `term-list-folder` until the same commit, never released.

## `reference-missing`

A cited term list or correspondence neither given nor held, with its source and version; give it, hold it, or ask for it to be fetched. At the command line `Terminal.ADVICE` adds the options and commands that do so. `term-list-missing` until the same commit, never released.

## `rdf-extra`

Importing a term list needs `whyqd[rdf]`.

## `term-list-format`

A file whose media type, or ending, is not one a term list is imported from, each named; name its media type.

## `term-list-unreadable`

A file rdflib cannot read in its format, with rdflib's reason; check the format, or name the media type.

## `reference-kind`

A file given as cited is neither a term list nor a correspondence, by its ending; give one saved so.

## `term-list-scheme`

A file stating no ontology or concept scheme, or several, each named; name the one by `iri`.

## `term-list-codes`

Terms with codes in several systems, the commonest listed first; specify one by `notation`. Also a system the file does not have, and a system that gives one term several codes, the terms listed.

## `term-list-version`

A file stating no version where none is declared, or another than the one declared; declare its `release`, or none.

## `term-list-root`

Roots the file does not name, each named; name roots among its classes or concepts.

## `reference-changed`

A term list or correspondence given, held, or fetched whose checksum differs from the citation's, with where it was found; find the copy cited, or cite this one.

## `default-unknown`

A field citing a list defaults to a term the list lacks, by label, code, or IRI; name one of its terms.

## `term-value-missing`

A field writes each term's code, and a term a step assigns, or its default, has none in the list; set its `termValue` to `iri` or `label`. Only a term written is checked, so a list with a code-less retired term no step assigns still serves `code`.

## `term-removed`

A step or a default names a term the version moved to does not hold; name another of its terms, or keep the version cited.

## `term-relabelled`

A step or a default names a term by a label the version moved to changes, its IRI or code proposed; name it by that. A step naming it by IRI or code is not touched.

## `term-added`

A term the later version holds and the earlier does not.

## `term-list-unmatched`

`moving_to` gives a list under a `source` no field cites, or a list whose IRI is another's; give it under the `source` its fields cite.
