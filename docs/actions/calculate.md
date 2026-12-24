<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `CALCULATE`: Calculate

Add and subtract the values of source fields, each coerced to a number, to produce a destination field; null where every source field is empty.

```text
CALCULATE > 'destination_field' < [modifier 'source_field', modifier 'source_field', etc.]
CALCULATE > 'destination_field' < [modifier 'source_field', modifier [CALCULATE < [- 'source_field']]]
```

::: whyqd.crosswalk.actions.calculate.Action
    options:
      members: false
      show_root_toc_entry: false

## More scripts

```text
CALCULATE > 'total' < [+ 'income', - 'expenses']
CALCULATE > 'total' < [+ 'income', + [CALCULATE < [- 'expenses']]]
```

## Properties

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| Fields | `modifier` and `field` | `+` add and `-` subtract | `number` | No |
