<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `SELECT_NEWEST`: Select by newest

Select the value with the newest date for a destination field, from pairs of source fields, each a value and its date.

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| schema | `field`, `modifier`, and `field` | `+` links | `date` | No |

## Templates

```text
SELECT_NEWEST > 'destination_field' < ['source_field' + 'source_field_date', 'source_field' + 'source_field_date', etc.]
```

## Examples

```text
SELECT_NEWEST > 'occupation_state_date' < ['Current Relief Award Start Date' + 'Current Relief Award Start Date', 'Account Start date' + 'Account Start date']
```

::: whyqd.crosswalk.actions.select_newest
    options:
      show_source: false
