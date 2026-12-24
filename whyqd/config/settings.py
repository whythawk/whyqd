# SPDX-License-Identifier: BSD-3-Clause
from typing import ClassVar, NamedTuple

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Encoding(NamedTuple):
    """An encoding a dialect may declare: the Python codec that decodes it, and the labels that name it."""

    codec: str
    labels: tuple[str, ...]


class Settings(BaseSettings):
    # Every setting read from the environment or a `.env` file is named with it
    PREFIX: ClassVar[str] = "WHYQD_"
    WHYQD_DIRECTORY: str = ""
    # Where stored copies of referenced definitions, term lists and correspondences, are kept, each under its checksum; none
    # where empty
    WHYQD_STORE: str = ""
    WHYQD_DEFAULT_MIMETYPE: str = "application/vnd.apache.parquet"
    # Fixed by the code, so no environment variable reaches them: a whyqd told it reads a format it has no code for
    # would drop that format's keys, and a renamed algorithm would stop every stored checksum verifying
    FORMAT_1X: ClassVar[str] = "1.x"
    FORMAT_CURRENT: ClassVar[str] = "2.0"
    FORMAT_VERSIONS: ClassVar[tuple[str, ...]] = (FORMAT_1X, FORMAT_CURRENT)
    CHECKSUM_ALGORITHM: ClassVar[str] = "BLAKE2b-512"
    # ISO 8601's mark of a time in UTC, which whyqd's saved times carry and a cell's may
    UTC_DESIGNATOR: ClassVar[str] = "Z"
    # A release's page on PyPI, as its JSON API gives `release_url`: the software agent a transform's provenance names
    RELEASE_PAGE: ClassVar[str] = "https://pypi.org/project/whyqd/{version}/"
    # CSV on the Web's built-in datatype for each Polars type an output column holds, by the type's name, so a CSV's
    # metadata says what its text is; any other is described as text
    CSVW_DATATYPES: ClassVar[dict[str, str]] = {
        "String": "string",
        **{
            name: "integer"
            for name in ("Int8", "Int16", "Int32", "Int64", "Int128", "UInt8", "UInt16", "UInt32", "UInt64")
        },
        "Float32": "number",
        "Float64": "number",
        "Decimal": "decimal",
        "Boolean": "boolean",
        "Date": "date",
        "Datetime": "datetime",
        "Time": "time",
        "Duration": "duration",
    }
    # What a report shows, so the same file gives the same report anywhere: its places named in a finding, and its
    # preview's rows from the top and the end, the length of a cell, and the length of a line
    REPORT_PLACES: ClassVar[int] = 100
    # The most terms an error lists of those a field has: every one of so few, and of more the nearest to the one named
    REPORT_TERMS: ClassVar[int] = 10
    # The values a finding quotes from a column to show what it contains, the most frequent first, where it has many
    REPORT_EXAMPLES: ClassVar[int] = 5
    REPORT_PREVIEW_HEAD: ClassVar[int] = 15
    REPORT_PREVIEW_TAIL: ClassVar[int] = 5
    REPORT_CELL_WIDTH: ClassVar[int] = 40
    REPORT_LINE_WIDTH: ClassVar[int] = 160
    # The rows a transform's preview shows after each action, so a script is read on a few rows, the same each time
    PREVIEW_ROWS: ClassVar[int] = 10
    # The lines a proposed delimiter is judged on, and the encodings a proposal chooses among, from `ENCODINGS` below:
    # unconstrained, detection misreads small files, and UTF-16 is read by its byte-order mark alone
    REPORT_SAMPLE_LINES: ClassVar[int] = 1000
    # The encoding a dialect holds when none is declared, and the one a read falls back to, which decodes any byte
    ENCODING_DEFAULT: ClassVar[str] = "utf-8"
    ENCODING_FALLBACK: ClassVar[str] = "windows-1252"
    ENCODING_SHORTLIST: ClassVar[tuple[str, ...]] = (ENCODING_DEFAULT, ENCODING_FALLBACK, "macintosh")
    # The encodings a dialect may declare, by the WHATWG Encoding Standard's name in lower case, each with its labels
    # (https://encoding.spec.whatwg.org/#names-and-labels) and the Python codec that decodes it as the standard does
    ENCODINGS: ClassVar[dict[str, Encoding]] = {
        "utf-8": Encoding(
            codec="utf-8",
            labels=("unicode-1-1-utf-8", "unicode11utf8", "unicode20utf8", "utf-8", "utf8", "x-unicode20utf8"),
        ),
        "utf-16le": Encoding(
            codec="utf-16-le",
            labels=("csunicode", "iso-10646-ucs-2", "ucs-2", "unicode", "unicodefeff", "utf-16", "utf-16le"),
        ),
        "utf-16be": Encoding(codec="utf-16-be", labels=("unicodefffe", "utf-16be")),
        "windows-1252": Encoding(
            codec="cp1252",
            labels=(
                "ansi_x3.4-1968",
                "ascii",
                "cp1252",
                "cp819",
                "csisolatin1",
                "ibm819",
                "iso-8859-1",
                "iso-ir-100",
                "iso8859-1",
                "iso88591",
                "iso_8859-1",
                "iso_8859-1:1987",
                "l1",
                "latin1",
                "us-ascii",
                "windows-1252",
                "x-cp1252",
            ),
        ),
        "macintosh": Encoding(codec="mac_roman", labels=("csmacintosh", "mac", "macintosh", "x-mac-roman")),
    }
    # whyqd's own files: its definitions, their JSON Schemas, its names, its version, and this file's `.env`
    FILE_ENCODING: ClassVar[str] = "utf-8"
    model_config = SettingsConfigDict(case_sensitive=True, env_file=".env", env_file_encoding=FILE_ENCODING)

    @model_validator(mode="before")
    @classmethod
    def ignore_other_applications(cls, values: dict) -> dict:
        """Drop each setting without whyqd's prefix, which a `.env` file shared with another application contains. An
        unknown setting with the prefix is still an error, since it is misspelt or no longer exists."""
        return {name: value for name, value in values.items() if name.startswith(cls.PREFIX)}


settings = Settings()
