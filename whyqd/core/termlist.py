# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from pathlib import Path

from whyqd.core.base import BaseDefinition
from whyqd.models import ChecksumModel, ReferenceModel, TermListModel
from whyqd.parsers.termlist import TermListParser


class TermListDefinition(BaseDefinition):
    """One version of a list of terms a field's categories are drawn from, published or private.

    A field cites a list by its `termList`: where the list is published or kept, its release, and the checksum of the
    copy relied on. whyqd reads that copy from the lists given to it, then from those it holds, and fetches one only
    when asked; a held copy whose checksum differs from the citation is refused.

    Parameters:
      source: A path to a saved term list, or a dictionary conforming to the TermListModel.

    Examples:
      ```python
      import whyqd as qd

      formats = qd.TermListDefinition(source="edam-formats-1.25.termlist")
      formats.hold(directory="term-lists")
      field["termList"] = formats.cite()
      ```
    """

    def __init__(self, *, source: Path | str | TermListModel | dict | None = None) -> None:
        super().__init__(model_name=TermListParser.SUFFIX)
        self.lists = TermListParser()
        if source is not None:
            self.set(term_list=source)

    @property
    def get(self) -> TermListModel | None:
        """The term list's model, or `None` before one is set."""
        return self.model

    def set(self, *, term_list: Path | str | TermListModel | dict) -> None:
        """Set the term list.

        Parameters:
          term_list: A dictionary, or path to a saved term list, conforming to the TermListModel.
        """
        self.model = self.definitions.build(kind=TermListModel, source=term_list)

    @property
    def checksum(self) -> ChecksumModel:
        """The checksum of what the list says, which a citation pins."""
        return self.lists.checksum(model=self.model)

    def cite(self, *, source: str | None = None) -> ReferenceModel:
        """A citation of the list, for a field's `termList`.

        Parameters:
          source: Where a private list is kept; a published list is cited by its IRI.

        Raises:
          ValueError: If the list has no IRI and no `source` is given.
        """
        return self.lists.cite(model=self.model, source=source)

    def hold(self, *, directory: Path | str | None = None) -> Path:
        """Save a copy among the held copies, under its checksum, so a citation of it is found there.

        Parameters:
          directory: The folder of held copies, where it is not `settings.WHYQD_TERM_LISTS`.

        Raises:
          ValueError: If no folder is given and `settings.WHYQD_TERM_LISTS` names none.

        Returns:
          The held copy's path.
        """
        return self.lists.hold(model=self.model, directory=directory)
