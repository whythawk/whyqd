<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `COLLATE`: Collate

Collate source fields, in order, into a list in a destination field, with a missing value as an empty item.

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| schema | `modifier` and `field` | `~` spacer | The field's type | No |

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
