# SPDX-License-Identifier: BSD-3-Clause
from pathlib import Path

from whyqd.config.settings import settings
from whyqd.core.schema import SchemaDefinition
from whyqd.core.datasource import DataSourceDefinition
from whyqd.core.crosswalk import CrosswalkDefinition
from whyqd.core.transform import ConformanceError, TransformDefinition
from whyqd.core.termlist import TermListDefinition
from whyqd.core.correspondence import CorrespondenceDefinition

__version__ = (Path(__file__).resolve().parent / "VERSION").read_text(encoding=settings.FILE_ENCODING)
del Path, settings

__all__ = [
    "ConformanceError",
    "CorrespondenceDefinition",
    "CrosswalkDefinition",
    "DataSourceDefinition",
    "SchemaDefinition",
    "TermListDefinition",
    "TransformDefinition",
    "__version__",
]
