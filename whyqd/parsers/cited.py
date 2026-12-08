# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel

from whyqd.config.settings import settings
from whyqd.models import ChecksumModel, ReferenceModel
from whyqd.parsers.definition import DefinitionParser
from whyqd.sources.location import LocationParser


class CitedParser:
    """Cite, hold, and find a definition another cites by the checksum it pins, a term list or a correspondence:
    among those given, then among the copies held, then, only when asked, at the citation's `source`.

    A definition's checksum is of what it says: its `definition` content without the wrangler's bookkeeping (its
    model's `BOOKKEEPING`), so two copies carry one checksum however they were named. Held copies sit in one folder,
    `settings.WHYQD_HELD` unless another is given, each saved under its checksum and its kind's suffix, so two versions
    sit side by side and the kinds apart. A kind subclasses this, naming its model, suffix, and noun.

    Examples:
      ```python
      from whyqd.parsers.termlist import TermListParser

      lists = TermListParser()
      reference = lists.cite(model=edam_formats)
      lists.hold(model=edam_formats, directory="held")
      lists.find(reference=reference, directory="held")  # the held copy
      ```
    """

    KIND: ClassVar[type[BaseModel]]
    SUFFIX: ClassVar[str]
    # The kind as a message names it, at the start of a sentence
    NOUN: ClassVar[str]

    def __init__(self) -> None:
        self.definitions = DefinitionParser()
        self.location = LocationParser()

    def checksum(self, *, model: BaseModel) -> ChecksumModel:
        """The checksum of what the definition says, which a citation pins."""
        written = self.definitions.formats.write(model=model)
        return ChecksumModel(
            **self.definitions.formats.digest(
                content={k: v for k, v in written.items() if k not in self.KIND.BOOKKEEPING}
            )
        )

    def cite(self, *, model: BaseModel, source: str | None = None) -> ReferenceModel:
        """A citation of the definition: where it is published or kept, its release, and its checksum.

        Parameters:
          model: The definition.
          source: Where it is kept, for a private one, which has no IRI; a published one's IRI otherwise.

        Raises:
          ValueError: If it has no IRI and no `source` is given.
        """
        source = source or model.iri
        if not source:
            raise ValueError(
                f"{self.NOUN} `{model.name}` is private, with no IRI, so a citation cannot say where it is. Give its "
                "`source`, the path where it is kept. [whyqd:cited-source]"
            )
        return ReferenceModel(source=source, version=model.release, checksum=self.checksum(model=model))

    def folder(self, *, directory: Path | str | None = None) -> Path | None:
        """The folder of held copies, `settings.WHYQD_HELD` where none is given; `None` where neither names one."""
        named = directory or settings.WHYQD_HELD
        return Path(named) if named else None

    def path(self, *, folder: Path, checksum: ChecksumModel) -> Path:
        return folder / f"{checksum.checksumValue}.{self.SUFFIX}"

    def hold(self, *, model: BaseModel, directory: Path | str | None = None) -> Path:
        """Save a copy among the held copies, under its checksum.

        Raises:
          ValueError: If no folder is given and `settings.WHYQD_HELD` names none.

        Returns:
          The held copy's path.
        """
        folder = self.folder(directory=directory)
        if folder is None:
            raise ValueError(
                f"No folder is named to hold {self.NOUN.lower()} `{model.name}`. Give a `directory`, or set "
                "`WHYQD_HELD`. [whyqd:cited-folder]"
            )
        folder.mkdir(parents=True, exist_ok=True)
        path = self.path(folder=folder, checksum=self.checksum(model=model))
        formats = self.definitions.formats
        self.definitions.save(text=formats.dumps(formats.write(model=model)), path=path)
        return path

    def find(
        self,
        *,
        reference: ReferenceModel,
        given: Iterable[BaseModel] = (),
        directory: Path | str | None = None,
        fetch: bool = False,
    ) -> BaseModel:
        """The definition a citation names, by its checksum: one given, else a held copy, else, with `fetch`, the whyqd
        definition at the citation's `source`, held once fetched where a folder is named. A publisher's own file is
        never read here: import it first.

        Parameters:
          reference: The citation, with its checksum.
          given: Definitions to look among first.
          directory: The folder of held copies, where it is not `settings.WHYQD_HELD`.
          fetch: Fetch it where none given or held matches. Off unless asked, so no network is reached unasked.

        Raises:
          ValueError: If one found differs from the checksum cited, or none is found.
        """
        given = list(given)
        for model in given:
            if self.checksum(model=model) == reference.checksum:
                return model
        folder = self.folder(directory=directory)
        held = self.path(folder=folder, checksum=reference.checksum) if folder else None
        if held is not None and held.exists():
            return self.matching(model=self.load(path=held), reference=reference, where=f"held at `{held}`")
        if fetch:
            with tempfile.TemporaryDirectory() as temporary:
                path = self.location.download(source=reference.source, directory=temporary)
                model = self.matching(model=self.load(path=path), reference=reference, where="fetched")
            if folder is not None:
                self.hold(model=model, directory=folder)
            return model
        for model in given:
            if (model.iri, model.release) == (reference.source, reference.version):
                self.matching(model=model, reference=reference, where="given")
        raise ValueError(
            f"{self.NOUN} `{reference.source}`, version `{reference.version}`, is neither given nor held. Give it, hold "
            "it, or fetch it with `fetch=True`. [whyqd:cited-missing]"
        )

    def load(self, *, path: Path) -> BaseModel:
        return self.definitions.build(kind=self.KIND, source=path)

    def matching(self, *, model: BaseModel, reference: ReferenceModel, where: str) -> BaseModel:
        """The definition, if its checksum is the one cited.

        Raises:
          ValueError: If it differs, the definition having changed since it was cited.
        """
        if self.checksum(model=model) != reference.checksum:
            raise ValueError(
                f"{self.NOUN} `{reference.source}`, version `{reference.version}`, {where}, is not the copy cited: its "
                "checksum differs. Find the copy cited, or cite this one. [whyqd:cited-changed]"
            )
        return model
