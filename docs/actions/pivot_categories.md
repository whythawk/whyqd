<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `PIVOT_CATEGORIES`: Pivot categories

Turn the rows of a field that hold category headings into a destination field, each heading given to the rows beneath it.

| Works on | Source terms | Modifiers | Reads its sources as | Turns its sources into rows |
|---|---|---|---|---|
| category | None | None | As declared | No |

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
