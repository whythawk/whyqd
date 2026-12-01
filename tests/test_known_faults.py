# SPDX-License-Identifier: BSD-3-Clause
"""Faults whyqd is known to have, each pinned as a strict expected failure.

Each test states the behaviour whyqd should have and fails today, for the reason given in `raises`. The change that
fixes a fault makes its test pass, which a strict mark reports as a failure until the mark is removed; a test failing
for any other reason is reported too.
"""

import json
from pathlib import Path

import pandas as pd
import pytest

from whyqd.crosswalk.actions.categorise import Action as Categorise
from whyqd.crosswalk.actions.pivot_categories import Action as PivotCategories
from whyqd.crosswalk.actions.pivot_longer import Action as PivotLonger
from whyqd.crosswalk.actions.separate import Action as Separate
from whyqd.models import CategoryModel, CategoryStepModel, FieldModel, MorphStepModel, SchemaStepModel

DATA = Path(__file__).resolve().parent / "data"
TYPING = json.loads((DATA / "synthetic-typing" / "typing-key.json").read_text(encoding="utf-8"))


class TestKnownFaults:
    def test_categorise_ignores_blank_cells(self):
        cases = TYPING["categorise"]["groups"]["string"]["cases"]
        df = pd.DataFrame({"code": [c["text"] for c in cases]})
        action = Categorise()
        step = CategoryStepModel(
            action=action.settings,
            destination=FieldModel(name="flag", type="string"),
            source=FieldModel(name="code", type="string"),
            category=CategoryModel(name="yes"),
            assigned=[CategoryModel(name=True)],
        )
        df = action.transform(df=df, step=step)
        assert [v == "yes" for v in df["flag"]] == [c["outcome"] == "present" for c in cases]

    @pytest.mark.xfail(strict=True, raises=AssertionError, reason="kept columns are ordered by a set")
    def test_pivot_longer_keeps_columns_in_source_order(self):
        kept = [f"k{i}" for i in range(8)]
        df = pd.DataFrame({**{k: ["x"] for k in kept}, "a": ["1"], "b": ["2"]})
        destination = [FieldModel(name="name", type="string"), FieldModel(name="value", type="string")]
        source = [FieldModel(name="a", type="string"), FieldModel(name="b", type="string")]
        action = PivotLonger()
        df = action.transform(
            df=df, step=SchemaStepModel(action=action.settings, destination=destination, source=source)
        )
        assert df.columns.tolist() == [*kept, "name", "value"]

    @pytest.mark.xfail(strict=True, raises=AttributeError, reason="a null in the source crashes the split")
    def test_separate_passes_nulls_through(self):
        df = pd.DataFrame({"s": ["a;b", None, "c;d"]})
        destination = [FieldModel(name="p", type="string"), FieldModel(name="q", type="string")]
        action = Separate()
        source = [FieldModel(name="s", type="string")]
        step = MorphStepModel(action=action.settings, destination=destination, source=source, source_param=";")
        df = action.transform(df=df, step=step)
        assert df[["p", "q"]].values.tolist() == [["a", "b"], [None, None], ["c", "d"]]

    @pytest.mark.xfail(strict=True, raises=KeyError, reason="a null header row raises KeyError")
    def test_pivot_categories_refuses_a_null_header(self):
        df = pd.DataFrame({"c": ["Cat1", "t2", None, "t4"]})
        action = PivotCategories()
        step = CategoryStepModel(
            action=action.settings,
            destination=FieldModel(name="cat", type="string"),
            source=FieldModel(name="c", type="string"),
            rows=[0, 2],
        )
        with pytest.raises(ValueError, match="2"):
            action.transform(df=df, step=step)
