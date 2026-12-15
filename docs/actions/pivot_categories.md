<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `PIVOT_CATEGORIES`: Pivot categories

Pivot the rows of a field that contain category headings into a destination field, assigning each heading to the rows beneath it.

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| category | None | None | The field's type | No |

## Templates

```text
PIVOT_CATEGORIES > 'destination_field' < 'source_field'::[int, int, int, etc.]
```

## Examples

```text
PIVOT_CATEGORIES > 'NewField' < 'Field'::[1, 5]
```

::: whyqd.crosswalk.actions.pivot_categories
    options:
      show_source: false
