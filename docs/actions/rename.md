<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `RENAME`: Rename

Rename a source field as a destination field.

```text
RENAME > 'destination_field' < ['source_field']
```

::: whyqd.crosswalk.actions.rename.Action
    options:
      members: false
      show_root_toc_entry: false

## More scripts

```text
RENAME > 'occupant_name' < ['Primary Liable party name']
```

## Properties

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| Fields | `field` | None | The field's type | No |
