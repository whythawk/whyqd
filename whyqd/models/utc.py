# SPDX-License-Identifier: BSD-3-Clause
from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator


class UtcParser:
    """Create and convert the times a definition records, which are in UTC.

    Examples:
      ```python
      from whyqd.models.utc import UtcParser

      UtcParser().now()  # datetime(2026, 10, 26, 12, 0, tzinfo=timezone.utc)
      ```

    """

    def now(self) -> datetime:
        """Return the time now, in UTC."""
        return datetime.now(timezone.utc)

    def read(self, value: datetime) -> datetime:
        """Return a time in UTC. One without a time zone is already in UTC, as 1.x saved its times."""
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


UtcTime = Annotated[datetime, AfterValidator(UtcParser().read)]
