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


class ReferenceParser:
    """Reference, hold, and find a definition another references by the checksum it pins, a term list or a correspondence:
    among those given, then among the stored copies, then, only when asked, at the reference's `source`.

    A definition's checksum is of what it says: its `definition` content without the wrangler's bookkeeping (its
    model's `BOOKKEEPING`), so two copies carry one checksum however they were named. Stored copies sit in one folder,
    `settings.WHYQD_STORE` unless another is given, each saved under its checksum and its kind's suffix, so two versions
    sit side by side and the kinds apart. A kind subclasses this, naming its model, suffix, and noun.

    Examples:
      ```python
      from whyqd.parsers.termlist import TermListParser

      lists = TermListParser()
      reference = lists.reference(model=edam_formats)
      lists.store(model=edam_formats, directory="store")
      lists.find(reference=reference, directory="store")  # the stored copy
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
        """The checksum of what the definition says, which a reference pins."""
        written = self.definitions.formats.write(model=model)
        return ChecksumModel(
            **self.definitions.formats.digest(
                content={k: v for k, v in written.items() if k not in self.KIND.BOOKKEEPING}
            )
        )

    def reference(self, *, model: BaseModel, source: str | None = None) -> ReferenceModel:
        """A reference to the definition: where it is published or kept, its release, and its checksum.

        Parameters:
          model: The definition.
          source: Where it is kept, for a private one, which has no IRI; a published one's IRI otherwise.

        Raises:
          ValueError: If it has no IRI and no `source` is given.
        """
        source = source or model.iri
        if not source:
            raise ValueError(
                (
                    f"{self.NOUN} `{model.name}` is private, with no IRI, so a reference cannot locate it. Specify its "
                    "`source`, the path to its file. [whyqd:reference-source]"
                )
            )
        return ReferenceModel(source=source, version=model.release, checksum=self.checksum(model=model))

    def folder(self, *, directory: Path | str | None = None) -> Path | None:
        """The folder of stored copies, `settings.WHYQD_STORE` where none is given; `None` where neither names one."""
        named = directory or settings.WHYQD_STORE
        return Path(named) if named else None

    def path(self, *, folder: Path, checksum: ChecksumModel) -> Path:
        return folder / f"{checksum.checksumValue}.{self.SUFFIX}"

    def store(self, *, model: BaseModel, directory: Path | str | None = None) -> Path:
        """Save a copy among the stored copies, under its checksum.

        Raises:
          ValueError: If no folder is given and `settings.WHYQD_STORE` names none.

        Returns:
          The stored copy's path.
        """
        folder = self.folder(directory=directory)
        if folder is None:
            raise ValueError(
                (
                    f"No folder is specified in which to store {self.NOUN.lower()} `{model.name}`. Specify a `directory`, "
                    "or set `WHYQD_STORE`. [whyqd:reference-folder]"
                )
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
        """The definition a reference names, by its checksum: one given, else a stored copy, else, with `fetch`, the whyqd
        definition at the reference's `source`, held once fetched where a folder is named. A publisher's own file is
        never read here: import it first.

        Parameters:
          reference: The reference, with its checksum.
          given: Definitions to look among first.
          directory: The folder of stored copies, where it is not `settings.WHYQD_STORE`.
          fetch: Fetch it where none given or stored matches. Off unless asked, so no network is reached unasked.

        Raises:
          ValueError: If one found differs from the checksum referenced, or none is found.
        """
        given = list(given)
        for model in given:
            if self.checksum(model=model) == reference.checksum:
                return model
        folder = self.folder(directory=directory)
        held = self.path(folder=folder, checksum=reference.checksum) if folder else None
        if held is not None and held.exists():
            return self.matching(model=self.load(path=held), reference=reference, where=f"stored at `{held}`")
        if fetch:
            with tempfile.TemporaryDirectory() as temporary:
                path = self.location.download(source=reference.source, directory=temporary)
                model = self.matching(model=self.load(path=path), reference=reference, where="fetched")
            if folder is not None:
                self.store(model=model, directory=folder)
            return model
        for model in given:
            if (model.iri, model.release) == (reference.source, reference.version):
                self.matching(model=model, reference=reference, where="given")
        raise ValueError(
            (
                f"{self.NOUN} `{reference.source}`, version `{reference.version}`, is neither specified nor stored. "
                "Specify it, store it, or request that it is fetched. [whyqd:reference-missing]"
            )
        )

    def load(self, *, path: Path) -> BaseModel:
        return self.definitions.build(kind=self.KIND, source=path)

    def matching(self, *, model: BaseModel, reference: ReferenceModel, where: str) -> BaseModel:
        """The definition, if its checksum is the one referenced.

        Raises:
          ValueError: If it differs, the definition having changed since it was referenced.
        """
        if self.checksum(model=model) != reference.checksum:
            raise ValueError(
                (
                    f"{self.NOUN} `{reference.source}`, version `{reference.version}`, {where}, is not the copy "
                    "referenced: its checksum differs. Find the copy referenced, or reference this one. "
                    "[whyqd:reference-changed]"
                )
            )
        return model
