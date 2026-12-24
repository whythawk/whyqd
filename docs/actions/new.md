<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `NEW`: New

Create a destination field with the same value in every row.

```text
NEW > 'destination_field' < ['value']
```

::: whyqd.crosswalk.actions.new.Action
    options:
      members: false
      show_root_toc_entry: false

## More scripts

```text
NEW > 'la_code' < ['E06000044']
```

## Properties

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| Fields | `value` | None | The field's type | No |
