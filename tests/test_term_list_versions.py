# SPDX-License-Identifier: BSD-3-Clause
import json
from pathlib import Path

import pytest

import whyqd as qd
from whyqd.sources.datasource import DataSourceParser

DIRECTORY = Path(__file__).resolve().parent / "data" / "term-lists"
KEY = json.loads((DIRECTORY / "key.json").read_text(encoding="utf-8"))
EDAM = "http://edamontology.org/"
OBO = "http://purl.obolibrary.org/obo/"
SOURCE_FIELDS = {"experiment_technique": "method", "track_file_format": "format", "study_topic": "topic"}


def imported(name: str) -> qd.TermListDefinition:
    term_list = qd.TermListDefinition()
    term_list.derive_model(source=DIRECTORY / name)
    return term_list


@pytest.fixture(scope="module")
def edam() -> dict[str, qd.TermListDefinition]:
    return {version: imported(f"edam-{version}.owl") for version in ("1.24", "1.25", "live")}


@pytest.fixture(scope="module")
def so() -> qd.TermListDefinition:
    return imported("so-2026-08-07.owl")


def data_source():
    definition = qd.DataSourceDefinition()
    definition.derive_model(source=DIRECTORY / "source.csv", mimetype="csv")
    return definition.get


def crosswalk(edam_list, actions: list[str], so=None, **defaults) -> qd.CrosswalkDefinition:
    """The example's crosswalk onto fields citing one EDAM version, and SO where given; `defaults` by field."""
    cited = edam_list.reference().model_dump(exclude_none=True)
    fields = [{"name": "track", "type": "string"}]
    fields += [
        {"name": name, "type": "string", "termList": cited}
        | ({"constraints": {"default": {"name": defaults[name]}}} if name in defaults else {})
        for name in SOURCE_FIELDS
    ]
    lists = [edam_list]
    if so is not None:
        fields.append(
            {"name": "track_feature", "type": "string", "termList": so.reference().model_dump(exclude_none=True)}
        )
        lists.append(so)
    source = qd.SchemaDefinition()
    source.derive_model(data=data_source())
    df = DataSourceParser().get(source=data_source())
    for name in [*SOURCE_FIELDS.values(), "feature"]:
        source.fields.set_categories(name=name, terms=df)
    built = qd.CrosswalkDefinition()
    built.set(
        schema_source=source,
        schema_destination=qd.SchemaDefinition(source={"name": "tracks", "fields": fields}, term_lists=lists),
    )
    built.actions.add_multi(terms=["RENAME > 'track' < ['track']", *actions])
    return built


def action(field: str, term: str, label: str) -> str:
    return f"CATEGORISE > '{field}'::'{term}' < '{SOURCE_FIELDS.get(field, 'feature')}'::['{label}']"


def by_code(report, code: str) -> list:
    return [finding for finding in report.findings if finding.code == code]


class TestChanges:
    def test_a_relabel_is_one_term_changed(self, edam):
        found = edam["1.24"].changes(to=edam["1.25"])
        (relabelled,) = [f for f in found if f.code == "term-relabelled"]
        (change,) = KEY["changes"]["edam-1.24 to edam-1.25"]
        assert f"`{change['term']}`" in relabelled.message
        assert f"`{change['from']}` to `{change['to']}`" in relabelled.message
        assert not [f for f in found if f.code in ("term-removed", "term-added")]

    def test_each_retirement_and_addition_named(self, edam):
        found = edam["1.25"].changes(to=edam["live"])
        retired = {f.message.split("`")[3]: f.message for f in found if f.code == "term-deprecated"}
        for change in KEY["changes"]["edam-1.25 to edam-live"]:
            for named in change.get("replacedBy", []) + change.get("consider", []):
                assert f"`{named}`" in retired[change["term"]]
        assert len(retired) == len(KEY["changes"]["edam-1.25 to edam-live"])
        added = {f.message.split("`")[3] for f in found if f.code == "term-added"}
        assert added == {f"{EDAM}topic_4044", f"{EDAM}topic_4045"}
        assert all(f.kind == "fact" for f in found)


