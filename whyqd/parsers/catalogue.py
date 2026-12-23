# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel

from whyqd.config.settings import settings
from whyqd.dtypes import ActionKind
from whyqd.models import ActionEntryModel, CatalogueModel, FieldModel, FindingModel, ModifierModel
from whyqd.parsers.script import ScriptParser


class CatalogueParser:
    """Builds the catalogue of actions from each action's own declarations, and renders each action's documentation
    page from its entry, so neither drifts from the code.

    Examples:
      ```python
      from whyqd.parsers.catalogue import CatalogueParser

      parser = CatalogueParser()
      parser.build().get("RENAME").templates  # ["RENAME > 'destination_field' < ['source_field']"]
      parser.write(directory="docs/actions")
      ```
    """

    # A structure's term held as a model, by the word a script's reader knows it by
    TERMS: ClassVar[dict[type, str]] = {ModifierModel: "modifier", FieldModel: "field"}
    # What an action works on, by its kind
    WORKS_ON: ClassVar[dict[str, str]] = {
        ActionKind.SCHEMA.value: "Fields",
        ActionKind.MORPH.value: "The whole table",
        ActionKind.CATEGORY.value: "Categories",
    }
    MODULE: ClassVar[str] = "whyqd.crosswalk.actions"
    SUFFIX: ClassVar[str] = ".md"
    NONE: ClassVar[str] = "None"
    INDEX: ClassVar[str] = "index"
    # Each part a script may contain, in the order it is written, by the words a template uses for it
    PARTS: ClassVar[dict[str, tuple[str, ...]]] = {
        "`>` Field": ("destination_field", "name_field"),
        "`>` Term": ("destination_term",),
        "`<` Text": ("'by'", "'value'"),
        "`<` Field": ("source_field",),
        "`<` Terms": ("source_term",),
        "`<` Rows": ("int",),
    }
    # A template's words for any number more of what comes before it, and a modifier
    MORE: ClassVar[str] = "etc."
    MODIFIER: ClassVar[str] = "modifier "
    SPACER: ClassVar[str] = "~"
    LINK: ClassVar[str] = " + "

    def build(self, *, actions: dict[str, tuple[type, BaseModel]] | None = None) -> CatalogueModel:
        """Every action, by name, as its class declares it.

        Parameters:
          actions: The actions to list, as `ScriptParser.known` gives them; without them, whyqd's own.
        """
        actions = actions or ScriptParser().known
        entries = []
        for name in sorted(actions):
            action = actions[name][0]()
            entries.append(
                ActionEntryModel(
                    name=action.name,
                    title=action.title,
                    description=action.description,
                    kind=action.kind,
                    structure=[self.TERMS.get(term, term) for term in action.structure],
                    modifiers=getattr(action, "modifiers", None) or [],
                    reads_as=action.reads_as,
                    melts=action.melts,
                    templates=list(action.templates),
                    examples=list(action.examples),
                )
            )
        return CatalogueModel(actions=entries)

    def page(self, entry: ActionEntryModel) -> str:
        """Return an action's documentation page: its entry, with its class's docstring between the two parts."""
        modifiers = FindingModel.listed([f"`{m.name}` {m.title.lower()}" for m in entry.modifiers], limit=None)
        terms = FindingModel.listed([f"`{term}`" for term in entry.structure], limit=None)
        reads = f"`{entry.reads_as}`" if entry.reads_as else "The field's type"
        templates = "\n".join(entry.templates)
        examples = "\n".join(entry.examples)
        return (
            f"<!-- Rendered by `CatalogueParser.write` from the action's own declarations: change the action, then "
            f"write the pages again. -->\n"
            f"# `{entry.name}`: {entry.title}\n\n"
            f"{entry.description}\n\n"
            f"```text\n{templates}\n```\n\n"
            f"::: {self.MODULE}.{entry.name.lower()}.Action\n"
            "    options:\n      members: false\n      show_root_toc_entry: false\n\n"
            f"## More scripts\n\n```text\n{examples}\n```\n\n"
            "## Properties\n\n"
            "| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |\n"
            "|---|---|---|---|---|\n"
            f"| {self.WORKS_ON[entry.kind]} | {terms or self.NONE} | {modifiers or self.NONE} | {reads} | "
            f"{'Yes' if entry.melts else 'No'} |\n"
        )

    def contents(self, entry: ActionEntryModel) -> dict[str, str]:
        """Return what each part of an action's script contains, by the headings of `PARTS`, from its first template.

        A part is written as `X`, or in brackets if it is a list: `[X]` for one, `[X, X]` for exactly two, and `[X,]` for
        any number, with `m` for a modifier.
        """
        script = ScriptParser
        sides = entry.templates[0].removeprefix(entry.name).replace(f" {script.DESTINATION} ", "")
        sides = sides.replace(f" {script.SOURCE} ", script.PARAMETER).split(script.PARAMETER)
        found = {}
        for written in filter(None, sides):
            heading = next(h for h, words in self.PARTS.items() if any(word in written for word in words))
            if not written.startswith(script.OPEN):
                found[heading] = "X"
                continue
            items = written.strip(script.OPEN + script.CLOSE).split(", ")
            kinds = [
                "m X"
                if item.startswith(self.MODIFIER)
                else "m"
                if item == self.SPACER
                else "X m X"
                if self.LINK in item
                else "X"
                for item in items
                if item != self.MORE
            ]
            found[heading] = f"[{', '.join(dict.fromkeys(kinds))},]" if self.MORE in items else f"[{', '.join(kinds)}]"
        return found

    def summary(self, catalogue: CatalogueModel) -> str:
        """Return the page that summarises every action: what it does, and what its script contains."""
        linked = {entry.name: f"[`{entry.name}`]({entry.name.lower()}{self.SUFFIX})" for entry in catalogue.actions}
        does = "\n".join(f"| {linked[entry.name]} | {entry.description} |" for entry in catalogue.actions)
        rows = []
        for entry in catalogue.actions:
            contents = self.contents(entry)
            cells = " | ".join(f"`{contents[heading]}`" if heading in contents else "" for heading in self.PARTS)
            rows.append(f"| {linked[entry.name]} | {cells} |")
        modifiers = "\n".join(
            f"| {linked[entry.name]} | `{modifier.name}` | {modifier.title} |"
            for entry in catalogue.actions
            for modifier in entry.modifiers
        )
        contained = "\n".join(rows)
        return (
            "<!-- Rendered by `CatalogueParser.write` from the actions' own declarations: change an action, then "
            "write the pages again. -->\n"
            "# Every action\n\n"
            "A crosswalk is a series of actions, and each is a script that reads as a sentence: perform this **action**, "
            "to create this **destination field**, from these **source fields**. [Define a "
            "crosswalk](../workflow/crosswalk.md#read-a-script) describes how to read and write one.\n\n"
            "The names are like those in R's [tidyr](https://tidyr.tidyverse.org/articles/tidy-data.html).\n\n"
            "## What each does\n\n"
            f"| Action | Does |\n|---|---|\n{does}\n\n"
            "## What each script contains\n\n"
            "The columns are in the order that you write them: `>` is before the destination, and `<` before the "
            "source.\n\n"
            f"| Action | {' | '.join(self.PARTS)} |\n|---|{':---:|' * len(self.PARTS)}\n{contained}\n\n"
            "Here:\n\n"
            "- `X` is one, such as `'field'`.\n"
            "- `[X]` is one, inside square brackets.\n"
            "- `[X, X]` is exactly two.\n"
            "- `[X,]` is any number.\n"
            "- `[m X,]` is any number, each with a modifier before it.\n"
            "- `[X, m,]` is any number, with modifiers among them in any order.\n"
            "- `[X m X,]` is any number of pairs, each joined by a modifier.\n\n"
            "A **field** is in the source schema, or the destination schema. A **term** is one of a field's categories. "
            "**Text** joins or separates values, or is the value itself. **Rows** are row indexes, counted from 0 after "
            "the header.\n\n"
            "## Modifiers\n\n"
            "A modifier changes how a field is used, as in `CALCULATE > 'total' < [+ 'income', - 'expenses']`.\n\n"
            f"| Action | Modifier | Means |\n|---|---|---|\n{modifiers}\n"
        )

    def write(self, *, directory: Path | str) -> list[Path]:
        """Write each action's page into `directory`, named for the action, as the documentation's navigation names it,
        and the page that summarises them all.

        Returns:
          The pages written.
        """
        catalogue = self.build()
        summary = Path(directory) / f"{self.INDEX}{self.SUFFIX}"
        summary.write_text(self.summary(catalogue), encoding=settings.FILE_ENCODING)
        written = [summary]
        for entry in catalogue.actions:
            path = Path(directory) / f"{entry.name.lower()}{self.SUFFIX}"
            path.write_text(self.page(entry), encoding=settings.FILE_ENCODING)
            written.append(path)
        return written
