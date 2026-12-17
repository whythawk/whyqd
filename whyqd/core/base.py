# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pathlib import Path
from typing import TYPE_CHECKING
from pydantic import Json, BaseModel
from datetime import date, datetime

from whyqd.parsers.definition import DefinitionParser
from whyqd.models import VersionModel, CitationModel

if TYPE_CHECKING:
    from whyqd.sources.datasource import DataSourceParser


class BaseDefinition:
    """What every definition shares: its citation, its JSON, and saving it."""

    def __init__(self, *, model_name: str) -> None:
        self.definitions = DefinitionParser()
        self.model = None
        self.model_name = model_name  # method / schema / transform / etc.
        self._reader = None

    @property
    def reader(self) -> DataSourceParser:
        """The parser that opens source data, created on first use."""
        # It loads Polars, which a definition alone does not need
        if self._reader is None:
            from whyqd.sources.datasource import DataSourceParser

            self._reader = DataSourceParser()
        return self._reader

    def __repr__(self) -> str:
        """Return the definition's kind and name."""
        if self.model:
            return f"{self.model_name.title()}: `{self.model.name}`"
        return f"{self.model_name.title()}"

    @property
    def describe(self) -> dict[str, None] | None:
        """The definition's `name`, `title`, and `description`, as a dictionary."""
        if self.model:
            return {
                "name": self.model.name,
                "title": self.model.title,
                "description": self.model.description,
            }
        return None

    def _refresh_model_terms(self) -> None:
        """Update the model from this definition's fields or actions."""
        pass

    def _refresh_model_fields(self) -> None:
        """Update this definition's fields or actions from the model."""
        pass

    def get_citation(self) -> dict[str, str | dict[str, str]]:
        """Return the citation as a dictionary.

        Returns:
          The fields of the [CitationModel][whyqd.models.CitationModel] that have a value.

        Raises:
          ValueError: If there is no definition yet, or it has no citation.
        """
        if not self.model:
            raise ValueError(
                f"This {self.model_name} definition is empty, so it has no citation. Set or derive it first. "
                "[whyqd:definition-empty]"
            )
        if not self.model.citation:
            raise ValueError(f"`{self.model.name}` has no citation yet. Set it first. [whyqd:citation-none]")
        return self.model.citation.model_dump(by_alias=True, exclude_defaults=True, exclude_none=True)

    def set_citation(self, *, citation: CitationModel) -> None:
        """Create the citation, or update it.

        **whyqd** is designed to support a research process and ensure citation of the incredible work done by
        research-based data scientists.

        Parameters:
          citation: A dictionary conforming to the [CitationModel][whyqd.models.CitationModel]. It must have an `author`
            and a `title`, even to update another field.

        Raises:
          ValueError: If there is no definition yet, or the citation is invalid.

        Examples:
          ```python
          schema.set_citation(
              citation={
                  "author": "A. N. Author",
                  "title": "A schema for urban populations",
                  "month": "feb",
                  "year": 2020,
                  "licence": "Attribution 4.0 International (CC BY 4.0)",
              }
          )
          print(schema.get_citation()["title"])
          ```

          ```text
          A schema for urban populations
          ```
        """
        if not self.model:
            raise ValueError(
                f"This {self.model_name} definition is empty, so there is nothing to cite. Set or derive it first. "
                "[whyqd:definition-empty]"
            )
        self.model.citation = self.definitions.build(kind=CitationModel, source=citation, model=self.model.citation)

    def exclude_uuid(self, *, model: BaseModel | dict) -> dict:
        """Return a definition without its UUIDs, in the current format, to compare two that differ only by them.

        Parameters:
          model: A model, or a saved definition as a dictionary, in any format whyqd reads.
        """
        formats = self.definitions.formats
        if isinstance(model, BaseModel):
            model = model.model_dump(by_alias=True, exclude_defaults=True, exclude_none=True)
        else:
            model = formats.read(source=model)
        # A time as its text, so the result serialises as JSON
        return formats.walk(
            model,
            lambda d: {k: v.isoformat() if isinstance(v, (datetime, date)) else v for k, v in d.items() if k != "uuid"},
        )

    def get_json(self, hide_uuid: bool = False, format: str | None = None) -> Json | None:
        """Return the definition as JSON, as `save` writes it.

        Parameters:
          hide_uuid: Leave out every UUID, to compare two definitions that differ only by them.
          format: The definition format. Specify `"1.x"` to share the definition with someone who has an older whyqd. By
            default, the current format.

        Returns:
          The JSON as text, or `None` if there is no definition yet.

        Raises:
          ValueError: If whyqd does not recognise `format`, or the definition contains something that format cannot.
        """
        self._refresh_model_terms()
        if not self.model:
            return None
        formats = self.definitions.formats
        return formats.dumps(formats.write(model=self.model, format=format, hide_uuid=hide_uuid))

    def save(
        self,
        directory: str | None = None,
        filename: str | None = None,
        created_by: str | None = None,
        hide_uuid: bool = False,
        format: str | None = None,
        path: Path | str | None = None,
    ) -> bool:
        """Save the definition as a JSON file, and add an entry to its version history.

        An existing file is overwritten, and a folder that does not exist is created.

        Parameters:
          directory: The folder to save in. By default, `WHYQD_DIRECTORY` if it is set, otherwise the current folder.
          filename: The file's name, to which the kind of definition is added as its ending, such as `.schema`. By
            default, the definition's `name`.
          created_by: Your name, or that of whoever changed the definition, for its version history.
          hide_uuid: Leave out every UUID.
          format: The definition format. Specify `"1.x"` to share the definition with someone who has an older whyqd. By
            default, the current format.
          path: The file to save, exactly as named, instead of `directory` and `filename`.

        Returns:
          `True` once saved.

        Raises:
          ValueError: If there is no definition to save, whyqd does not recognise `format`, or the definition contains
            something that format cannot.

        Examples:
          ```python
          schema.save(directory="definitions", created_by="A. N. Author")
          print(qd.SchemaDefinition(source="definitions/urban_population.schema").get.title)
          ```

          ```text
          Urban population
          ```
        """
        self._refresh_model_terms()
        if not self.model:
            raise ValueError(
                f"This {self.model_name} definition is empty, so there is nothing to save. Set or derive it first. "
                "[whyqd:definition-empty]"
            )
        if path is None:
            path = self.definitions.directory(directory) / self.filename(filename)
        else:
            path = self.definitions.directory(Path(path).parent) / Path(path).name
        if "version" in self.model.model_dump():
            update = VersionModel(**{"description": f"Save {self.model_name}."})
            if created_by:
                update.name = created_by
            self.model.version.append(update)
        return self.definitions.save(text=self.get_json(hide_uuid=hide_uuid, format=format), path=path)

    def filename(self, filename: str | None = None) -> str:
        """Return the name `save` uses for the definition's file, ending in its kind, such as `rates.transform`.

        Parameters:
          filename: The name, with or without the ending. By default, the definition's `name`.
        """
        if not filename:
            filename = f"{self.model.name}.{self.model_name}"
        if filename.split(".")[-1] != self.model_name:
            filename += f".{self.model_name}"
        return filename
