# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations

from whyqd.models import CorrespondenceModel
from whyqd.parsers.cited import CitedParser


class CorrespondenceParser(CitedParser):
    """Find the correspondence a step cites, by the checksum it pins, as `CitedParser` finds any cited definition.

    Examples:
      ```python
      from whyqd.parsers.correspondence import CorrespondenceParser

      correspondences = CorrespondenceParser()
      reference = correspondences.cite(model=features, source="correspondences/features.correspondence")
      correspondences.hold(model=features, directory="held")
      correspondences.find(reference=reference, directory="held")  # the held copy
      ```
    """

    KIND = CorrespondenceModel
    SUFFIX = "correspondence"
    NOUN = "Correspondence"
