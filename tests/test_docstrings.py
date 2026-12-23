# SPDX-License-Identifier: BSD-3-Clause
"""Every example in the docstrings of the classes named in `CLASSES` is run as the API reference prints it: after its
class's own example, in a folder of its own, and each `text` block compared with what the code before it printed. An
action's examples are each two tables with scripts between them: the scripts must produce the second from the first.
Every value of a type in `whyqd.dtypes` must be described."""

import ast
import contextlib
import csv
import inspect
import io
import re
import textwrap
from enum import Enum

import pytest

from tests.test_pages import DATA, WORLD_BANK, Block, following, same
from whyqd import (
    CorrespondenceDefinition,
    CrosswalkDefinition,
    DataSourceDefinition,
    SchemaDefinition,
    TermListDefinition,
    TransformDefinition,
    dtypes,
)
from whyqd.core.base import BaseDefinition
from whyqd.crud import CRUDAction, CRUDField
from whyqd.crud.base import CRUDBase
from whyqd.crosswalk.actions import actions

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


@pytest.mark.parametrize(
    "kind", [kind for kind in vars(dtypes).values() if isinstance(kind, type) and issubclass(kind, Enum)]
)
def test_every_value_of_a_type_is_described(kind):
    described = getattr(kind, "DESCRIPTIONS", {})
    assert [v.value for v in kind if v.value not in described and f"`{v.value}`" not in inspect.getdoc(kind)] == []


# The type of each destination field that is not text
TYPES = {"amounts": "list", "balance": "number", "population": "integer", "reliefs": "list"}


def tables(documented) -> list[list[list[str]]]:
    """Each table in a docstring, as rows of cells, its header first."""
    found, rows = [], []
    for line in [*inspect.getdoc(documented).splitlines(), ""]:
        if line.strip().startswith("|"):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
        elif rows:
            found.append([rows[0], *rows[2:]])
            rows = []
    return found


def categories(rows: list[list[str]], column: int) -> list[str]:
    """The terms in a table's column, a list's items among them."""
    cells = [row[column] for row in rows[1:]]
    terms = [term for cell in cells for term in (ast.literal_eval(cell) if cell.startswith("[") else [cell])]
    return list(dict.fromkeys(term for term in terms if term))


def examples(name: str) -> list:
    """Each of an action's examples: its source table, its scripts, and its destination table."""
    found = tables(actions[name])
    scripts = [block for block in blocks(actions[name]) if block.language == "text"]
    return [
        pytest.param(name, before, block, after, id=f"{name}-{i}")
        for i, (before, block, after) in enumerate(zip(found[::2], scripts, found[1::2], strict=True), start=1)
    ]


@pytest.mark.parametrize(
    ("name", "before", "scripts", "after"), [example for name in actions for example in examples(name)]
)
def test_an_actions_scripts_produce_its_destination_table(name, before, scripts, after, tmp_path):
    with open(tmp_path / "source.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(before)
    datasource = DataSourceDefinition()
    datasource.derive_model(source=tmp_path / "source.csv", mimetype="csv")
    schema_source = SchemaDefinition()
    schema_source.derive_model(data=datasource.get)
    schema_destination = SchemaDefinition()
    schema_destination.fields.add_multi(terms=[{"name": f, "type": TYPES.get(f, "string")} for f in after[0]])
    if name == "CATEGORISE":
        for schema, rows in ((schema_source, before), (schema_destination, after)):
            for i, field in enumerate(rows[0]):
                schema.fields.set_categories(name=field, terms=categories(rows, i))
    crosswalk = CrosswalkDefinition(schema_source=schema_source, schema_destination=schema_destination)
    crosswalk.actions.add_multi(terms=scripts.text.splitlines())
    transform = TransformDefinition(crosswalk=crosswalk, data_source=datasource.get)
    transform.process()
    rows = [["" if cell is None else str(cell) for cell in row] for row in transform.data.iter_rows()]
    assert [transform.data.columns, *rows] == after
