<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `NEW`: New

Create a destination field with the same value in every row.

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| schema | `value` | None | The field's type | No |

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
