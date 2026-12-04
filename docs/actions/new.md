<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `NEW`: New

Create a destination field holding one value in every row.

| Works on | Source terms | Modifiers | Reads its sources as | Turns its sources into rows |
|---|---|---|---|---|
| schema | `value` | None | As declared | No |

## Templates

```text
NEW > 'destination_field' < ['value']
```

## Examples

```text
NEW > 'la_code' < ['E06000044']
```

::: whyqd.crosswalk.actions.new
    options:
      show_source: false
