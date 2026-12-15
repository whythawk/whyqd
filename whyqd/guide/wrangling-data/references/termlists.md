# Term lists

A term list is a published list of terms, such as an ontology's, held at one version. A field that takes its categories from one references it, so the output says which version its terms came from.

**Do not open the publisher's file.** It may be very long. `whyqd termlist derive` reads it, and `whyqd termlist show FILE --matching TEXT` finds a term in it.

## Every command needs the list

A schema that references a list does not hold it. So from then on, **every command that reads that schema, or a crosswalk or a transform made with it, needs the list too**, or fails as `reference-missing`. There are two ways:

- **Add `--reference FILE.termlist` to each command.** This always works, and the examples here use it.
- **Store a copy once**, as soon as the list is made: `whyqd termlist store FILE.termlist`. This works only where the wrangler set the environment variable `WHYQD_STORE` to a folder before you started; `store` fails if not.

`crosswalk show` and `crosswalk actions` need no list, and take no `--reference`.

## Taking a field's categories from a list

Here the species in trees.xlsx become terms of a list of species, whose publisher's file for 2025 is species-2025.ttl:

```
whyqd termlist derive species-2025.ttl
whyqd termlist show species-2025.termlist --matching maple
whyqd schema field works.json species --term-list species-2025.termlist --output species-2025.json
whyqd schema field trees.schema "Common name" --categories-from trees.data
whyqd crosswalk new --source trees.schema --destination species-2025.json --output species.crosswalk --reference species-2025.termlist
```

`derive` needs `--release` where the file does not state its version. The changed schema goes to a new file by `--output`, which leaves the wrangler's own as it was.

A cell then holds its term's web address, which does not change when a name does. Where the wrangler wants the name instead, add `--term-value label` to `schema field`.

An action names a term by its label, or by its address. This is `species.txt`:

```
RENAME > 'tree_id' < ['Tree No']
CATEGORISE > 'species'::'Field maple' < 'Common name'::['Field maple']
CATEGORISE > 'species'::'Silver birch' < 'Common name'::['Silver birch']
```

```
whyqd crosswalk add species.crosswalk --file species.txt --reference species-2025.termlist
whyqd transform run species.crosswalk trees.data --output species-2025.parquet --reference species-2025.termlist
whyqd transform validate species-2025.transform --reference species-2025.termlist
```

## Moving to the next version

1. **See what changed**, in the list, and then in the actions:

   ```
   whyqd termlist derive species-2026.ttl
   whyqd termlist changes species-2025.termlist species-2026.termlist
   whyqd crosswalk diagnose species.crosswalk --moving-to species-2026.termlist --propose --reference species-2025.termlist
   ```

   `diagnose` names each action whose term was retired, removed, or renamed, and proposes the term to use in its place. Tell the wrangler of each.

2. **Replace those actions**, while the crosswalk still references the version before. Name the new term by its address, as `diagnose` proposes it, since the two versions may give it different names:

   ```
   whyqd crosswalk remove species.crosswalk 1 --reference species-2025.termlist
   whyqd crosswalk add species.crosswalk "CATEGORISE > 'species'::'https://example.org/trees/t9' < 'Common name'::['Field maple']" --reference species-2025.termlist
   ```

   A term the version before does not hold is an error here. Then take the action out, go on to 3, and add its replacement afterwards.

3. **Give the crosswalk the schema referencing the new version**, and run it. From here, `--reference` names the new list alone:

   ```
   whyqd schema field works.json species --term-list species-2026.termlist --output species-2026.json
   whyqd crosswalk set species.crosswalk --destination species-2026.json --reference species-2026.termlist
   whyqd transform run species.crosswalk trees.data --output species-2026.parquet --reference species-2026.termlist
   whyqd transform validate species-2026.transform --reference species-2026.termlist
   ```

The first output and its record stay as they were, and are still validated by the first list.

## Correspondences

`CATEGORISE` actions, as above, map one source's terms onto a list's. A correspondence saves that mapping, from a crosswalk that already holds it, for the next source with the same terms. `whyqd correspondence --help` gives its commands. An action that uses one references it, so it is stored, or given by `--reference`, as a term list is.
