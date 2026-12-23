<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `DELETE_ROWS`: Delete rows

Delete rows by their row indexes, in any order.

```text
DELETE_ROWS < [int, int, int, etc.]
```

::: whyqd.crosswalk.actions.delete_rows.Action
    options:
      members: false
      show_root_toc_entry: false

## More scripts

```text
DELETE_ROWS < [0, 1, 2, 3]
DELETE_ROWS < [7, 2]
```

## Properties

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| The whole table | `rows` | None | The field's type | No |
