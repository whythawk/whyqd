<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `DELETE_ROWS`: Delete rows

Delete the rows a list names by their row indexes, in any order.

| Works on | Source terms | Modifiers | Reads its sources as | Turns its sources into rows |
|---|---|---|---|---|
| morph | `rows` | None | As declared | No |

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
