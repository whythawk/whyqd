# The whyqd vocabulary

Terms for whyqd's definitions where no standard has one, at `https://w3id.org/whyqd/ns#`, version 2.0. Every other key of a definition uses a standard's term, as the JSON-LD context specifies. This page is generated from whyqd's code, as are the files it links.

## Files

| File | Contains |
|---|---|
| [`vocabulary.ttl`](vocabulary.ttl) | The vocabulary, as Turtle |
| [`vocabulary.jsonld`](vocabulary.jsonld) | The vocabulary, as JSON-LD |
| [`context.jsonld`](../formats/2.0/context.jsonld) | The JSON-LD context a definition in format 2.0 names, mapping each of its keys to a term |
| [`2.0/schema.json`](../formats/2.0/schema.json) | The JSON Schema of a `schema` definition, as format 2.0 saves it |
| [`2.0/crosswalk.json`](../formats/2.0/crosswalk.json) | The JSON Schema of a `crosswalk` definition, as format 2.0 saves it |
| [`2.0/datasource.json`](../formats/2.0/datasource.json) | The JSON Schema of a `datasource` definition, as format 2.0 saves it |
| [`2.0/transform.json`](../formats/2.0/transform.json) | The JSON Schema of a `transform` definition, as format 2.0 saves it |
| [`2.0/termlist.json`](../formats/2.0/termlist.json) | The JSON Schema of a `termlist` definition, as format 2.0 saves it |
| [`2.0/correspondence.json`](../formats/2.0/correspondence.json) | The JSON Schema of a `correspondence` definition, as format 2.0 saves it |
| [`1.x/schema.json`](../formats/1.x/schema.json) | The JSON Schema of a `schema` definition, as format 1.x saves it |
| [`1.x/crosswalk.json`](../formats/1.x/crosswalk.json) | The JSON Schema of a `crosswalk` definition, as format 1.x saves it |
| [`1.x/datasource.json`](../formats/1.x/datasource.json) | The JSON Schema of a `datasource` definition, as format 1.x saves it |
| [`1.x/transform.json`](../formats/1.x/transform.json) | The JSON Schema of a `transform` definition, as format 1.x saves it |

## Terms

