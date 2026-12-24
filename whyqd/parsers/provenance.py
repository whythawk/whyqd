# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import ClassVar

from whyqd.config.settings import settings
from whyqd.models import TransformModel
from whyqd.parsers.vocabulary import VocabularyParser


class ProvenanceParser:
    """A transform's record as [PROV-O](https://www.w3.org/TR/prov-o/): what the run used, what it made, with which plan
    and software, and when, written as JSON-LD that reads with no context fetched.

    The record itself stays as whyqd saves it: a JSON-LD context can say what a key means, but cannot type a node, make a
    node from a version string, or add the association PROV-O puts between an activity and its plan
    ([PROV-O, Qualified Terms](https://www.w3.org/TR/prov-o/#description-qualified-terms)). So this document is built
    from the record each time it is asked for, never stored with it, and holds only what PROV-O links by: identifiers,
    times, paths, and checksums.

    - The run is a `prov:Activity`, named `urn:uuid:` and its `uuid`, with its start and end.
    - whyqd is a `prov:SoftwareAgent`, named by its release's page on PyPI, with its version; each extension that ran is
      another, with what it ran with apart from its code (`wq:data`).
    - A `prov:qualifiedAssociation` holds the agent and the crosswalk, a `prov:Plan`.
    - The source and each reference the run read are `prov:used`, each a `prov:Entity` with its
      [SPDX](https://spdx.github.io/spdx-spec/v2.3.1/package-information/#710-package-checksum-field) checksums.
    - The output is `prov:generated`, and `prov:wasDerivedFrom` the source.

    Examples:
      ```python
      import whyqd as qd

      transform = qd.TransformDefinition(crosswalk=CROSSWALK, data_source=SOURCE)
      transform.process()
      transform.provenance()  # {"@context": {"prov": ...}, "@graph": [{"@id": "urn:uuid:...", ...}, ...]}
      ```
    """

    # The prefixes the document's own context declares, each IRI the vocabulary's table holds
    PREFIXES: ClassVar[tuple[str, ...]] = ("prov", "spdx", "dcterms", "owl", "csvw", "xsd", VocabularyParser.PREFIX)
    URN: ClassVar[str] = "urn:uuid:"
    # Beside the record it is built from, as `<record>.prov.jsonld`
    SUFFIX: ClassVar[str] = ".prov.jsonld"

    def __init__(self):
        self.vocabulary = VocabularyParser()

    def document(self, *, model: TransformModel) -> dict:
        """The record as a PROV-O document in JSON-LD.

        Parameters:
          model: The transform's record; one not yet run gives the activity and its plan alone.

        Returns:
          A JSON-LD document, its prefixes in its own `@context` and its nodes in `@graph`.
        """
        record = model.model_dump(mode="json", by_alias=True)
        prefixes = self.vocabulary.table()["prefixes"]
        activity = {"@id": self.named(record["uuid"]), "@type": "prov:Activity", "dcterms:identifier": record["uuid"]}
        for key, term in (("started", "prov:startedAtTime"), ("ended", "prov:endedAtTime")):
            if record.get(key):
                activity[term] = {"@value": record[key], "@type": "xsd:dateTime"}
        graph = [activity]
        agents = []
        if record.get("whyqd"):
            agents.append(
                {
                    "@id": settings.RELEASE_PAGE.format(version=record["whyqd"]),
                    "@type": "prov:SoftwareAgent",
                    "owl:versionInfo": record["whyqd"],
                }
            )
        for index, extension in enumerate(record.get("extensions") or []):
            agent = {
                "@id": f"_:extension{index}",
                "@type": "prov:SoftwareAgent",
                f"{VocabularyParser.PREFIX}:name": extension["name"],
                f"{VocabularyParser.PREFIX}:distribution": extension["distribution"],
                "owl:versionInfo": extension["version"],
            }
            if extension.get("data"):
                agent[f"{VocabularyParser.PREFIX}:data"] = extension["data"]
            agents.append(agent)
        if agents:
            activity["prov:wasAssociatedWith"] = [{"@id": agent["@id"]} for agent in agents]
            graph += agents
        if record.get("crosswalk"):
            plan = self.named(record["crosswalk"]["uuid"])
            association = {"@type": "prov:Association", "prov:hadPlan": {"@id": plan}}
            if agents:
                association["prov:agent"] = [{"@id": agent["@id"]} for agent in agents]
            activity["prov:qualifiedAssociation"] = association
            graph.append(
                {"@id": plan, "@type": ["prov:Plan", "prov:Entity"], "dcterms:identifier": record["crosswalk"]["uuid"]}
            )
        used = []
        if record.get("dataSource"):
            used.append(self.entity(source=record["dataSource"]))
        for index, reference in enumerate(record.get("references") or []):
            referenced = {
                "@id": f"_:reference{index}",
                "@type": "prov:Entity",
                "dcterms:source": reference["source"],
                "owl:versionInfo": reference["version"],
            }
            if reference.get("checksum"):
                referenced["spdx:checksum"] = [self.checksum(value=reference["checksum"])]
            used.append(referenced)
        if used:
            activity["prov:used"] = [{"@id": entity["@id"]} for entity in used]
            graph += used
        if record.get("dataDestination"):
            output = self.entity(source=record["dataDestination"])
            if record.get("dataSource"):
                output["prov:wasDerivedFrom"] = {"@id": self.named(record["dataSource"]["uuid"])}
            activity["prov:generated"] = {"@id": output["@id"]}
            graph.append(output)
        return {"@context": {prefix: prefixes[prefix] for prefix in self.PREFIXES}, "@graph": graph}

    def named(self, uuid: str) -> str:
        """A node's IRI from its `uuid`, as a URN (RFC 9562, section 4), written here and never left to a context."""
        return f"{self.URN}{uuid}"

    def entity(self, *, source: dict) -> dict:
        """A data source, the run's input or its output, as a `prov:Entity`: its identity, path, and checksums."""
        entity = {
            "@id": self.named(source["uuid"]),
            "@type": "prov:Entity",
            "dcterms:identifier": source["uuid"],
            "csvw:url": source["path"],
        }
        if source.get("checksums"):
            entity["spdx:checksum"] = [self.checksum(value=checksum) for checksum in source["checksums"]]
        return entity

    def checksum(self, *, value: dict) -> dict:
        """A checksum as an `spdx:Checksum`, its algorithm SPDX's name for it, as whyqd holds it."""
        return {
            "@type": "spdx:Checksum",
            "spdx:algorithm": value["algorithm"],
            "spdx:checksumValue": value["checksumValue"],
            f"{VocabularyParser.PREFIX}:content": value["content"],
        }
