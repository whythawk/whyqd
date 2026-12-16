<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `SELECT`: Select

Select the value for a destination field from the last of a list of source fields that has one.

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| schema | `field` | None | The field's type | No |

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
