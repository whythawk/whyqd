<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `RENAME`: Rename

Take a source field's values as a destination field's.

| Works on | Source terms | Modifiers | Reads its sources as | Turns its sources into rows |
|---|---|---|---|---|
| schema | `field` | None | As declared | No |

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
