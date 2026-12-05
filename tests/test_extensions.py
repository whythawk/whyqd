# SPDX-License-Identifier: BSD-3-Clause
import json
import sys
from pathlib import Path

import polars as pl
import pytest

import whyqd as qd
from whyqd.crosswalk.actions import actions
from whyqd.crud import CRUDAction
from whyqd.dtypes import FieldType
from whyqd.models import ExtensionModel
from whyqd.parsers.extension import ExtensionParser
from whyqd.parsers.script import ScriptParser
from whyqd.sources.row_key import RowKeyParser

DIRECTORY = Path(__file__).resolve().parent / "data"
CROSSWALK = DIRECTORY / "test_crosswalk.crosswalk"
SCHEMA = DIRECTORY / "test_schema.schema"

MODULE = '''
from whyqd.crosswalk.base import BaseSchemaAction
from whyqd.models import FieldModel

# The data the action runs with apart from its code, as a trained model would be, which a test may change
DATA = None


class Action(BaseSchemaAction):
    def __init__(self, name="EXT_NORMALISE_ADDRESS"):
        super().__init__()
        self.name = name
        self.title = "Normalise address"
        self.description = "Take a source field's address in one form as a destination field's."
        self.structure = [FieldModel]

    def transform(self, *, df, step):
        import polars as pl

        normalised = pl.col(step.source[0].name).str.to_uppercase()
        if DATA:
            normalised = normalised + pl.lit(DATA)
        return df.with_columns(normalised.alias(step.destination.name))

    def data(self):
        return DATA


class Misnamed(Action):
    def __init__(self):
        super().__init__(name="NORMALISE_ADDRESS")


class Unbased:
    name = "EXT_UNBASED"


class Extension:
    """A type, whose interface is not yet checked."""
'''


def install(root: Path, distribution: str, version: str, entry_points: dict[str, dict[str, str]]) -> None:
    """A package as importlib.metadata finds one installed: its `.dist-info` folder, with its entry points, each
    naming a class of its module."""
    package = distribution.replace("-", "_")
    info = root / f"{package}-{version}.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {distribution}\nVersion: {version}\n")
    groups = [
        f"[{group}]\n" + "".join(f"{name} = {package}:{target}\n" for name, target in names.items())
        for group, names in entry_points.items()
    ]
    (info / "entry_points.txt").write_text("\n".join(groups))
    (root / f"{package}.py").write_text(MODULE)


