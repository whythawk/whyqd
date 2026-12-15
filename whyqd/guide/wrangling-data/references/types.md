# Declaring how a column is written

whyqd never guesses. A column is text until you declare otherwise, and each cell is then read as its destination field's type. Where a cell could mean two things, as `01/02/2024` or `1,234` could, the run is refused until the source's schema says which.

**Declare only what the wrangler told you.** If they did not say how a column is written, run without declaring it: a workbook's own dates and numbers need no declaration, and nor does text with one meaning. If the run is refused for it, ask them.

Declare it on the source's field, before the crosswalk is made, or give the crosswalk the schema again afterwards by `crosswalk set --source`. The destination's schema says what a value is, never how one publisher wrote it.

## Missing values

Text that means nothing is there is declared once, for the whole table, every such text in one command, as each command replaces the last:

```
whyqd schema set trees.schema --missing-value unknown --missing-value "not measured"
```

## Dates

```
whyqd schema field trees.schema Planted --type date --format dd.MM.yyyy
```

The pattern is written as the cells are, each letter for a digit it may have:

| Letters | Read |
|---|---|
| `d`, `dd` | The day, as `4`, or always two digits, as `04` |
| `M`, `MM` | The month as a number, in the same way. A capital: `mm` is minutes |
| `MMM`, `MMMM` | The month's name, short or whole; add `--language`, such as `--language de` |
| `yyyy` | The year |
| `yy` | The year by its last two digits; add `--year-start` with the first year they may mean |

Where the column holds dates written a second way too, add `--alternate-format` with that pattern.

## Numbers

```
whyqd schema field trees.schema Girth --type number --decimal-char , --group-char .
```

| The cells hold | Add |
|---|---|
| A comma between thousands, as `1,200` | `--group-char ,` |
| A comma as the decimal mark, as `4,5` | `--decimal-char ,` |
| A currency's mark | `--currency-mark`, with the mark |
| Negatives in brackets | `--negative "(x)"` |

A source's field is a `number` or an `integer` here even where its destination is a list: the list's items are read from it.

## Booleans

Where a column says yes and no in words of its own, give the pair, the true one first:

```
whyqd schema field trees.schema Pruned --type boolean --format "Y|N"
```

Where only some of its codes mean true or false, use a `CATEGORISE` action instead, as `whyqd guide actions` shows.

## Anything else

`whyqd schema field --help` lists every option. `--clear-policy` forgets what was declared. A field that must keep its cells exactly as written, such as a reference, is left as text.
