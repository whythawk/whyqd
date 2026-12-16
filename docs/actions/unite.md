<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `UNITE`: Unite

Join the text of source fields into one destination field, with a separator.

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| morph | `fields` | None | The field's type | No |

## Templates

```text
UNITE > 'destination_field' < 'by'::['source_field', 'source_field', etc.]
UNITE > 'destination_field' < ['source_field', 'source_field', etc.]
```

## Examples

```text
UNITE > 'reference' < ' - '::['Reference 1', 'Reference 2', 'Reference 3']
UNITE > 'reference' < ['Reference 1', 'Reference 2']
```

::: whyqd.crosswalk.actions.unite
    options:
      show_source: false
