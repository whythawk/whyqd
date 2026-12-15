<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `RENAME`: Rename

Rename a source field as a destination field, with its values unchanged.

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| schema | `field` | None | The field's type | No |

## Templates

```text
RENAME > 'destination_field' < ['source_field']
```

## Examples

```text
RENAME > 'occupant_name' < ['Primary Liable party name']
```

::: whyqd.crosswalk.actions.rename
    options:
      show_source: false
