# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pathlib import Path

from whyqd.core.base import BaseDefinition
from whyqd.models import ChecksumModel, CorrespondenceModel, ReferenceModel
from whyqd.parsers.correspondence import CorrespondenceParser


class CorrespondenceDefinition(BaseDefinition):
    """One version of a correspondence: a source's labels, or one list's terms, mapped onto a term list's terms or a
    destination schema's fields, each mapping with its reason, in the shape of an SSSOM mapping set.

    A `CATEGORISE` step cites a correspondence by its `correspondence`: where it is published or kept, its release, and
    the checksum of the copy relied on. whyqd reads that copy from those given to it, then from those it holds, and
    fetches one only when asked; a held copy whose checksum differs from the citation is refused.

    Parameters:
      source: A path to a saved correspondence, or a dictionary conforming to the CorrespondenceModel.

    Examples:
      ```python
      import whyqd as qd

      features = qd.CorrespondenceDefinition(source="lab-features-2026-12.correspondence")
      features.hold(directory="held")
      step["correspondence"] = features.cite(source="correspondences/lab-features.correspondence")
      ```
    """

    def __init__(self, *, source: Path | str | CorrespondenceModel | dict | None = None) -> None:
        super().__init__(model_name=CorrespondenceParser.SUFFIX)
        self.correspondences = CorrespondenceParser()
        if source is not None:
            self.set(correspondence=source)

    @property
    def get(self) -> CorrespondenceModel | None:
        """The correspondence's model, or `None` before one is set."""
        return self.model

    def set(self, *, correspondence: Path | str | CorrespondenceModel | dict) -> None:
        """Set the correspondence.

        Parameters:
          correspondence: A dictionary, or path to a saved correspondence, conforming to the CorrespondenceModel.
        """
        self.model = self.definitions.build(kind=CorrespondenceModel, source=correspondence)

    @property
    def checksum(self) -> ChecksumModel:
        """The checksum of what the correspondence says, which a citation pins."""
        return self.correspondences.checksum(model=self.model)

    def cite(self, *, source: str | None = None) -> ReferenceModel:
        """A citation of the correspondence, for a step's `correspondence`.

        Parameters:
          source: Where a private correspondence is kept; a published one is cited by its IRI.

        Raises:
          ValueError: If it has no IRI and no `source` is given.
        """
        return self.correspondences.cite(model=self.model, source=source)

    def hold(self, *, directory: Path | str | None = None) -> Path:
        """Save a copy among the held copies, under its checksum, so a citation of it is found there.

        Parameters:
          directory: The folder of held copies, where it is not `settings.WHYQD_HELD`.

        Raises:
          ValueError: If no folder is given and `settings.WHYQD_HELD` names none.

        Returns:
          The held copy's path.
        """
        return self.correspondences.hold(model=self.model, directory=directory)
