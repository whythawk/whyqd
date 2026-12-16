# SPDX-License-Identifier: BSD-3-Clause
"""Faults whyqd has had, each test stating the behaviour it should have.

A fault not yet fixed is pinned as a strict expected failure, for the reason given in `raises`. The change that fixes it
makes its test pass, which a strict mark reports as a failure until the mark is removed; a test failing for any other
reason is reported too.
"""

import json
from pathlib import Path

import polars as pl
import pytest

from whyqd.crosswalk.actions.categorise import Action as Categorise
from whyqd.crosswalk.actions.deblank import Action as Deblank
from whyqd.crosswalk.actions.dedupe import Action as Dedupe
from whyqd.crosswalk.actions.pivot_categories import Action as PivotCategories
from whyqd.crosswalk.actions.pivot_longer import Action as PivotLonger
from whyqd.crosswalk.actions.select_newest import Action as SelectNewest
from whyqd.crosswalk.actions.select_oldest import Action as SelectOldest
from whyqd.crosswalk.actions.separate import Action as Separate
from whyqd.models import CategoryModel, CategoryScriptModel, FieldModel, MorphScriptModel, SchemaScriptModel
from whyqd.sources.row_key import RowKeyParser

DATA = Path(__file__).resolve().parent / "data"
TYPING = json.loads((DATA / "synthetic-typing" / "typing-key.json").read_text(encoding="utf-8"))


class TestKnownFaults:
    def test_dedupe_ignores_the_row_key(self):
        df = pl.DataFrame({RowKeyParser.ROW: [0, 1, 2, 3], "a": ["x", "y", "x", "z"], "b": ["1", "2", "1", "3"]})
        action = Dedupe()
        df = action.transform(df=df, script=MorphScriptModel(action=action.settings))
        assert df[RowKeyParser.ROW].to_list() == [0, 1, 3]

    def test_deblank_ignores_the_row_key(self):
        df = pl.DataFrame(
            {RowKeyParser.ROW: [0, 1, 2], "a": ["x", None, "z"], "b": ["1", None, None], "c": [None, None, None]},
            schema_overrides={"c": pl.String},
        )
        action = Deblank()
        df = action.transform(df=df, script=MorphScriptModel(action=action.settings))
        assert df[RowKeyParser.ROW].to_list() == [0, 2]
        assert df.columns == [RowKeyParser.ROW, "a", "b", "c"]

    def test_categorise_ignores_blank_cells(self):
        cases = TYPING["categorise"]["groups"]["string"]["cases"]
        df = pl.DataFrame({"code": [c["text"] for c in cases]}, schema={"code": pl.String})
        action = Categorise()
        script = CategoryScriptModel(
            action=action.settings,
            destination=FieldModel(name="flag", type="string"),
            source=FieldModel(name="code", type="string"),
            category=CategoryModel(name="yes"),
            assigned=[CategoryModel(name=True)],
        )
        df = action.transform(df=df, script=script)
        assert [v == "yes" for v in df["flag"]] == [c["outcome"] == "present" for c in cases]

    def test_pivot_longer_keeps_columns_in_source_order(self):
        kept = [f"k{i}" for i in range(8)]
        df = pl.DataFrame({**{k: ["x"] for k in kept}, "a": ["1"], "b": ["2"]})
        destination = [FieldModel(name="name", type="string"), FieldModel(name="value", type="string")]
        source = [FieldModel(name="a", type="string"), FieldModel(name="b", type="string")]
        action = PivotLonger()
        df = action.transform(
            df=df, script=SchemaScriptModel(action=action.settings, destination=destination, source=source)
        )
        assert df.columns == [*kept, "name", "value", f"{RowKeyParser.ROW}1"]

    def test_separate_passes_nulls_through(self):
        df = pl.DataFrame({"s": ["a;b", None, "c;d"]})
        destination = [FieldModel(name="p", type="string"), FieldModel(name="q", type="string")]
        action = Separate()
        source = [FieldModel(name="s", type="string")]
        script = MorphScriptModel(action=action.settings, destination=destination, source=source, source_param=";")
        df = action.transform(df=df, script=script)
        assert df.select("p", "q").rows() == [("a", "b"), (None, None), ("c", "d")]

    def test_separate_leaves_an_empty_part_blank(self):
        df = pl.DataFrame({"s": ["a;b", "c;", ";d", ";"]})
        destination = [FieldModel(name="p", type="string"), FieldModel(name="q", type="string")]
        action = Separate()
        source = [FieldModel(name="s", type="string")]
        script = MorphScriptModel(action=action.settings, destination=destination, source=source, source_param=";")
        df = action.transform(df=df, script=script)
        assert df.select("p", "q").rows() == [("a", "b"), ("c", None), (None, "d"), (None, None)]

    @pytest.mark.parametrize("by", ["..", "||"])
    def test_separate_splits_by_the_separator_as_written(self, by):
        df = pl.DataFrame({"s": [f"a{by}b", f"c{by}d", "e.f"]})
        destination = [FieldModel(name="p", type="string"), FieldModel(name="q", type="string")]
        action = Separate()
        source = [FieldModel(name="s", type="string")]
        script = MorphScriptModel(action=action.settings, destination=destination, source=source, source_param=by)
        df = action.transform(df=df, script=script)
        assert df.select("p", "q").rows() == [("a", "b"), ("c", "d"), ("e.f", None)]

    def test_pivot_categories_refuses_a_null_header(self):
        df = pl.DataFrame({RowKeyParser.ROW: [0, 1, 2, 3], "c": ["Cat1", "t2", None, "t4"]})
        action = PivotCategories()
        script = CategoryScriptModel(
            action=action.settings,
            destination=FieldModel(name="cat", type="string"),
            source=FieldModel(name="c", type="string"),
            rows=[0, 2],
        )
        with pytest.raises(ValueError, match=r"row index 2\b.*\[whyqd:pivot-header-null\]"):
            action.transform(df=df, script=script)

    @pytest.mark.parametrize(
        ("action", "chosen"),
        [(SelectNewest, ["c1", "2024-03-01", "b3"]), (SelectOldest, ["2024-01-01", "b2", "c3"])],
    )
    def test_select_by_date_compares_dates_after_a_value_that_is_its_own_date(self, action, chosen):
        df = pl.DataFrame(
            {
                "d1": ["2024-01-01", "2024-03-01", None],
                "y": ["b1", "b2", "b3"],
                "d2": ["2024-02-01", "2024-01-01", "2024-01-01"],
                "x": ["c1", "c2", "c3"],
                "d3": ["2024-03-01", "2024-02-01", "2023-01-01"],
            }
        )
        action = action()
        links = action.get_modifier(term=action.LINKS)
        d1, y, d2, x, d3 = (FieldModel(name=name, type="string") for name in ["d1", "y", "d2", "x", "d3"])
        source = [d1, links, d1, y, links, d2, x, links, d3]
        script = SchemaScriptModel(
            action=action.settings, destination=FieldModel(name="z", type="string"), source=source
        )
        assert action.transform(df=df, script=script)["z"].to_list() == chosen
