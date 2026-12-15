<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `DELETE_ROWS`: Delete rows

Delete rows by their row indexes, in any order.

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| morph | `rows` | None | The field's type | No |

## Templates

```text
DELETE_ROWS < [int, int, int, etc.]
```

## Examples

```text
DELETE_ROWS < [0, 1, 2, 3]
DELETE_ROWS < [7, 2]
```

::: whyqd.crosswalk.actions.delete_rows
    options:
      show_source: false
