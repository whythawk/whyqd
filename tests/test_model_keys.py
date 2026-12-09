# SPDX-License-Identifier: BSD-3-Clause
"""Each list of a model's keys held apart from the model names only keys the model has, so renaming a key fails here
rather than leaving the list to match nothing."""

import inspect
import json
from pathlib import Path

import pytest
from pydantic import BaseModel

import whyqd
import whyqd.models
from whyqd.models import (
    CategoryModel,
    ConstraintsModel,
    CorrespondenceModel,
    CrosswalkModel,
    DialectModel,
    MappingModel,
    RulesModel,
    SchemaModel,
)
from whyqd.parsers.format import FormatParser
from whyqd.sources.csv import CsvParser
from whyqd.sources.diagnosis import DiagnosisParser
from whyqd.sources.pdf import PdfParser

FORMATS = Path(whyqd.__file__).parent / "formats"


def keys(model: type[BaseModel]) -> set[str]:
    """A model's keys as a definition saves them: each field's alias, else its name."""
    return {field.alias or name for name, field in model.model_fields.items()}


def every_key() -> set[str]:
    """The keys of every model whyqd defines."""
    found = set()
    for _, model in inspect.getmembers(whyqd.models, inspect.isclass):
        if issubclass(model, BaseModel):
            found |= keys(model)
    return found


@pytest.mark.parametrize(
    "listed, model",
    [
        pytest.param(FormatParser.SCHEMAS, CrosswalkModel, id="FormatParser.SCHEMAS"),
        pytest.param(FormatParser.TEXTS, SchemaModel, id="FormatParser.TEXTS"),
        pytest.param(FormatParser.TEXTS, CategoryModel, id="FormatParser.TEXTS on a category"),
        pytest.param(FormatParser.LENGTHS.keys(), ConstraintsModel, id="FormatParser.LENGTHS keys"),
        pytest.param(FormatParser.LENGTHS.values(), ConstraintsModel, id="FormatParser.LENGTHS values"),
        pytest.param(CategoryModel.IDENTITY, CategoryModel, id="CategoryModel.IDENTITY"),
        pytest.param(CorrespondenceModel.BOOKKEEPING, CorrespondenceModel, id="CorrespondenceModel.BOOKKEEPING"),
        pytest.param(MappingModel.CODES.keys(), MappingModel, id="MappingModel.CODES keys"),
        pytest.param(MappingModel.CODES.values(), MappingModel, id="MappingModel.CODES values"),
        pytest.param([k for side in MappingModel.SIDES for k in side], MappingModel, id="MappingModel.SIDES"),
        pytest.param(RulesModel.NUMBER, RulesModel, id="RulesModel.NUMBER"),
        pytest.param(RulesModel.UNWHOLE, RulesModel, id="RulesModel.UNWHOLE"),
        pytest.param(RulesModel.TEMPORAL, RulesModel, id="RulesModel.TEMPORAL"),
        pytest.param(RulesModel.PATTERNED, RulesModel, id="RulesModel.PATTERNED"),
        pytest.param(CsvParser.DIALECT, DialectModel, id="CsvParser.DIALECT"),
        pytest.param(PdfParser.DIALECT, DialectModel, id="PdfParser.DIALECT"),
        pytest.param(DiagnosisParser.TABLE, DialectModel, id="DiagnosisParser.TABLE"),
        pytest.param(DiagnosisParser.SETTLED, DialectModel, id="DiagnosisParser.SETTLED"),
    ],
)
def test_a_list_names_its_models_keys(listed, model):
    assert set(listed) <= keys(model)


def test_an_embedded_schemas_unhashed_keys():
    """Its own `checksums` aside, which `FormatParser.name_schema` writes, each is a schema's key."""
    assert set(FormatParser.UNHASHED) - {"checksums"} <= keys(SchemaModel)


def test_each_key_new_in_2_0_is_a_models():
    assert set(FormatParser.NEW) <= every_key()


def test_each_key_new_in_2_0_is_not_1x():
    """None of them is a key the frozen 1.x JSON Schemas hold, so a 1.x definition never carries one."""
    old = set()
    for path in (FORMATS / "1.x").glob("*.json"):
        for definition in json.loads(path.read_text(encoding="utf-8")).get("$defs", {}).values():
            old |= set(definition.get("properties", {}))
    assert not set(FormatParser.NEW) & old
