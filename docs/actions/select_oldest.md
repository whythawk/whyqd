<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `SELECT_OLDEST`: Select by oldest

Fill a destination field from pairs of source fields, each a value and its date, the oldest date's value winning.

| Works on | Source terms | Modifiers | Reads its sources as | Turns its sources into rows |
|---|---|---|---|---|
| schema | `field`, `modifier`, and `field` | `+` links | `date` | No |

## Templates

```text
SELECT_OLDEST > 'destination_field' < ['source_field' + 'source_field_date', 'source_field' + 'source_field_date', etc.]
```

## Examples

```text
SELECT_OLDEST > 'occupation_state_date' < ['Current Relief Award Start Date' + 'Current Relief Award Start Date', 'Account Start date' + 'Account Start date']
```

::: whyqd.crosswalk.actions.select_oldest
    options:
      show_source: false
