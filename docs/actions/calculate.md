<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `CALCULATE`: Calculate

Add and subtract the values of source fields, each coerced to a number, to produce a destination field; empty where every source field is.

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| schema | `modifier` and `field` | `+` add and `-` subtract | `number` | No |

## Templates

```text
CALCULATE > 'destination_field' < [modifier 'source_field', modifier 'source_field', etc.]
CALCULATE > 'destination_field' < [modifier 'source_field', modifier [CALCULATE < [- 'source_field']]]
```

## Examples

```text
CALCULATE > 'total' < [+ 'income', - 'expenses']
CALCULATE > 'total' < [+ 'income', + [CALCULATE < [- 'expenses']]]
```

::: whyqd.crosswalk.actions.calculate
    options:
      show_source: false