| Term | Is | Meaning |
|---|---|---|
| <a id="actions"></a>`whyqd:actions` | Property | List of Actions in script format to be performed on these data, in this order. Will be parsed and validated separately. |
| <a id="attributes"></a>`whyqd:attributes` | Property | Optional open dictionary for reader-specific attributes for Pandas' API. E.g. 'quoting' for the CSV library. |
| <a id="cells"></a>`whyqd:cells` | Property | How a PDF's cells are found: by its ruled lines (`lines`), or by the position of its text (`text`). By default, `lines` if its ruled lines form a table, else `text`. |
| <a id="citation"></a>`whyqd:citation` | Property | A full citation for the definition, or for the data it describes. |
| <a id="columns"></a>`whyqd:columns` | Property | The left edge of each of a PDF table's columns, in points from the page's left, if its cells are found by `text` and the words do not show the columns. |
| <a id="consider"></a>`whyqd:consider` | Property | The terms to consider instead of a retired one, where none replaces it, by IRI or code. |
| <a id="constraints"></a>`whyqd:constraints` | Property | A set of optional constraints to define the field. |
| <a id="content"></a>`whyqd:content` | Property | What was hashed. |
| <a id="correspondence"></a>`whyqd:correspondence` | Property | The versioned correspondence a `CATEGORISE` action references for its mappings. |
| <a id="crosswalk"></a>`whyqd:crosswalk` | Property | A method defining the source schema to destination schema crosswalk to be applied to tabular source data. |
| <a id="currencyMarks"></a>`whyqd:currencyMarks` | Property | The currency marks a number may have, such as `£`, `CHF`, or `¬£`. By default, any mark in Unicode's currency category, or `¬£`, is accepted with a warning. If any is specified, every other is invalid. |
| <a id="data"></a>`whyqd:data` | Property | What the extension ran with apart from its code, such as its model's checksum, as it reports it; absent if it has none. |
| <a id="distribution"></a>`whyqd:distribution` | Property | The installed package that provides it. |
| <a id="doi"></a>`whyqd:doi` | Property | The doi field is used to store the digital object identifier (DOI) of a journal article, conference paper, book chapter or book. It is a non-standard BibTeX field. It's recommended to simply use the DOI, and not a DOI link. |
| <a id="editor"></a>`whyqd:editor` | Property | Name of the person who modified the schema or method. |
| <a id="encodingMethod"></a>`whyqd:encodingMethod` | Property | What settled the encoding. |
| <a id="enum"></a>`whyqd:enum` | Property | The set of unique category terms permitted in this field,  with `name` & (optional) `description`. |
| <a id="extensions"></a>`whyqd:extensions` | Property | The extensions a definition uses, each with the package and versions it accepts. |
| <a id="formatVersion"></a>`whyqd:formatVersion` | Property | The format version a definition is written in; a definition without one is 1.x. |
| <a id="header"></a>`whyqd:header` | Property | Row (0-indexed) to use for the column labels of the parsed DataFrame.  |
| <a id="hidden"></a>`whyqd:hidden` | Property | The publisher hid this sheet of the workbook; it is opened like any other. Absent if visible. |
| <a id="index"></a>`whyqd:index` | Property | Count of rows in source data table. |
| <a id="institution"></a>`whyqd:institution` | Property | The institution that was involved in the publishing, but not necessarily the publisher. |
| <a id="itemType"></a>`whyqd:itemType` | Property | The type of a `list`'s items: `string`, `integer`, `number`, `boolean`, `date`, `datetime`, or `time`; `string` by default. |
| <a id="key"></a>`whyqd:key` | Property | A list of key columns required before merging of multiple data sources into an interim data source. |
| <a id="kind"></a>`whyqd:kind` | Property | Whether it is an action or a type. |
| <a id="list"></a>`whyqd:list` | Datatype | An ordered list of values of one type, its `itemType`; text by default. |
| <a id="month"></a>`whyqd:month` | Property | The month of publication (or, if unpublished, the month of creation). Use three-letter abbreviation. |
| <a id="name"></a>`whyqd:name` | Property | A definition's machine-readable name: trimmed, lower case, its spaces underscores; or an extension's name. |
| <a id="names"></a>`whyqd:names` | Property | If the source data has no header row, explicitly pass a list of column names - in the correct order - to address the data. May not be known until after initial wrangling. |
| <a id="notation"></a>`whyqd:notation` | Property | The system of the terms' codes, by its IRI, such as ISO 3166's; absent if the publisher specifies none. |
| <a id="note"></a>`whyqd:note` | Property | Miscellaneous extra information. |
| <a id="origin"></a>`whyqd:origin` | Property | The publisher's file from which the list was derived. |
| <a id="pages"></a>`whyqd:pages` | Property | The PDF pages that contain the table, counted from 1: `5-7`, or `1,3,5-7`. Absent for every page. |
| <a id="policy"></a>`whyqd:policy` | Property | The policy by which the field's text is coerced to its type. |
| <a id="preserve"></a>`whyqd:preserve` | Property | List of columns where variable type guessing must be prevented and the original data preserved. Critical for foreign key references with weird formats, like integers with leading `0`. |
| <a id="profile"></a>`whyqd:profile` | Property | What the column contains, as read, in counts. |
| <a id="quarter"></a>`whyqd:quarter` | Datatype | Any quarter, as quarter end frequency, formatted as YYYY-MM. |
| <a id="reason"></a>`whyqd:reason` | Property | The reason for the action, covering every mapping in it. |
| <a id="reference"></a>`whyqd:reference` | Property | The versioned source the mapping relies on. |
| <a id="rowsPerRecord"></a>`whyqd:rowsPerRecord` | Property | The fields in each row of one record, header included, if a record spans several rows: `[47, 1]` is 47 fields on the first row and 1 on the next. Absent if a record is one row. |
| <a id="rules"></a>`whyqd:rules` | Property | whyqd's own rules for coercion, beyond `base` and `format`. |
| <a id="script"></a>`whyqd:script` | Property | An action script. |
| <a id="sheet"></a>`whyqd:sheet` | Property | The spreadsheet's sheet, if the file has several. |
| <a id="sheetName"></a>`whyqd:sheetName` | Property | Needed if MimeType is either of XLS or XLSX, and the data consists of multiple sheets. |
| <a id="termList"></a>`whyqd:termList` | Property | The versioned term list from which the field's categories are derived, by the checksum of its copy, taking precedence over `enum`. |
| <a id="termValue"></a>`whyqd:termValue` | Property | What a cell categorised from the field's `termList` contains: the term's `iri`, its `code`, or its `label`; `iri` by default. |
| <a id="terms"></a>`whyqd:terms` | Property | The list's terms, and no others. |
| <a id="unique"></a>`whyqd:unique` | Property | When `true`, each value defined by the field `MUST` be unique. |
| <a id="url"></a>`whyqd:url` | Property | The URL field is used to store the URL of a web page or FTP download. It is a non-standard BibTeX field. |
| <a id="usdate"></a>`whyqd:usdate` | Datatype | A 1.x type, coerced as a `date` whose patterns have the month first, with any separator. |
| <a id="variantOf"></a>`whyqd:variantOf` | Property | The published list of which a private one is a variant. |
| <a id="version"></a>`whyqd:version` | Property | A definition's edit history, each entry a log of who saved it, what changed, and when. |
| <a id="versionRange"></a>`whyqd:versionRange` | Property | The versions of that package the definition accepts. |
| <a id="whyqd"></a>`whyqd:whyqd` | Property | The version of whyqd that ran it. |
| <a id="zeroAsTrue"></a>`whyqd:zeroAsTrue` | Property | Whether a zero counts as present where `CATEGORISE` assigns `True` to any value of a number or integer field. By default, a zero is absent. A blank is always absent. |
| <a id="marks"></a>`whyqd:marks` | Property | Other marks a number may have, such as `#`, which have no meaning and are ignored. |
| <a id="negative"></a>`whyqd:negative` | Property | Forms of a negative number other than a leading `-`, with `x` for the number: `(x)`, `x-`, or `x CR`. By default, `(x)` and `x-` are accepted with a warning. If any is specified, every other is invalid, and never coerced to a positive number. |
| <a id="percent"></a>`whyqd:percent` | Property | The percent mark, such as `٪`. `5%` is coerced to 0.05, with a warning if no mark is specified. |
| <a id="perMille"></a>`whyqd:perMille` | Property | The per mille mark, such as `‰`. `5‰` is coerced to 0.005. |
| <a id="exponent"></a>`whyqd:exponent` | Property | Whether a number may have an exponent, such as `1E3`. By default, it is accepted with a warning. If `false`, it is invalid, so that a reference such as `12E4` is not coerced to a number. |
| <a id="nonFinite"></a>`whyqd:nonFinite` | Property | Whether `NaN`, `INF`, and `-INF` are coerced to numbers. |
| <a id="alternateFormats"></a>`whyqd:alternateFormats` | Property | Further date patterns or boolean pairs, if no cell could match two: `yyyy-MM-dd` beside `dd/MM/yyyy`, or `Yes\|No` beside `Y\|N`. |
| <a id="yearStart"></a>`whyqd:yearStart` | Property | The first of the 100 years a `yy` pattern may mean: with `1950`, `49` is 2049 and `50` is 1950. |
| <a id="language"></a>`whyqd:language` | Property | The language of month and weekday names, by its tag, such as `de`. Any spelling and any case are accepted. |
| <a id="monthNames"></a>`whyqd:monthNames` | Property | Twelve entries from January, each a name or a list of names, accepted as well as any of `language`'s. |
| <a id="dayPeriods"></a>`whyqd:dayPeriods` | Property | Two entries, morning first, each a name or a list, accepted as well as `AM`, `PM`, and `language`'s. |
| <a id="zone"></a>`whyqd:zone` | Property | The IANA time zone of a datetime that has no offset, such as `Europe/London`. |
| <a id="serial"></a>`whyqd:serial` | Property | Coerce a bare number to a date, as a serial number in Excel's `excel-1900` or `excel-1904` system, or as `unix` seconds, as well as any patterns: `45295` is 2024-01-04 under `excel-1900`. By default, a bare number is coerced by `excel-1900`, with a warning. |
| <a id="cellFormats"></a>`whyqd:cellFormats` | Property | For a date, time, or period field, the pattern by which a workbook's stored date cells (`d`) are coerced, if it differs from their text's: `{'d': 'yyyy-dd-MM'}` for a column of date cells whose day and month Excel swapped. |

