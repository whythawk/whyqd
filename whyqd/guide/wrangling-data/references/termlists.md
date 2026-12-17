# Term lists

A term list is a published list of terms at one version, such as an ontology's. A field that derives its categories from a term list references it, so that the transform records the version its terms came from.

**Do not open the publisher's file.** It may be very long. `whyqd termlist derive` derives a term list from it, and `whyqd termlist show FILE --matching TEXT` finds a term.

## Every command needs the term list

A schema that references a term list does not contain it. **Every command that imports that schema, or a crosswalk or transform created with it, therefore needs the term list too.** Without it, the command fails with `reference-missing`. There are two ways to specify it:

- **Add `--reference FILE.termlist` to each command.** This always works, and the examples here use it.
- **Store a copy once**, as soon as you have derived it: `whyqd termlist store FILE.termlist`. This needs the environment variable `WHYQD_STORE`, which the wrangler must set to a folder before you start. Without it, `store` fails.

`crosswalk show` and `crosswalk actions` need no term list, and do not accept `--reference`.

## Deriving a field's categories from a term list

In this example, the species in trees.xlsx are assigned to the terms of a published list, whose 2025 version is species-2025.ttl:

```
whyqd termlist derive species-2025.ttl
whyqd termlist show species-2025.termlist --matching maple
whyqd schema field works.json species --term-list species-2025.termlist --output species-2025.json
whyqd schema field trees.schema "Common name" --categories-from trees.data
whyqd crosswalk new --source trees.schema --destination species-2025.json --output species.crosswalk --reference species-2025.termlist
```

`derive` needs `--release` if the file does not state its version, `--iri` if it contains several lists, and `--notation` if its terms have codes in several systems, such as a country's. The error lists them. If the wrangler has not told you which, ask. `--output` saves the changed schema to a new file, and leaves the wrangler's own unchanged.

Each cell of the output then contains its term's IRI, which stays the same if the publisher changes the term's label. If the wrangler wants the label instead, add `--term-value label` to `schema field`.

In a script, write a term as its label or its IRI. This is `species.txt`:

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

## Updating to the next version

1. **List what changed**, in the term list and then in the actions:

   ```
   whyqd termlist derive species-2026.ttl
   whyqd termlist changes species-2025.termlist species-2026.termlist
   whyqd crosswalk diagnose species.crosswalk --moving-to species-2026.termlist --propose --reference species-2025.termlist
   ```

   `diagnose` reports each action whose term was retired, removed, or relabelled, and proposes a term to replace it. Tell the wrangler about each one.

2. **Replace those actions**, while the crosswalk still references the earlier version. Write the new term as its IRI, as `diagnose` proposes it, since its label may differ between the two versions:

   ```
   whyqd crosswalk remove species.crosswalk 1 --reference species-2025.termlist
   whyqd crosswalk add species.crosswalk "CATEGORISE > 'species'::'https://example.org/trees/t9' < 'Common name'::['Field maple']" --reference species-2025.termlist
   ```

   A term that is not in the earlier version is an error here. If so, remove the action, continue to 3, and add its replacement afterwards.

3. **Update the crosswalk to the schema that references the new version**, and run the transform. From here, `--reference` specifies only the new version:

   ```
   whyqd schema field works.json species --term-list species-2026.termlist --output species-2026.json
   whyqd crosswalk set species.crosswalk --destination species-2026.json --reference species-2026.termlist
   whyqd transform run species.crosswalk trees.data --output species-2026.parquet --reference species-2026.termlist
   whyqd transform validate species-2026.transform --reference species-2026.termlist
   ```

The first output and its transform are unchanged, and are still validated with the earlier version.

## Correspondences

The `CATEGORISE` actions above map the terms of one source to a term list. A correspondence, derived from that crosswalk, saves the mapping for the next source with the same terms. `whyqd correspondence --help` describes its commands. An action references a correspondence as a schema references a term list, so store it, or specify it by `--reference`, in the same way.
