<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `CATEGORISE`: Categorise

Assign terms of a source field to one term of a destination field; for a list field, each action adds one item to the list.

```text
CATEGORISE > 'destination_field'::'destination_term' < 'source_field'::['source_term', 'source_term', etc.]
```

::: whyqd.crosswalk.actions.categorise.Action
    options:
      members: false
      show_root_toc_entry: false

## More scripts

```text
CATEGORISE > 'occupation_state_reliefs'::'other' < 'Current Relief Type'::['Sports Club (Registered CASC)', 'Mandatory']
CATEGORISE > 'occupation_state'::False < 'Current Relief Type'::['Mandatory']
CATEGORISE > 'occupation_state_reliefs'::'retail' < 'Additional Relief Amount'::[True]
```

## Properties

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| Categories | `boolean` and `unique` | None | The field's type | No |
