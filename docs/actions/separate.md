<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `SEPARATE`: Separate strings

Split the text of one source field at a separator, a part into each destination field.

| Works on | Source terms | Modifiers | Reads its sources as | Turns its sources into rows |
|---|---|---|---|---|
| morph | `fields` | None | As declared | No |

## Templates

```text
SEPARATE > ['destination_field_1', 'destination_field_2', etc.] < 'by'::['source_field']
```

## Examples

```text
SEPARATE > ['new_1', 'new_2', 'new_3', 'new_4'] < ';;'::['separate_column']
```

::: whyqd.crosswalk.actions.separate
    options:
      show_source: false
