<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `SEPARATE`: Separate strings

Separate the text of one source field at a separator, with one part in each destination field.

```text
SEPARATE > ['destination_field_1', 'destination_field_2', etc.] < 'by'::['source_field']
```

::: whyqd.crosswalk.actions.separate.Action
    options:
      members: false
      show_root_toc_entry: false

## More scripts

```text
SEPARATE > ['new_1', 'new_2', 'new_3', 'new_4'] < ';;'::['separate_column']
```

## Properties

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| The whole table | `fields` | None | The field's type | No |
