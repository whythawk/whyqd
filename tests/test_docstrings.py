# SPDX-License-Identifier: BSD-3-Clause
"""Every example in the docstrings of the classes named in `CLASSES` is run as the API reference prints it: after its
class's own example, in a folder of its own, and each `text` block compared with what the code before it printed."""

import contextlib
import inspect
import io
import re
import textwrap

import pytest

from tests.test_pages import DATA, WORLD_BANK, Block, following, same
from whyqd import (
    CorrespondenceDefinition,
    CrosswalkDefinition,
    DataSourceDefinition,
    SchemaDefinition,
    TermListDefinition,
    TransformDefinition,
)
from whyqd.core.base import BaseDefinition
from whyqd.crud import CRUDAction, CRUDField
from whyqd.crud.base import CRUDBase

FILES = {"world_bank.xlsx": WORLD_BANK, "edam-1.25.owl": DATA / "term-lists" / "edam-1.25.owl"}
# Each class, and the one whose example precedes its methods'
CLASSES = {
    BaseDefinition: SchemaDefinition,
    CRUDBase: CRUDField,
    DataSourceDefinition: DataSourceDefinition,
    SchemaDefinition: SchemaDefinition,
    CRUDField: CRUDField,
    TermListDefinition: TermListDefinition,
    CorrespondenceDefinition: CorrespondenceDefinition,
    CrosswalkDefinition: CrosswalkDefinition,
    CRUDAction: CRUDAction,
    TransformDefinition: TransformDefinition,
}
FENCE = re.compile(r"^ *```(?P<language>\w+)\n(?P<text>.*?)^ *```$", re.MULTILINE | re.DOTALL)
EXAMPLES = [
    pytest.param(first, member, id=f"{kind.__name__}.{name}")
    for kind, first in CLASSES.items()
    for name, member in vars(kind).items()
    if not name.startswith("_") and "```python" in (inspect.getdoc(member) or "")
]


def blocks(documented) -> list[Block]:
    return [
        Block(match["language"], None, textwrap.dedent(match["text"]))
        for match in FENCE.finditer(inspect.getdoc(documented) or "")
    ]


@pytest.mark.parametrize(("first", "member"), EXAMPLES)
def test_the_example_prints_what_it_shows(first, member, tmp_path, monkeypatch):
    for file, source in FILES.items():
        (tmp_path / file).write_bytes(source.read_bytes())
    monkeypatch.chdir(tmp_path)
    names = {}
    for block, shown in [*following(blocks(first)), *following(blocks(member))]:
        assert block.language == "python", block.text
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            exec(compile(block.text, first.__name__, "exec"), names)
        assert shown is None or same(shown, output.getvalue()), f"{block.text}\nprinted:\n{output.getvalue()}"
