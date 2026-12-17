<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `UNITE`: Unite

Join the text of source fields into one destination field, with a separator.

```text
UNITE > 'destination_field' < 'by'::['source_field', 'source_field', etc.]
UNITE > 'destination_field' < ['source_field', 'source_field', etc.]
```

::: whyqd.crosswalk.actions.unite.Action
    options:
      members: false
      show_root_toc_entry: false

## More scripts

```text
UNITE > 'reference' < ' - '::['Reference 1', 'Reference 2', 'Reference 3']
UNITE > 'reference' < ['Reference 1', 'Reference 2']
```

## Properties

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| The whole table | `fields` | None | The field's type | No |