class TestMoving:
    def test_an_action_naming_a_relabelled_term_by_label(self, edam):
        built = crosswalk(
            edam["1.24"],
            [action("experiment_technique", "Phylogenetic tree construction", "phylogenetic tree construction")],
        )
        report = built.diagnose(moving_to={EDAM.rstrip("/"): edam["1.25"]}, propose=True)
        (error,) = by_code(report, "term-relabelled")
        assert (error.kind, error.action, error.field) == ("error", 1, "experiment_technique")
        (proposal,) = report.proposals
        assert (proposal.setting, proposal.action, proposal.value) == ("term", 1, f"{EDAM}operation_0323")

    def test_an_action_naming_it_by_iri_untouched(self, edam):
        built = crosswalk(
            edam["1.24"], [action("experiment_technique", f"{EDAM}operation_0323", "phylogenetic tree construction")]
        )
        assert built.diagnose(moving_to={EDAM.rstrip("/"): edam["1.25"]}).findings == []

    def test_each_retired_term_warned_its_one_replacement_proposed(self, edam):
        actions = [
            action("track_file_format", f"{EDAM}format_3700", "tabix index"),
            action("study_topic", f"{EDAM}topic_3361", "lab techniques"),
            action("study_topic", f"{EDAM}topic_3263", "data security"),
        ]
        report = crosswalk(edam["1.25"], actions).diagnose(moving_to={EDAM.rstrip("/"): edam["live"]}, propose=True)
        warned = by_code(report, "term-deprecated")
        assert [(f.kind, f.action) for f in warned] == [("warning", 1), ("warning", 2), ("warning", 3)]
        assert {(p.action, p.value) for p in report.proposals} == {(1, f"{EDAM}format_3616"), (2, f"{EDAM}topic_3077")}
        assert f"`{EDAM}topic_4044` and `{EDAM}topic_4045` to consider" in warned[2].message

    def test_a_removed_term_a_fault(self, edam):
        later = edam["1.25"].get.model_copy(deep=True)
        later.terms = [t for t in later.terms if t.iri != f"{EDAM}format_1975"]
        built = crosswalk(edam["1.25"], [action("track_file_format", "GFF3", "GFF3")])
        (error,) = by_code(built.diagnose(moving_to={EDAM.rstrip("/"): later}), "term-removed")
        assert (error.kind, error.action) == ("error", 1)

    def test_a_default_read_in_the_version_moved_to(self, edam):
        built = crosswalk(edam["1.24"], [], experiment_technique="Phylogenetic tree construction")
        (error,) = by_code(built.diagnose(moving_to={EDAM.rstrip("/"): edam["1.25"]}), "term-relabelled")
        assert error.action is None and "default of field `experiment_technique`" in error.message

    def test_nothing_rewritten(self, edam):
        built = crosswalk(
            edam["1.24"],
            [action("experiment_technique", "Phylogenetic tree construction", "phylogenetic tree construction")],
        )
        before = built.get_json()
        built.diagnose(moving_to={EDAM.rstrip("/"): edam["1.25"]}, propose=True)
        assert built.get_json() == before

    def test_another_list_refused(self, edam, so):
        built = crosswalk(edam["1.24"], [])
        with pytest.raises(ValueError, match="whyqd:term-list-unmatched"):
            built.diagnose(moving_to={EDAM.rstrip("/"): so})
        with pytest.raises(ValueError, match="whyqd:term-list-unmatched"):
            built.diagnose(moving_to={f"{OBO}so.owl": so})


class TestWithin:
    def test_a_term_retired_in_the_version_cited(self, edam, so):
        built = crosswalk(edam["1.25"], [action("track_feature", f"{OBO}SO_0001203", "promoter (pol)")], so=so)
        report = built.diagnose(propose=True)
        (warned,) = by_code(report, "term-deprecated")
        (change,) = KEY["changes"]["so-2026-08-07, within"]
        assert warned.action == 1 and f"`{change['replacedBy'][0]}`" in warned.message
        assert [(p.action, p.value) for p in report.proposals] == [(1, change["replacedBy"][0])]
