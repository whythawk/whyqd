# SPDX-License-Identifier: BSD-3-Clause
from enum import Enum


class MimeType(str, Enum):
    """A file's format, by its media type.

    Wherever a method accepts a format, you can write its short name instead, in any case:

    - `csv`: `text/csv`
    - `xls`: `application/vnd.ms-excel`
    - `xlsx`: `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`
    - `parquet` or `prq`: `application/vnd.apache.parquet`
    - `feather` or `ftr`: `application/vnd.apache.feather`
    - `pdf`: `application/pdf`
    """

    CSV = "text/csv"
    XLS = "application/vnd.ms-excel"
    XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    PARQUET = "application/vnd.apache.parquet"
    PRQ = "application/vnd.apache.parquet"
    FEATHER = "application/vnd.apache.feather"
    FTR = "application/vnd.apache.feather"
    PDF = "application/pdf"

    @property
    def suffix(self) -> str:
        """The suffix of a file saved in this format, such as `.parquet`."""
        return f".{self.name.lower()}"

    @classmethod
    def value_of(cls, value):
        """Return the format with a short name, such as `prq`, in any case.

        Raises:
          ValueError: If no format has that name.
        """
        for k, v in cls.__members__.items():
            if k.upper() == value.upper():
                return v
        else:
            raise ValueError(f"'{cls.__name__}' enum not found for '{value}'")
