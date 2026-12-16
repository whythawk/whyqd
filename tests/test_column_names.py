# SPDX-License-Identifier: BSD-3-Clause
"""Column names a script can name: every name the read gives resolves, in any script, to its own field.

The script parser never sees the file. It resolves each quoted term against the schemas, so the read must give names
that are exact (nothing trimmed or joined), unique, and clear of the row key, and the parser must resolve any such name.
"""

import json
from pathlib import Path

import pytest

import whyqd as qd
from whyqd.sources.datasource import DataSourceParser
from whyqd.sources.row_key import RowKeyParser

LAYOUTS = Path(__file__).resolve().parent / "data" / "synthetic-layouts"
HOSTILE = json.loads((LAYOUTS / "answer-key.json").read_text(encoding="utf-8"))["csv"]["hostile-headers.csv"]
NAMES = HOSTILE["names"]
# Each holds a mark of the script grammar itself, which no reader gives but a schema may declare
GRAMMAR = ["Code::Local", "Low < High", "High > Low"]


def crosswalk() -> qd.CrosswalkDefinition:
    source = qd.SchemaDefinition()
    source.set(schema={"name": "hostile"})
    source.fields.add_multi(
        terms=[
            {"name": n, "type": "string", "constraints": {"category": [{"name": "v00"}]}} for n in [*NAMES, *GRAMMAR]
        ]
    )
    destination = qd.SchemaDefinition()
    destination.set(schema={"name": "destination"})
    destination.fields.add_multi(
        terms=[
            {"name": "target", "type": "string"},
            {"name": "other", "type": "string"},
            {"name": "flag", "type": "boolean"},
        ]
    )
    definition = qd.CrosswalkDefinition()
    definition.set(crosswalk={"name": "hostile"}, schema_source=source, schema_destination=destination)
    return definition


def first_field(source):
    while isinstance(source, list):
        source = next(s for s in source if s)
    return source


def scripts(name: str) -> list[pytest.param]:
    term = f"'{name}'"
    return [
        pytest.param(name, f"RENAME > 'target' < [{term}]", id=f"rename-{name!r}"),
        pytest.param(name, f"UNITE > 'target' < ', '::[{term}, 'Rate Relief']", id=f"unite-{name!r}"),
        pytest.param(name, f"SEPARATE > ['target', 'other'] < ';;'::[{term}]", id=f"separate-{name!r}"),
        pytest.param(name, f"CATEGORISE > 'flag'::True < {term}::['v00']", id=f"categorise-{name!r}"),
        pytest.param(name, f"PIVOT_CATEGORIES > 'target' < {term}::[0]", id=f"pivot-categories-{name!r}"),
    ]


class TestColumnNames:
    @pytest.mark.parametrize("name, script", [p for n in [*NAMES, *GRAMMAR] for p in scripts(n)])
    def test_every_name_resolves_to_its_field(self, name, script):
        definition = crosswalk()
        action = definition.actions.parse(script=script)
        assert first_field(action.source).uuid == definition.schema_source.fields.get(name=name).uuid

    @pytest.mark.parametrize("name", ["Out::Local", "Out < High", "Out > Low"])
    def test_every_name_resolves_as_a_destination(self, name):
        definition = crosswalk()
        definition.schema_destination.fields.add(term={"name": name, "type": "string"})
        for script in (f"RENAME > '{name}' < ['Rate']", f"UNITE > '{name}' < ', '::['Rate', 'Rate Relief']"):
            action = definition.actions.parse(script=script)
            destination = action.destination[0] if isinstance(action.destination, list) else action.destination
            assert destination.uuid == definition.schema_destination.fields.get(name=name).uuid

    @pytest.mark.parametrize("separator", [", ", "Rate"])
    def test_a_morph_keeps_its_parameter(self, separator):
        script = f"UNITE > 'target' < '{separator}'::['Code::Local', 'Rate Relief']"
        assert crosswalk().actions.parse(script=script).source_param == separator

    def test_names_are_unique_and_clear_of_the_row_key(self):
        row_key = RowKeyParser()
        assert len(set(NAMES)) == len(NAMES)
        assert not any(row_key.is_part(n) for n in NAMES)

    def test_read_gives_every_name_exactly(self):
        datasource = qd.DataSourceDefinition()
        datasource.derive_model(source=LAYOUTS / "hostile-headers.csv", mimetype="CSV")
        assert datasource.get.dialect is not None
        assert [c.name for c in datasource.get.columns] == NAMES
        df = DataSourceParser().get(source=datasource.get)
        assert [c for c in df.columns if c != RowKeyParser.ROW] == NAMES
        assert df[RowKeyParser.ROW].to_list() == list(range(len(HOSTILE["rows"])))
        assert [list(row) for row in df.select(NAMES).rows()] == HOSTILE["rows"]
