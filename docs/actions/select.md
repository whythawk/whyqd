<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then write the pages again. -->
# `SELECT`: Select

Select the value for a destination field from the last of a list of source fields that has one.

```text
SELECT > 'destination_field' < ['source_field', 'source_field', etc.]
```

::: whyqd.crosswalk.actions.select.Action
    options:
      members: false
      show_root_toc_entry: false

## More scripts

```text
SELECT > 'occupation_state_date' < ['Account Start date', 'Current Relief Award Start Date']
```

## Properties

| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |
|---|---|---|---|---|
| Fields | `field` | None | The field's type | No |
