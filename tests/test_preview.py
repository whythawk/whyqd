# SPDX-License-Identifier: BSD-3-Clause
import json
import subprocess
import sys
from pathlib import Path

import pytest

import whyqd as qd
from whyqd.config.settings import settings
from whyqd.sources.row_key import RowKeyParser

FAULTS = Path(__file__).resolve().parent / "data" / "crosswalk-faults"
FIXTURE = json.loads((FAULTS / "crosswalk-faults.json").read_text(encoding="utf-8"))
SOUND = [
    "RENAME > 'label' < ['name']",
    "NEW > 'code' < ['c1']",
    "SEPARATE > ['part_a', 'part_b'] < ';'::['joined']",
    "DELETE_ROWS < [0]",
    "PIVOT_LONGER > ['quarter', 'value'] < ['q1', 'q2']",
]


def transform(scripts: list[str]) -> qd.TransformDefinition:
    crosswalk = qd.CrosswalkDefinition()
    crosswalk.set(
        crosswalk={"name": "preview"}, schema_source=FIXTURE["source"], schema_destination=FIXTURE["destination"]
    )
    crosswalk.actions.add_multi(terms=scripts)
    source = qd.DataSourceDefinition()
    source.derive_model(source=FAULTS / "faults.csv", mimetype="csv")
    return qd.TransformDefinition(crosswalk=crosswalk, data_source=source.get)


class TestPreview:
    def test_each_action_shows_the_columns_it_read_and_wrote(self):
        preview = transform(SOUND).preview()
        assert [action.action for action in preview.actions] == [0, 1, 2, 3, 4]
        first = preview.actions[0]
        assert (first.script, first.read, first.wrote) == (SOUND[0], ["name"], ["label"])
        assert first.frame.columns == [RowKeyParser.ROW, "name", "label"]
        assert first.frame["label"].to_list() == ["Ada", "Bea", "Cy", "Di", "Ed"]
        assert preview.actions[2].wrote == ["part_a", "part_b"]

    def test_a_row_level_action_shows_the_rows_it_leaves(self):
        preview = transform(SOUND).preview()
        rows = preview.actions[3]
        assert (rows.height, rows.frame[RowKeyParser.ROW].to_list()) == (4, [1, 2, 3, 4])

    def test_each_frame_holds_the_first_rows_only(self):
        preview = transform(SOUND).preview(rows=2)
        assert all(action.frame.height <= 2 for action in preview.actions)
        assert preview.actions[4].height == 8

    def test_the_conformed_table_is_what_a_run_builds(self):
        built = transform(SOUND)
        preview = built.preview(rows=settings.PREVIEW_ROWS)
        built.process()
        assert preview.conformed.equals(built.data.head(settings.PREVIEW_ROWS))
        assert preview.refusal is None and preview.report is not None

    def test_it_builds_and_changes_nothing(self):
        built = transform(SOUND)
        built.preview()
        assert built.data is None and built.report is None

    def test_a_refusal_at_the_run_shows_the_actions_before_it(self):
        scripts = ["RENAME > 'label' < ['name']", "NEW > 'code' < ['c1']", "SEPARATE > ['part_a'] < ';'::['joined']"]
        preview = transform(scripts).preview()
        assert [action.action for action in preview.actions] == [0, 1]
        assert (preview.refusal.action, preview.refusal.code) == (2, "separate-parts")
        assert preview.conformed is None

    def test_a_fault_of_the_whole_crosswalk_is_refused_first(self):
        with pytest.raises(ValueError, match=r"\[whyqd:crosswalk-required\]"):
            transform(["RENAME > 'label' < ['name']"]).preview()

    def test_importing_whyqd_loads_no_engine(self):
        script = "import sys, whyqd\nfrom whyqd.models import PreviewModel\nprint('polars' in sys.modules)\n"
        result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True)
        assert result.stdout.strip() == "False"
