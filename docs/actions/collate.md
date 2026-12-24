<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `COLLATE`: Collate

Collate source fields, in order, into a list in a destination field, with a missing value as an empty item.

```text
COLLATE > 'destination_field' < ['source_field', ~, 'source_field', etc.]
```

::: whyqd.crosswalk.actions.collate.Action
    options:
      members: false
      show_root_toc_entry: false

## More scripts

```text
COLLATE > 'laReliefExemptionAmount' < ['Mandatory Relief Amount', 'Discretionary Relief Amount', 'Additional Relief Amount', 'Small Business Rate Relief Amount']
COLLATE > 'laReliefExemptionAmount' < ['Mandatory Relief Amount', ~, 'Additional Relief Amount']
```

## Properties

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| Fields | `modifier` and `field` | `~` spacer | The field's type | No |