## Actions

| Action | Name | What it does |
|---|---|---|
| <a id="CALCULATE"></a>`whyqd:CALCULATE` | Calculate | Add and subtract the values of source fields, each coerced to a number, to produce a destination field; empty where every source field is. |
| <a id="CATEGORISE"></a>`whyqd:CATEGORISE` | Categorise | Assign terms of a source field to one term of a destination field; for a list field, each action adds one item to the list. |
| <a id="COLLATE"></a>`whyqd:COLLATE` | Collate | Collate source fields, in order, into a list in a destination field, with a missing value as an empty item. |
| <a id="DEBLANK"></a>`whyqd:DEBLANK` | De-blank | Remove every blank row from a table. |
| <a id="DEDUPE"></a>`whyqd:DEDUPE` | Deduplicate | Remove every duplicate row from a table, preserving the first of each. |
| <a id="DELETE_ROWS"></a>`whyqd:DELETE_ROWS` | Delete rows | Delete rows by their row indexes, in any order. |
| <a id="NEW"></a>`whyqd:NEW` | New | Create a destination field with the same value in every row. |
| <a id="PIVOT_CATEGORIES"></a>`whyqd:PIVOT_CATEGORIES` | Pivot categories | Pivot the rows of a field that contain category headings into a destination field, assigning each heading to the rows beneath it. |
| <a id="PIVOT_LONGER"></a>`whyqd:PIVOT_LONGER` | Pivot longer | Pivot source fields into rows, from wide to long: their names into one destination field, their values into another. |
| <a id="RENAME"></a>`whyqd:RENAME` | Rename | Rename a source field as a destination field, with its values unchanged. |
| <a id="SELECT"></a>`whyqd:SELECT` | Select | Select the value for a destination field from the last of a list of source fields that has one. |
| <a id="SELECT_NEWEST"></a>`whyqd:SELECT_NEWEST` | Select by newest | Select the value with the newest date for a destination field, from pairs of source fields, each a value and its date. |
| <a id="SELECT_OLDEST"></a>`whyqd:SELECT_OLDEST` | Select by oldest | Select the value with the oldest date for a destination field, from pairs of source fields, each a value and its date. |
| <a id="SEPARATE"></a>`whyqd:SEPARATE` | Separate strings | Separate the text of one source field at a separator, with one part in each destination field. |
| <a id="UNITE"></a>`whyqd:UNITE` | Unite | Join the text of source fields into one destination field, with a separator. |
