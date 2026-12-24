---
title: Case study - The Dry Tortugas, and a blank that is not a zero
summary: A coral reef survey with zeros and blanks, what each of them means, and how a schema tells whoever uses the data next.
authors:
  - Gavin Chait
tags: case study, missing values, zeros, coral, ecology, pivot, curation
---
# The Dry Tortugas: a blank is not a zero

The Coral Reef Evaluation and Monitoring Project has returned to the same places on Florida's reefs every year since
1996, and to the Dry Tortugas since 1999. At each station, divers film the sea floor. Points are then placed on the
images, and somebody records what is under each one.

The survey for 1999 is a small table. It has a row for each of 12 stations, and a column for each of 69 groups: species
of coral, sponges, algae, and bare rock. Each cell is the share of the station's points that fell on that group.

Some of the cells are `0`, and some are blank. We wanted a row for each station and group, and had to decide what to put
in it.

!!! abstract "To follow the examples"
    Save this file in a new folder, as `survey.csv`:

    - [Coral cover in the Dry Tortugas, 1999](https://github.com/whythawk/whyqd/blob/2c6f11878869837621585b0354a03d9e938f24b9/tests/data/sample/cremp/dry-tortugas-1999.csv),
      from the Coral Reef Evaluation and Monitoring Project, by way of the
      [Integrated Ocean Observing System](https://github.com/ioos/bio_data_guide/tree/main/datasets/CREMP_dry_tortugas)

    And this one, as `coral_cover.json`. It is the destination schema:

    ```json title="coral_cover.json"
    {
      "name": "coral_cover",
      "title": "Cover of the sea floor by station and group",
      "description": "One row for each station and each group in the survey.",
      "fields": [
        {"name": "site", "type": "string", "constraints": {"required": true}},
        {"name": "station", "type": "string", "constraints": {"required": true}},
        {"name": "group", "type": "string", "constraints": {"required": true}},
        {
          "name": "cover",
          "type": "number",
          "description": "The share of the station's points that fell on the group. 0 means that none did. Empty means that the group was not counted separately, and may be included in a broader one.",
          "constraints": {"minimum": 0, "maximum": 1}
        }
      ]
    }
    ```

## What we found

Import the survey, and look at three of its columns. An octocoral is a soft coral, and `Gorgonia ventalina`, the common
sea fan, is one of them:

=== "Python"

    ```python
    import whyqd as qd

    datasource = qd.DataSourceDefinition()
    datasource.derive_model(source="survey.csv", mimetype="csv", dialect={"trim": True})
    datasource.save(path="survey.data")
    df = datasource.get_data()
    for row in df.select("Station ID", "Octocorallia", "Gorgonia ventalina").rows()[:3]:
        print(row)
    ```

    ```text
    ('411', '0.026857143', None)
    ('412', '0.070661391', None)
    ('413', '0.059954751', None)
    ```

=== "Command line"

    ```bash
    whyqd source derive survey.csv --trim both
    whyqd source show survey.data --rows 2:4 --columns G,BB,BE
    ```

    ```text
    Line  Index  G Station ID  BB Octocorallia  BE Gorgonia ventalina
    2     0      411           0.026857143
    3     1      412           0.070661391
    4     2      413           0.059954751
    ```

Of the 828 cells, 196 are more than zero, 344 are `0`, and 288 are blank. The blanks are not scattered. They are 24 whole
columns, and no other column has any.

That is the first clue. If a diver had missed something, or an image was unclear, you would expect a blank here and
there. A column that is blank for every station was never filled in.

The second is that the other 45 columns add up to 1 at every station. Every point has been counted, and there are none
left over for sea fans. If there were any under those points, they were counted as something else.

The third is in the names. `Gorgonia ventalina` is blank, and `Octocorallia` is not. `Dictyota` and `Halimeda` are blank,
and `Macroalgae` is not.

### What the later years show

The survey's later records are public, so we looked for the first year in which each blank group has an amount. We could
trace 19 of the 24. For 18 of them it is 2010, and for the other it is 2011. The single groups for sponges and octocorals
end in 2009, as the finer ones begin.

**So a blank means that the group was not counted separately in 1999.** Any sea fans are inside
`Octocorallia`.

This is our inference. We found no page on which the survey says it. If we were going to publish a study with these data,
we would ask.

## What it could have cost

This survey has also been converted to a standard format, and published for biologists to search. That is a generous thing
to do, and difficult to do well. The conversion has a row for every station and group, and each says whether the group was
present or absent.

| In the survey | Cells | In the published version |
|---|---|---|
| More than zero | 196 | Present |
| `0` | 344 | Absent |
| Blank | 288 | Absent, with an amount of `0` |

**Nearly half of its 632 absences are blanks.** Compare 1999 with 2010, and 18 groups seem to have arrived on the
reef at once, sea fans among them. What arrived was a longer list of things to count.

The program that did the conversion is public too. A few lines of it say that if a cell is empty, its amount is `0`. That
is easy to write, as the program needs a number. But the decision is in the program, and not in the data. There is no
error, every number in the result looks reasonable, and whoever downloads it cannot see that a decision was made.

## What we decided

**Keep the blank, keep its row, and write down what it means.** If you leave out the row, nobody can tell that the group
was on the list. If you fill it with a zero, you have made an observation that nobody else did.

The meaning is in the `description` of `cover`, in the destination schema above. The reason for keeping the blanks is
saved with the action that moves them:

=== "Python"

    ```python
    schema_source = qd.SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    schema_source.set(schema={"name": "survey"})
    schema_source.save(path="survey.schema")
    schema_destination = qd.SchemaDefinition(source="coral_cover.json")
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(
        crosswalk={"name": "survey"}, schema_source=schema_source, schema_destination=schema_destination
    )
    groups = df.columns[df.columns.index("Acropora cervicornis") :]
    crosswalk.actions.add(
        term={
            "script": f"PIVOT_LONGER > ['group', 'cover'] < {groups}",
            "reason": {"comment": "A blank was not counted separately in 1999, so it stays empty."},
        }
    )
    crosswalk.actions.add_multi(
        terms=["RENAME > 'site' < ['sitename']", "RENAME > 'station' < ['Station ID']"]
    )
    crosswalk.save(path="survey.crosswalk")
    transform = qd.TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    transform.save(path="coral_cover.parquet")
    cover = transform.data["cover"]
    print(len(cover), "rows,", (cover == 0).sum(), "zeros,", cover.null_count(), "empty")
    ```

    ```text
    828 rows, 344 zeros, 288 empty
    ```

=== "Command line"

    ```bash
    whyqd schema derive survey.data
    whyqd crosswalk new --source survey.schema --destination coral_cover.json --output survey.crosswalk
    whyqd crosswalk add survey.crosswalk "PIVOT_LONGER > ['group', 'cover']" --columns I:BY --data survey.data --reason "A blank was not counted separately in 1999, so it stays empty."
    whyqd crosswalk add survey.crosswalk "RENAME > 'site' < ['sitename']"
    whyqd crosswalk add survey.crosswalk "RENAME > 'station' < ['Station ID']"
    whyqd transform run survey.crosswalk survey.data --output coral_cover.parquet
    ```

    ```text
    828 rows, 4 columns.
    Field    Type    Rows filled
    site     string  828
    station  string  828
    group    string  828
    cover    number  540
    Wrote coral_cover.parquet.
    Wrote coral_cover.transform.
    ```

**whyqd** never fills a blank with a zero, so there was nothing to prevent. What it can't do is tell you what a blank
means. That has to come from you.

Then check. `cover` is filled in 540 rows, which is the 196 and the 344. The other 288 are still empty.

If your blanks have more than one meaning, give each row [a second field](../strategies/gaps.md#use-two-fields) that says
why there is no number. Here there is only one, so the description is enough.

!!! tip "If you work with an agent"
    [Tell it what you know](../agents/working.md#say-what-you-know) about zeros and blanks when you begin. It can see
    that a cell is blank, but nothing in the file says why.

## If this is your organisation

You have a spreadsheet with a column that was added a few years ago. Look at the rows from before it was.

- **Zero is an observation.** Write it only when somebody looked, and found none.
- **Say what a blank means**, where whoever opens the file will see it. "Not asked", "not known", and "does not apply"
  are three different things.
- **When you change what you count, record when.** Add a note of the date to the data, and not only to the minutes of the
  meeting that decided it.
- **Be careful when you split a category.** Its total falls to nothing in the year that you do, and its parts appear from
  nowhere. Publish the total as well, so that the years can still be compared.
- **Check what your software does with a blank.** Export a table, open it again, and count the zeros.
