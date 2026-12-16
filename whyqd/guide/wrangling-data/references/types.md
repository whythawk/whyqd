# Specifying how a column is written

whyqd never guesses. A source field is text until you specify another type, and each of its values is then coerced to the destination field's type. Where a value has two possible meanings, as `01/02/2024` or `1,234` has, the transform fails until the source schema specifies which.

**Specify only what the wrangler told you.** If they did not describe how a column is written, run the transform without specifying it: a workbook's own dates and numbers need nothing, nor does text with only one meaning. If the transform fails because of it, ask them.

Specify it in the source schema, before you create the crosswalk. If the crosswalk exists already, update its copy by `crosswalk set --source`. The destination schema defines what a value is, never how one publisher wrote it.

## Missing values

Specify the text that means there is no value once, for the whole schema. Include every such text in one command, as each command replaces the one before:

```
whyqd schema set trees.schema --missing-value unknown --missing-value "not measured"
```

`schema show` lists them.

## Dates

```
whyqd schema field trees.schema Planted --type date --format dd.MM.yyyy
```

Write the pattern as the dates are written, with these letters:

| Letters | Meaning |
|---|---|
| `d`, `dd` | The day, as `4`, or always as two digits, as `04` |
| `M`, `MM` | The month as a number, in the same way. Use capitals: `mm` is minutes |
| `MMM`, `MMMM` | The month's name, abbreviated or in full. Add `--language`, such as `--language de` |
| `yyyy` | The year |
| `yy` | The last two digits of the year. Add `--year-start`, with the first year they may mean |

If the column also contains dates written in a second way, add `--alternate-format` with that pattern.

If the wrangler tells you that Excel swapped the day and month of a column's dates, add `--cell-format yyyy-dd-MM`. It corrects the dates that the workbook stores, and leaves those it has as text, which are right. `--alternate-format` does not correct them, as it is for text. `whyqd guide errors` describes how whyqd warns of swapped dates that the wrangler has not mentioned.

## Numbers

```
whyqd schema field trees.schema Girth --type number --decimal-char , --group-char .
```

| The cells contain | Add |
|---|---|
| A comma between thousands, as `1,200` | `--group-char ,` |
| A comma as the decimal mark, as `4,5` | `--decimal-char ,` |
| A currency's mark | `--currency-mark`, with the mark |
| Negative numbers in brackets | `--negative "(x)"` |

Specify a source field as a `number` or an `integer` even if its destination field is a list, as the list's items are coerced from it.

## Booleans

If a column has its own words for true and false, specify the pair, with the true one first:

```
whyqd schema field trees.schema Pruned --type boolean --format "Y|N"
```

If only some of its terms mean true or false, use a `CATEGORISE` action instead, as `whyqd guide actions` describes.

## Other options

`whyqd schema field --help` lists every option. `--clear-policy` removes what you specified. If a field's values must stay exactly as written, such as a reference number, leave it as text.
