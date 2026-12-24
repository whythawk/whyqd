<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `PIVOT_LONGER`: Pivot longer

Pivot source fields into rows, from wide to long: their names into one destination field, their values into another.

```text
PIVOT_LONGER > ['name_field', 'value_field'] < ['source_field', 'source_field', etc.]
```

::: whyqd.crosswalk.actions.pivot_longer.Action
    options:
      members: false
      show_root_toc_entry: false

## More scripts

```text
PIVOT_LONGER > ['year', 'values'] < ['1990', '1991', '1992', '1993']
```

## Properties

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| Fields | `field` | None | The field's type | Yes |