@pytest.fixture
def installed(tmp_path, monkeypatch):
    install(
        tmp_path,
        "whyqd-postal",
        "1.4.0",
        {
            "whyqd.actions": {"EXT_NORMALISE_ADDRESS": "Action", "EXT_MISNAMED": "Misnamed", "EXT_UNBASED": "Unbased"},
            "whyqd.types": {"ext_postcode": "Extension"},
        },
    )
    install(
        tmp_path,
        "whyqd-geo",
        "2.0.0rc1",
        {"whyqd.actions": {"EXT_GEOCODE": "Action", "EXT_NORMALISE_ADDRESS": "Action"}},
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    return ExtensionParser()


def declaration(**changes) -> dict:
    return {
        "name": "EXT_NORMALISE_ADDRESS",
        "kind": "action",
        "distribution": "whyqd-postal",
        "version": ">=1.4,<2",
    } | changes


def crosswalk(*extensions: dict) -> dict:
    model = json.loads(qd.CrosswalkDefinition(crosswalk=CROSSWALK).get_json())
    model["extensions"] = list(extensions)
    return model


class TestDeclare:
    def test_fills_its_range(self, installed):
        declared = installed.declare(name="ext_postcode", kind="type")
        assert (declared.distribution, declared.version) == ("whyqd-postal", ">=1.4.0,<2")

    def test_two_providers_need_naming(self, installed):
        with pytest.raises(ValueError, match="whyqd-postal.*whyqd-geo|whyqd-geo.*whyqd-postal"):
            installed.declare(name="EXT_NORMALISE_ADDRESS", kind="action")
        assert installed.declare(name="EXT_NORMALISE_ADDRESS", kind="action", distribution="whyqd-geo").version == (
            ">=2.0.0rc1,<3"
        )

    def test_missing_refused(self, installed):
        with pytest.raises(ValueError, match=r"`EXT_TRANSLATE`.*\[whyqd:extension-not-provided\]"):
            installed.declare(name="EXT_TRANSLATE", kind="action")

    def test_unprefixed_refused_before_searching(self, installed):
        with pytest.raises(ValueError, match=r"`TRANSLATE`.*`ext_TRANSLATE`.*\[whyqd:extension-prefix\]"):
            installed.declare(name="TRANSLATE", kind="action")


class TestCheck:
    def test_declared_and_installed_reads(self, installed):
        written = json.loads(qd.CrosswalkDefinition(crosswalk=crosswalk(declaration())).get_json())
        assert written["extensions"] == [declaration()]

    def test_type_on_a_schema_reads(self, installed):
        model = json.loads(qd.SchemaDefinition(source=SCHEMA).get_json())
        model["extensions"] = [declaration(name="ext_postcode", kind="type")]
        assert qd.SchemaDefinition(source=model).get.extensions[0].name == "ext_postcode"

    def test_a_field_names_a_declared_type_in_any_case(self, installed):
        model = json.loads(qd.SchemaDefinition(source=SCHEMA).get_json())
        model["extensions"] = [declaration(name="ext_postcode", kind="type")]
        model["fields"][0]["type"] = "EXT_Postcode"
        assert qd.SchemaDefinition(source=model).get.fields[0].dtype == "EXT_Postcode"

    def test_installed_pre_release_in_range(self, installed):
        qd.CrosswalkDefinition(crosswalk=crosswalk(declaration(distribution="whyqd-geo", version=">=1,<3")))

    @pytest.mark.parametrize(
        "extensions, refusal",
        [
            ([declaration(distribution="whyqd-absent")], r"`whyqd-absent`.*\[whyqd:extension-missing\]"),
            ([declaration(version=">=2,<3")], r"`whyqd-postal` >=2,<3, and 1\.4\.0.*\[whyqd:extension-version\]"),
            (
                [declaration(), declaration(distribution="whyqd-geo", version=">=2.0.0rc1")],
                r"declared 2 times.*\[whyqd:extension-repeated\]",
            ),
            ([declaration(name="RENAME")], r"`RENAME`.*\[whyqd:extension-prefix\]"),
            ([declaration(name="rename")], r"`rename`.*\[whyqd:extension-prefix\]"),
            ([declaration(name="string", kind="type")], r"`string`.*\[whyqd:extension-prefix\]"),
            ([declaration(name="String", kind="type")], r"`String`.*\[whyqd:extension-prefix\]"),
            ([declaration(name="EXT_GEOCODE")], r"`EXT_GEOCODE`.*\[whyqd:extension-not-provided\]"),
            ([declaration(version="1.4")], r"\[whyqd:extension-specifier\]"),
        ],
        ids=[
            "missing",
            "outside range",
            "twice",
            "built-in action",
            "built-in action, other case",
            "built-in type",
            "built-in type, other case",
            "not provided",
            "bad range",
        ],
    )
    def test_refused(self, installed, extensions, refusal):
        with pytest.raises(ValueError, match=refusal):
            qd.CrosswalkDefinition(crosswalk=crosswalk(*extensions))

    def test_checked_inside_a_transform(self, installed):
        transform = {"name": "embedded", "crosswalk": crosswalk(declaration(version=">=2,<3"))}
        with pytest.raises(ValueError, match="1.4.0 is installed"):
            qd.TransformDefinition(transform=transform)

    def test_transform_record_not_checked(self, installed):
        record = declaration(distribution="whyqd-absent", version="==0.9.1")
        assert qd.TransformDefinition(transform={"name": "ran", "extensions": [record]}).get.extensions[0].version == (
            "==0.9.1"
        )

    def test_1x_save_refused(self, installed):
        definition = qd.CrosswalkDefinition(crosswalk=crosswalk(declaration()))
        with pytest.raises(ValueError, match=r"`extensions`.*1\.x cannot hold it"):
            definition.get_json(format="1.x")


class TestPrefix:
    def test_no_builtin_carries_it(self):
        names = {name.lower() for name in actions} | {t.value for t in FieldType}
        assert not [name for name in names if name.startswith(ExtensionModel.PREFIX)]

    def test_any_case(self):
        assert ExtensionModel(**declaration(name="Ext_Normalise_Address")).name == "Ext_Normalise_Address"


class TestLoad:
    def test_loads_an_action(self, installed):
        action = installed.load(declaration=ExtensionModel(**declaration()))
        assert action().settings.name == "EXT_NORMALISE_ADDRESS"

    def test_loads_from_the_declared_package(self, installed):
        action = installed.load(
            declaration=ExtensionModel(**declaration(distribution="whyqd-geo", version=">=2.0.0rc1"))
        )
        assert action.__module__ == "whyqd_geo"

    @pytest.mark.parametrize(
        "name, refusal",
        [
            ("EXT_UNBASED", r"`whyqd_postal:Unbased`.*subclasses none of.*\[whyqd:extension-interface\]"),
            ("EXT_MISNAMED", r"`EXT_MISNAMED`.*names itself `NORMALISE_ADDRESS`.*\[whyqd:extension-name\]"),
            ("EXT_GEOCODE", r"\[whyqd:extension-not-provided\]"),
        ],
        ids=["no base", "misnamed", "not provided"],
    )
    def test_refused(self, installed, name, refusal):
        with pytest.raises(ValueError, match=refusal):
            installed.load(declaration=ExtensionModel(**declaration(name=name)))


NORMALISE = "EXT_NORMALISE_ADDRESS > 'postcode' < ['Full Property Address']"


class TestCrosswalk:
    def test_a_declaring_crosswalk_parses_it(self, installed):
        definition = qd.CrosswalkDefinition(crosswalk=crosswalk(declaration()))
        assert definition.actions.parse(script=NORMALISE).action.name == "EXT_NORMALISE_ADDRESS"

    def test_named_in_any_case(self, installed):
        definition = qd.CrosswalkDefinition(crosswalk=crosswalk(declaration()))
        script = NORMALISE.replace("EXT_NORMALISE_ADDRESS", "ext_normalise_address")
        assert definition.actions.parse(script=script).action.name == "EXT_NORMALISE_ADDRESS"

    def test_it_runs(self, installed):
        definition = qd.CrosswalkDefinition(crosswalk=crosswalk(declaration()))
        df = pl.DataFrame({RowKeyParser.ROW: [0], "Full Property Address": ["1 high st"]})
        df = definition.actions.transform(df=df, script=NORMALISE)
        assert df[f"{CRUDAction.DESTINATION}postcode"].to_list() == ["1 HIGH ST"]

    def test_it_nests(self, installed):
        definition = qd.CrosswalkDefinition(crosswalk=crosswalk(declaration()))
        step = definition.actions.parse(
            script="RENAME > 'postcode' < [[EXT_NORMALISE_ADDRESS < ['Full Property Address']]]"
        )
        assert step.source[0].action.name == "EXT_NORMALISE_ADDRESS"

    def test_an_undeclaring_crosswalk_refuses_it(self, installed):
        definition = qd.CrosswalkDefinition(crosswalk=CROSSWALK)
        with pytest.raises(ValueError, match=r"`EXT_NORMALISE_ADDRESS` is not an action.*\[whyqd:action-unknown\]"):
            definition.actions.add(term=NORMALISE)

    def test_diagnosed_with_its_declarations(self, installed):
        model = crosswalk(declaration())
        model["actions"] = [{"script": NORMALISE}]
        assert not qd.CrosswalkDefinition().diagnose(crosswalk=model).findings
        model["extensions"] = []
        (finding,) = qd.CrosswalkDefinition().diagnose(crosswalk=model).findings
        assert (finding.code, finding.step) == ("action-unknown", 0)

    def test_a_policy_checked_against_it(self, installed):
        definition = qd.CrosswalkDefinition(crosswalk=crosswalk(declaration()))
        with pytest.raises(ValueError, match=r"`EXT_NORMALISE_ADDRESS` builds no text.*\[whyqd:policy-on-action\]"):
            definition.actions.add(term={"script": NORMALISE, "policy": {"format": "dd/MM/yyyy"}})

    def test_catalogued_where_declared(self, installed):
        assert qd.CrosswalkDefinition.catalogue().get("EXT_NORMALISE_ADDRESS") is None
        entry = qd.CrosswalkDefinition.catalogue(extensions=[ExtensionModel(**declaration())]).get(
            "EXT_NORMALISE_ADDRESS"
        )
        assert entry.title == "Normalise address"

    def test_a_builtin_resolves_first(self, installed):
        parser = ScriptParser()
        impostor = installed.load(declaration=ExtensionModel(**declaration()))
        parser.extensions = {"RENAME": (impostor, impostor().settings)}
        assert parser.get_action_class(actn=parser.get_action_model(action="RENAME")) is actions["RENAME"]


class TestRunRecord:
    DATA_SOURCE = DIRECTORY / "raw_E06000044_014_0.data"

    @pytest.fixture
    def module(self, installed, monkeypatch):
        """The installed package's module, its data as the test sets it."""
        installed.load(declaration=ExtensionModel(**declaration()))
        module = sys.modules["whyqd_postal"]
        monkeypatch.setattr(module, "DATA", None)
        return module

    def run(self, script: str = NORMALISE) -> qd.TransformDefinition:
        model = crosswalk(declaration())
        model["actions"] = [
            step if "'postcode'" not in step["script"] else step | {"script": script} for step in model["actions"]
        ]
        transform = qd.TransformDefinition(crosswalk=model, data_source=self.DATA_SOURCE)
        transform.process()
        return transform

    def test_records_what_ran(self, module, monkeypatch):
        monkeypatch.setattr(module, "DATA", "model-2026-12")
        (ran,) = self.run().get.extensions
        assert (ran.name, ran.distribution, ran.version, ran.data) == (
            "EXT_NORMALISE_ADDRESS",
            "whyqd-postal",
            "==1.4.0",
            "model-2026-12",
        )

    def test_records_a_nested_one(self, module):
        (ran,) = self.run(
            script="RENAME > 'postcode' < [[EXT_NORMALISE_ADDRESS < ['Full Property Address']]]"
        ).get.extensions
        assert ran.data is None

    def test_records_none_unused(self, module):
        assert self.run(script="RENAME > 'postcode' < ['Full Property Address']").get.extensions == []

    def test_a_declaration_holds_no_data(self, installed):
        written = json.loads(qd.CrosswalkDefinition(crosswalk=crosswalk(declaration(data="model-2026-12"))).get_json())
        assert "data" not in written["extensions"][0]

    def test_validate_names_changed_data(self, module, monkeypatch, tmp_path):
        monkeypatch.setattr(module, "DATA", "-a")
        transform = self.run()
        transform.save(directory=tmp_path, mimetype="parquet")
        monkeypatch.setattr(module, "DATA", "-b")
        with pytest.raises(
            ValueError,
            match=r"`EXT_NORMALISE_ADDRESS` ran as ==1\.4\.0 with data `-a`, and is now ==1\.4\.0 with data `-b`.*"
            r"\[whyqd:output-unreproduced\]",
        ):
            qd.TransformDefinition().validate(
                transform=tmp_path / f"{transform.get.name}.transform",
                data_destination=transform.get.dataDestination.path,
            )
