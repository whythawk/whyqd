# The whyqd vocabulary

Terms for whyqd's definitions where no standard has one, at `https://w3id.org/whyqd/ns#`, version 2.0. Every other key of a definition takes a standard's term, as the JSON-LD context says. This page is generated from whyqd's code, as are the files it links.

## Files

| File | Holds |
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
| <a id="cells"></a>`whyqd:cells` | Property | How a PDF's cells are found: by its ruling (`lines`), or by where its text sits (`text`). Read from the file where undeclared: `lines` where its ruling gives a table, else `text`. |
| <a id="citation"></a>`whyqd:citation` | Property | A full citation for the definition, or for the data it describes. |
| <a id="columns"></a>`whyqd:columns` | Property | The left edge of each of a PDF table's columns, in points from the page's left, where its cells are found by `text` and the words do not show the columns. |
| <a id="consider"></a>`whyqd:consider` | Property | The terms to consider instead of a retired one, where none replaces it, by IRI or code. |
| <a id="constraints"></a>`whyqd:constraints` | Property | A set of optional constraints to define the field. |
| <a id="content"></a>`whyqd:content` | Property | What was hashed. |
| <a id="correspondence"></a>`whyqd:correspondence` | Property | The versioned correspondence a `CATEGORISE` action references for its mappings. |
| <a id="crosswalk"></a>`whyqd:crosswalk` | Property | A method defining the source schema to destination schema crosswalk to be applied to tabular source data. |
| <a id="currencyMarks"></a>`whyqd:currencyMarks` | Property | Currency marks a number may carry, such as `£`, `CHF`, or `¬£`. With none declared, a mark of Unicode's currency category, or `¬£`, reads with a warning; with any declared, another is invalid. |
| <a id="data"></a>`whyqd:data` | Property | What the extension ran with apart from its code, such as its model's checksum, as it reports it; none where it has none. |
| <a id="distribution"></a>`whyqd:distribution` | Property | The installed package that provides it. |
| <a id="doi"></a>`whyqd:doi` | Property | The doi field is used to store the digital object identifier (DOI) of a journal article, conference paper, book chapter or book. It is a non-standard BibTeX field. It's recommended to simply use the DOI, and not a DOI link. |
| <a id="editor"></a>`whyqd:editor` | Property | Name of the person who modified the schema or method. |
| <a id="encodingMethod"></a>`whyqd:encodingMethod` | Property | What settled the encoding. |
| <a id="enum"></a>`whyqd:enum` | Property | The set of unique category terms permitted in this field,  with `name` & (optional) `description`. |
| <a id="extensions"></a>`whyqd:extensions` | Property | The extensions a definition uses, each with the package and versions it accepts. |
| <a id="formatVersion"></a>`whyqd:formatVersion` | Property | The format version a definition is written in; a definition without one is 1.x. |
| <a id="header"></a>`whyqd:header` | Property | Row (0-indexed) to use for the column labels of the parsed DataFrame.  |
| <a id="hidden"></a>`whyqd:hidden` | Property | The publisher hid this sheet of the workbook; it is read like any other. Absent where visible. |
| <a id="index"></a>`whyqd:index` | Property | Count of rows in source data table. |
| <a id="institution"></a>`whyqd:institution` | Property | The institution that was involved in the publishing, but not necessarily the publisher. |
| <a id="itemType"></a>`whyqd:itemType` | Property | What a `list`'s items are: `string`, `integer`, `number`, `boolean`, `date`, `datetime`, or `time`; `string` where none is given. |
| <a id="key"></a>`whyqd:key` | Property | A list of key columns required before merging of multiple data sources into an interim data source. |
| <a id="kind"></a>`whyqd:kind` | Property | Whether it is an action or a type. |
| <a id="list"></a>`whyqd:list` | Datatype | An ordered list of values of one type, its `itemType`; text where none is declared. |
| <a id="month"></a>`whyqd:month` | Property | The month of publication (or, if unpublished, the month of creation). Use three-letter abbreviation. |
| <a id="name"></a>`whyqd:name` | Property | A definition's machine-readable name: trimmed, lower case, its spaces underscores; or an extension's name. |
| <a id="names"></a>`whyqd:names` | Property | If the source data has no header row, explicitly pass a list of column names - in the correct order - to address the data. May not be known until after initial wrangling. |
| <a id="note"></a>`whyqd:note` | Property | Miscellaneous extra information. |
| <a id="origin"></a>`whyqd:origin` | Property | The publisher's file the list was imported from. |
| <a id="pages"></a>`whyqd:pages` | Property | A PDF's pages holding the table, counted from 1: `5-7`, or `1,3,5-7`. Absent for every page. |
| <a id="policy"></a>`whyqd:policy` | Property | How to read the field's text as its type. |
| <a id="preserve"></a>`whyqd:preserve` | Property | List of columns where variable type guessing must be prevented and the original data preserved. Critical for foreign key references with weird formats, like integers with leading `0`. |
| <a id="profile"></a>`whyqd:profile` | Property | What the column holds, as read, in counts. |
| <a id="quarter"></a>`whyqd:quarter` | Datatype | Any quarter, as quarter end frequency, formatted as YYYY-MM. |
| <a id="reason"></a>`whyqd:reason` | Property | Why the action holds, covering every mapping in it. |
| <a id="reference"></a>`whyqd:reference` | Property | The versioned source the mapping relies on. |
| <a id="rowsPerRecord"></a>`whyqd:rowsPerRecord` | Property | The fields in each row of one record, header included, where a record spans several rows: `[47, 1]` is 47 fields on the first row and 1 on the next. Absent where a record is one row. |
| <a id="rules"></a>`whyqd:rules` | Property | whyqd's own reading rules, beyond `base` and `format`. |
| <a id="script"></a>`whyqd:script` | Property | An action script. |
| <a id="sheet"></a>`whyqd:sheet` | Property | The spreadsheet's sheet, where the file has several. |
| <a id="sheetName"></a>`whyqd:sheetName` | Property | Needed if MimeType is either of XLS or XLSX, and the data consists of multiple sheets. |
| <a id="termList"></a>`whyqd:termList` | Property | The versioned term list the field's categories come from, by the checksum of the copy relied on, taking precedence over `enum`. |
| <a id="termValue"></a>`whyqd:termValue` | Property | What a cell categorised from the field's `termList` holds: the term's `iri`, its `code`, or its `label`; `iri` where none is given. |
| <a id="terms"></a>`whyqd:terms` | Property | The list's terms, and no others. |
| <a id="unique"></a>`whyqd:unique` | Property | When `true`, each value defined by the field `MUST` be unique. |
| <a id="url"></a>`whyqd:url` | Property | The URL field is used to store the URL of a web page or FTP download. It is a non-standard BibTeX field. |
| <a id="usdate"></a>`whyqd:usdate` | Datatype | A 1.x type, read as a `date` whose patterns put the month first, with any separator. |
| <a id="variantOf"></a>`whyqd:variantOf` | Property | The published list a private one varies. |
| <a id="version"></a>`whyqd:version` | Property | A definition's edit history, each entry a log of who saved it, what changed, and when. |
| <a id="versionRange"></a>`whyqd:versionRange` | Property | The versions of that package the definition accepts. |
| <a id="whyqd"></a>`whyqd:whyqd` | Property | The version of whyqd that ran it. |
| <a id="zeroAsTrue"></a>`whyqd:zeroAsTrue` | Property | Whether a zero counts as present where `CATEGORISE` assigns `True` to any value of a number or integer field. A zero is absent by default, and a blank always is. |
| <a id="marks"></a>`whyqd:marks` | Property | Other marks a number may carry, such as `#`, each with no meaning. |
| <a id="negative"></a>`whyqd:negative` | Property | Forms of a negative beyond a leading `-`, with `x` for the number: `(x)`, `x-`, or `x CR`. With none declared, `(x)` and `x-` read with a warning; with any declared, another is invalid, never reading as positive. |
| <a id="percent"></a>`whyqd:percent` | Property | The mark of a percent, such as `٪`. `5%` reads as 0.05, with a warning where none is declared. |
| <a id="perMille"></a>`whyqd:perMille` | Property | The mark of a per mille, such as `‰`. `5‰` reads as 0.005. |
| <a id="exponent"></a>`whyqd:exponent` | Property | Whether a number may have an exponent, such as `1E3`: unset, it reads with a warning; `false` makes it invalid, so a reference such as `12E4` stays one. |
| <a id="nonFinite"></a>`whyqd:nonFinite` | Property | Whether `NaN`, `INF`, and `-INF` read as numbers. |
| <a id="alternateFormats"></a>`whyqd:alternateFormats` | Property | Further date patterns or boolean pairs, where no cell could match two: `yyyy-MM-dd` beside `dd/MM/yyyy`, or `Yes\|No` beside `Y\|N`. |
| <a id="yearStart"></a>`whyqd:yearStart` | Property | The first year of the 100 years a `yy` pattern reads: `1950` reads `49` as 2049 and `50` as 1950. |
| <a id="language"></a>`whyqd:language` | Property | The language of month and weekday names, by its tag, such as `de`: any spelling and any case. |
| <a id="monthNames"></a>`whyqd:monthNames` | Property | Twelve entries from January, each a name or a list of names, read beside any of `language`'s. |
| <a id="dayPeriods"></a>`whyqd:dayPeriods` | Property | Two entries, morning first, each a name or a list, read beside `AM`, `PM`, and `language`'s. |
| <a id="zone"></a>`whyqd:zone` | Property | The IANA time zone of a datetime's clock where a cell states no offset, such as `Europe/London`. |
| <a id="serial"></a>`whyqd:serial` | Property | Read a bare number as a date serial, in Excel's `excel-1900` or `excel-1904` system, or as `unix` seconds, beside any patterns: `45295` reads as 2024-01-04 under `excel-1900`. Unset, a bare number reads by `excel-1900` with a warning. |
| <a id="cellFormats"></a>`whyqd:cellFormats` | Property | For a date, time, or period field, the pattern a workbook's stored date cells (`d`) are read by, where it differs from their text: `{'d': 'yyyy-dd-MM'}` for a column of date cells whose day and month Excel swapped. |

