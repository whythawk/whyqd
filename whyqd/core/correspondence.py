# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pathlib import Path
from typing import TYPE_CHECKING

from whyqd.core.base import BaseDefinition
from whyqd.models import ChecksumModel, CorrespondenceModel, FindingModel, ReferenceModel
from whyqd.parsers.correspondence import CorrespondenceParser

if TYPE_CHECKING:
    from whyqd.core.crosswalk import CrosswalkDefinition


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

    def derive_model(
        self, *, crosswalk: CrosswalkDefinition, release: str, field: str | None = None
    ) -> list[FindingModel]:
        """Derive a correspondence from a crosswalk's own steps, so a stored crosswalk seeds one.

        Given a destination `field` citing a term list, each source label the crosswalk's `CATEGORISE` steps assign to
        one of the list's terms; without one, each source column a step maps to one destination field, as `RENAME`
        does, or a `CATEGORISE` from its source column, the destination schema the object. Each mapping keeps its
        step's reason. A step reading several columns together maps no one column, and is left out.

        Parameters:
          crosswalk: The crosswalk, its schemas read.
          release: The correspondence's version, which a citation names.
          field: A destination field citing a term list, for its terms; its columns where none.

        Raises:
          ValueError: If `field` is not a destination field citing a term list.

        Returns:
          Each step left out, as a fact naming its place and why.

        Examples:
          ```python
          import whyqd as qd

          features = qd.CorrespondenceDefinition()
          left = features.derive_model(crosswalk=crosswalk, release="2026-12", field="track_feature")
          columns = qd.CorrespondenceDefinition()
          columns.derive_model(crosswalk=crosswalk, release="2026-12")
          ```
        """
        self.model, left = self.correspondences.derive(crosswalk=crosswalk, release=release, field=field)
        return left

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
