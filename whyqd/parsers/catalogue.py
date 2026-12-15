# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel

from whyqd.config.settings import settings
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
    MODULE: ClassVar[str] = "whyqd.crosswalk.actions"
    SUFFIX: ClassVar[str] = ".md"
    NONE: ClassVar[str] = "None"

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
        """An action's documentation page: its entry, then its class's reference, rendered from the docstrings."""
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
            "| Works on | Source terms | Modifiers | Coerces its source fields to | Pivots its source fields into rows |\n"
            "|---|---|---|---|---|\n"
            f"| {entry.kind} | {terms or self.NONE} | {modifiers or self.NONE} | {reads} | "
            f"{'Yes' if entry.melts else 'No'} |\n\n"
            f"## Templates\n\n```text\n{templates}\n```\n\n"
            f"## Examples\n\n```text\n{examples}\n```\n\n"
            f"::: {self.MODULE}.{entry.name.lower()}\n    options:\n      show_source: false\n"
        )

    def write(self, *, directory: Path | str) -> list[Path]:
        """Write each action's page into `directory`, named for the action, as the documentation's navigation names it.

        Returns:
          The pages written.
        """
        written = []
        for entry in self.build().actions:
            path = Path(directory) / f"{entry.name.lower()}{self.SUFFIX}"
            path.write_text(self.page(entry), encoding=settings.FILE_ENCODING)
            written.append(path)
        return written
