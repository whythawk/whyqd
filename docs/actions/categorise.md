<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `CATEGORISE`: Categorise

Map terms of a source field to one term of a destination field; on a list field, each action fills the list's next place.

| Works on | Source terms | Modifiers | Reads its sources as | Turns its sources into rows |
|---|---|---|---|---|
| category | `boolean` and `unique` | None | As declared | No |

## Templates

```text
CATEGORISE > 'destination_field'::'destination_term' < 'source_field'::['source_term']
```

## Examples

```text
CATEGORISE > 'occupation_state_reliefs'::'other' < 'Current Relief Type'::['Sports Club (Registered CASC)', 'Mandatory']
CATEGORISE > 'occupation_state'::False < 'Current Relief Type'::['Mandatory']
```

::: whyqd.crosswalk.actions.categorise
    options:
      show_source: false