## Actions

| Action | Name | What it does |
|---|---|---|
| <a id="CALCULATE"></a>`whyqd:CALCULATE` | Calculate | Add and subtract the values of source fields, each read as a number, into a destination field; empty where every source is. |
| <a id="CATEGORISE"></a>`whyqd:CATEGORISE` | Categorise | Map terms of a source field to one term of a destination field; on a list field, each action fills the list's next place. |
| <a id="COLLATE"></a>`whyqd:COLLATE` | Collate | Collate source fields, in order, into a list in a destination field, a missing value kept as an empty item. |
| <a id="DEBLANK"></a>`whyqd:DEBLANK` | De-blank | Remove every blank row from a table. |
| <a id="DEDUPE"></a>`whyqd:DEDUPE` | Deduplicate | Remove every duplicated row from a table, keeping the first of each. |
| <a id="DELETE_ROWS"></a>`whyqd:DELETE_ROWS` | Delete rows | Delete the rows a list names by their row indexes, in any order. |
| <a id="NEW"></a>`whyqd:NEW` | New | Create a destination field holding one value in every row. |
| <a id="PIVOT_CATEGORIES"></a>`whyqd:PIVOT_CATEGORIES` | Pivot categories | Turn the rows of a field that hold category headings into a destination field, each heading given to the rows beneath it. |
| <a id="PIVOT_LONGER"></a>`whyqd:PIVOT_LONGER` | Pivot longer | Pivot source fields into rows, wide to long: their names into one destination field, their values into another. |
| <a id="RENAME"></a>`whyqd:RENAME` | Rename | Take a source field's values as a destination field's. |
| <a id="SELECT"></a>`whyqd:SELECT` | Select | Fill a destination field from a list of source fields, the last holding a value winning. |
| <a id="SELECT_NEWEST"></a>`whyqd:SELECT_NEWEST` | Select by newest | Fill a destination field from pairs of source fields, each a value and its date, the newest date's value winning. |
| <a id="SELECT_OLDEST"></a>`whyqd:SELECT_OLDEST` | Select by oldest | Fill a destination field from pairs of source fields, each a value and its date, the oldest date's value winning. |
| <a id="SEPARATE"></a>`whyqd:SEPARATE` | Separate strings | Split the text of one source field at a separator, a part into each destination field. |
| <a id="UNITE"></a>`whyqd:UNITE` | Unite | Join the text of source fields into one destination field, by a separator. |
