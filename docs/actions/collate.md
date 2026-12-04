<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `COLLATE`: Collate

Collate source fields, in order, into an array in a destination field, a missing value kept as an empty item.

| Works on | Source terms | Modifiers | Reads its sources as | Turns its sources into rows |
|---|---|---|---|---|
| schema | `modifier` and `field` | `~` spacer | As declared | No |

## Templates

```text
COLLATE > 'destination_field' < ['source_field', ~, 'source_field', etc.]
```

## Examples

```text
COLLATE > 'laReliefExemptionAmount' < ['Mandatory Relief Amount', 'Discretionary Relief Amount', 'Additional Relief Amount', 'Small Business Rate Relief Amount']
COLLATE > 'laReliefExemptionAmount' < ['Mandatory Relief Amount', ~, 'Additional Relief Amount']
```

::: whyqd.crosswalk.actions.collate
    options:
      show_source: false
