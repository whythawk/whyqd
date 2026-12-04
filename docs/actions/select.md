<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `SELECT`: Select

Fill a destination field from a list of source fields, the last holding a value winning.

| Works on | Source terms | Modifiers | Reads its sources as | Turns its sources into rows |
|---|---|---|---|---|
| schema | `field` | None | As declared | No |

## Templates

```text
SELECT > 'destination_field' < ['source_field', 'source_field', etc.]
```

## Examples

```text
SELECT > 'occupation_state_date' < ['Account Start date', 'Current Relief Award Start Date']
```

::: whyqd.crosswalk.actions.select
    options:
      show_source: false
