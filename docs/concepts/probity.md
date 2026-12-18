---
title: Data probity
summary: How anyone can confirm that your data came from your source, by the method you describe, and what "valid" does and does not mean.
authors:
  - Gavin Chait
tags: concepts, data probity, validation, checksums, audit, trust
---
# Data probity

Researchers may disagree on conclusions derived from analytical results. They should not have cause for disagreement on
the probity of the underlying data used to produce them.

**Data probity** requires:

- Identifiable and uniquely verifiable source data,
- Transparent methods for restructuring that source data into the data used in analysis,
- Restructuring expressed in a precise, concise, and self-documenting language,
- A repeatable, auditable process which produces the same data.

With those, trust is not a matter of reputation. Anyone can start from the same source, follow the same method, and
arrive at the same data, or find out where they part.

## How whyqd supports it

| Requirement | In **whyqd** |
|---|---|
| An identifiable source | A [data source](../workflow/import.md) has a checksum of the file, so a file can be confirmed as the one you used |
| A transparent method | Every change is an action in a [crosswalk](crosswalks.md), with a reason where you give one |
| A self-documenting language | Fifteen actions, each of which reads as a sentence |
| A repeatable process | The same definitions and the same source always produce the same output, and `validate` repeats it to confirm that |

A **checksum** is a short text calculated from the contents of a file. Change anything, and the checksum is different.
**whyqd** has two for most files:

- `bytes` identifies the file exactly.
- `fp0` identifies the *data* in it, each cell's type and text. If somebody opens a spreadsheet and saves it again, the
  file is different, but if no data have changed, `fp0` is the same.

If you have used the [universal numerical fingerprint](http://guides.dataverse.org/en/latest/developers/unf/index.html)
in Dataverse, `fp0` is the same idea.

## What "valid" means

There is no universal standard for valid data. If I declare a dataset valid, it may not be valid for your requirements.
So when **whyqd** says that something is valid, be clear about what it has confirmed:

| This is valid | If |
|---|---|
| A value | It can be coerced to its field's type, and meets its constraints |
| A data source | The file is the one recorded |
| A crosswalk | Every action is possible, and every required field has one |
| A transform | Performing the crosswalk on the source again produces the output |

None of these says that the data are *true*, or that your decisions were good ones. A wrong number, faithfully
transformed, is still a wrong number.

Validity is not the same as quality, either, and it is easy to reach one by damaging the other. Anything you do to force
data into compliance risks degrading their accuracy:

- **A gap is information.** `..` in a table of literacy rates tells you that, in that year, nobody knew. Replace it with
  a zero, or an average, and you have made something up.
- **So is an approximation.** `<2` and `20-30` record the limits of how the data were collected, or protect the people in
  them. A single number in their place claims a precision that nobody had.
- **So is an ambiguity.** When is 10 April also 4 October? When you do not know whether you are reading an American date.
  If nothing in the file tells you, say so, and ask.

**whyqd** reports all of these, and changes none of them unless you specify how.

## Next

[Terminology](terminology.md) lists the terms these pages use. To validate a transform, and share it, see
[Validate and share](../workflow/share.md).
