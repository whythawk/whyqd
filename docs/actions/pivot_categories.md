<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `PIVOT_CATEGORIES`: Pivot categories

Pivot the rows of a field that contain category headings into a destination field, assigning each heading to the rows beneath it.

```text
PIVOT_CATEGORIES > 'destination_field' < 'source_field'::[int, int, int, etc.]
```

::: whyqd.crosswalk.actions.pivot_categories.Action
    options:
      members: false
      show_root_toc_entry: false

## More scripts

```text
PIVOT_CATEGORIES > 'NewField' < 'Field'::[1, 5]
```

## Properties

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| Categories | None | None | The field's type | No |
