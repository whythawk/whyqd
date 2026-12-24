# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import hashlib
import json
from collections.abc import Callable
from pathlib import Path

import rfc8785
from pydantic import BaseModel

from whyqd.config.settings import settings
from whyqd.dtypes import ChecksumContent, FieldFamilies, FieldType
from whyqd.models import (
    CategoryModel,
    CorrespondenceModel,
    CrosswalkModel,
    DataSourceModel,
    PolicyModel,
    SchemaModel,
    TermListModel,
    TransformModel,
)


class FormatParser:
    """Read and write the definition formats whyqd knows.

    A saved definition names its format in `formatVersion`, at the top of the file; a file without one is 1.x.
    Reading upgrades a definition to the current format in memory, and writing gives the current format unless an
    older one is asked for. A definition holding anything the older format cannot is an error, never cut down.

    Each format has a JSON Schema for each kind of definition, so a tool can check a definition before whyqd reads
    it. They are kept in `whyqd/formats/<version>/<kind>.json`: 1.x's generated once from whyqd 1.2.8's own models
    and never changed, the current format's generated from today's models.

    Examples:
      ```python
      from whyqd.parsers.format import FormatParser

      formats = FormatParser()
      upgraded = formats.read(source={"path": "data.csv", "checksum": "1f2e…", ...})
      formats.write(model=model, format="1.x")
      formats.json_schema(kind="transform", format="1.x")
      ```
    """

    KEY = "formatVersion"
    SCHEMAS = ("schemaSource", "schemaDestination")
    # An embedded schema's keys its checksum leaves out: its edit history, its release, and the checksums themselves
    UNHASHED = ("version", "checksums", "release")
    NEW = (
        "dialect",
        "hidden",
        "profile",
        "policy",
        "termList",
        "code",
        "reason",
        "correspondence",
        "started",
        "ended",
        "whyqd",
        "references",
        "extensions",
        "release",
        "zeroAsTrue",
        "iri",
        "termValue",
    )
    # Text for people, which 2.0 lets be written in several languages
    TEXTS = ("title", "description")
    LENGTHS = {"minimum": "minLength", "maximum": "maxLength"}
    VALUES = {v: k for k, v in LENGTHS.items()}
    KINDS = {
        "schema": SchemaModel,
        "crosswalk": CrosswalkModel,
        "datasource": DataSourceModel,
        "transform": TransformModel,
        "termlist": TermListModel,
        "correspondence": CorrespondenceModel,
    }
    # Each kind's name in a message, and the keys only it has, which tell a saved definition's kind in either format
    NAMES = {
        "schema": "schema",
        "crosswalk": "crosswalk",
        "datasource": "data source",
        "transform": "transform",
        "termlist": "term list",
        "correspondence": "correspondence",
    }
    MARKS = {
        "schema": ("fields",),
        "crosswalk": ("schemaSource", "schemaDestination"),
        "datasource": ("columns",),
        "transform": ("crosswalk", "dataSource"),
        "termlist": ("terms",),
        "correspondence": ("mappings",),
    }
    # Kinds no 1.x definition can be, so neither saved as 1.x nor given a 1.x JSON Schema
    CURRENT_ONLY = ("termlist", "correspondence")
    JSON_SCHEMAS = Path(__file__).resolve().parents[1] / "formats"
    JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
    JSON_SCHEMA_ROOT = "https://w3id.org/whyqd/formats"
    # JSON-LD's key naming a document's context, and the file each format's context is published as
    CONTEXT = "@context"
    CONTEXT_FILE = "context.jsonld"
    UNSUPPORTED_1X = "[whyqd:format-1x-unsupported]"

    def json_schema(self, *, kind: str, format: str | None = None) -> dict:
        """The JSON Schema a saved definition of `kind` follows in `format`, by default the current one.

        Parameters:
          kind: `schema`, `crosswalk`, `datasource`, `transform`, or `termlist`, the last in format 2.0 only.
          format: One of `settings.FORMAT_VERSIONS`.
        """
        version = format or settings.FORMAT_CURRENT
        self.check(version=version)
        if kind not in self.KINDS:
            raise ValueError(
                (
                    f"`{kind}` is not a kind of definition. Specify one of {', '.join(self.KINDS)}. "
                    "[whyqd:definition-kind]"
                )
            )
        if kind not in self.kinds(version=version):
            raise ValueError(
                f"A `{kind}` is new in 2.0, so 1.x has no JSON Schema for it. Specify 2.0. {self.UNSUPPORTED_1X}"
            )
        return json.loads((self.JSON_SCHEMAS / version / f"{kind}.json").read_text(encoding=settings.FILE_ENCODING))

    def kinds(self, *, version: str) -> list[str]:
        """The kinds of definition `version` has a JSON Schema for."""
        return [k for k in self.KINDS if not (version == settings.FORMAT_1X and k in self.CURRENT_ONLY)]

    def generate_json_schema(self, *, kind: str) -> dict:
        """The current format's JSON Schema for `kind`, generated from the models, in Pydantic's validation mode."""
        version = settings.FORMAT_CURRENT
        generated = self.KINDS[kind].model_json_schema(mode="validation", by_alias=True)
        context = {"const": self.context_iri(version=version), "description": "whyqd's JSON-LD context for the format."}
        generated["properties"] = {self.CONTEXT: context, self.KEY: {"const": version}} | generated["properties"]
        generated["required"] = [self.KEY] + generated.get("required", [])
        return {
            "$schema": self.JSON_SCHEMA_DIALECT,
            "$id": f"{self.JSON_SCHEMA_ROOT}/{version}/{kind}.json",
            "description": f"A whyqd {kind} as whyqd saves it in format {version}, generated from its models.",
        } | {k: v for k, v in generated.items() if k != "description"}

    def save_json_schemas(self) -> None:
        """Write the current format's JSON Schemas, after a change to the models."""
        directory = self.JSON_SCHEMAS / settings.FORMAT_CURRENT
        directory.mkdir(parents=True, exist_ok=True)
        for kind in self.KINDS:
            written = json.dumps(self.generate_json_schema(kind=kind), indent=2, ensure_ascii=False)
            (directory / f"{kind}.json").write_text(f"{written}\n", encoding=settings.FILE_ENCODING)

    def check(self, *, version: str) -> None:
        if version not in settings.FORMAT_VERSIONS:
            raise ValueError(
                (
                    f"Definition format `{version}` is not one this version of whyqd recognises ("
                    f"{', '.join(settings.FORMAT_VERSIONS)}). A newer format needs a newer whyqd. [whyqd:format-version]"
                )
            )

    def context_iri(self, *, version: str) -> str:
        """Where a format's JSON-LD context is published, beside its JSON Schemas."""
        return f"{self.JSON_SCHEMA_ROOT}/{version}/{self.CONTEXT_FILE}"

    def dumps(self, written: dict) -> str:
        """Serialise a written definition as compact JSON, naming its format's JSON-LD context where it names its
        format, so it reads as linked data. The context is added here, as the definition becomes text, so no checksum,
        each taken from what `write` returns, covers it; a 1.x definition names neither."""
        if self.KEY in written:
            written = {self.CONTEXT: self.context_iri(version=written[self.KEY])} | written
        return json.dumps(written, separators=(",", ":"), ensure_ascii=False)

    def checksum(self, *, value: str, content: ChecksumContent) -> dict:
        return {"algorithm": settings.CHECKSUM_ALGORITHM, "checksumValue": value, "content": content.value}

    def another(self, *, kind: type[BaseModel], source: dict) -> tuple[str, str] | None:
        """The names of the kind a definition is and of the kind it should be, where they differ; nothing where it is
        of `kind`, or has no key that tells."""
        wanted = next((name for name, model in self.KINDS.items() if model is kind), None)
        found = self.marked(source=source)
        return (self.NAMES[found[0]], self.NAMES[wanted]) if wanted and found and wanted not in found else None

    def marked(self, *, source: dict) -> list[str]:
        """Return each kind that a saved definition may be, by the keys that only that kind has."""
        return [name for name, marks in self.MARKS.items() if any(mark in source for mark in marks)]

    def read(self, *, source: dict) -> dict:
        """Return a saved definition in the current format, with an error for one newer than this whyqd knows, and one
        naming any JSON-LD context but whyqd's for its format, which could change what a key means to another reader."""
        source = dict(source)
        version = source.pop(self.KEY, settings.FORMAT_1X)
        self.check(version=version)
        context = source.pop(self.CONTEXT, None)
        if context is not None and (version == settings.FORMAT_1X or context != self.context_iri(version=version)):
            expected = "none" if version == settings.FORMAT_1X else f"`{self.context_iri(version=version)}`"
            raise ValueError(
                (
                    f"The definition specifies the JSON-LD context `{context}`, but its format, {version}, uses {expected}"
                    f". Remove `{self.CONTEXT}`, or specify whyqd's. [whyqd:context-foreign]"
                )
            )
        if version == settings.FORMAT_1X:
            return self.upgrade(source)
        return source

    def write(self, *, model: BaseModel, format: str | None = None, hide_uuid: bool = False) -> dict:
        """Return a definition as `format` writes it, by default the current one."""
        version = format or settings.FORMAT_CURRENT
        self.check(version=version)
        written = model.model_dump(mode="json", by_alias=True, exclude_defaults=True)
        if hide_uuid:
            written = self.drop_uuid(written)
        written = self.drop_listed_terms(written)
        if version == settings.FORMAT_1X:
            if kind := next((k for k in self.CURRENT_ONLY if isinstance(model, self.KINDS[k])), None):
                raise ValueError(
                    f"A `{kind}` is new in 2.0, so 1.x does not support it. Save in format 2.0. {self.UNSUPPORTED_1X}"
                )
            return self.downgrade(written)
        return {self.KEY: version} | self.name_schemas(self.drop_empty_attributes(written))

    def walk(self, value, change: Callable[[dict], dict]):
        """`value` with `change` made to every dictionary in it, innermost first; lists are walked, the rest kept."""
        if isinstance(value, list):
            return [self.walk(v, change) for v in value]
        if not isinstance(value, dict):
            return value
        return change({k: self.walk(v, change) for k, v in value.items()})

    def upgrade(self, value):
        """1.x to the current format: a data source's bare checksum names what it hashed, and it gains the dialect that
        reads it as 1.x did; a field's `time` is a `duration`, and its `array`, or a column's, a `list` of text; and a
        string field's `minimum` and `maximum`, which 1.x described as lengths, are `minLength` and `maxLength`."""
        return self.walk(value, self.upgrade_one)

    def upgrade_one(self, value: dict) -> dict:
        if "mime" in value and isinstance(value.get("checksum"), str):
            value["checksums"] = [self.checksum(value=value.pop("checksum"), content=ChecksumContent.TABLE_1X)]
            if "dialect" not in value and (dialect := self.dialect_1x(value)) is not None:
                value["dialect"] = dialect
        for typed in (value.get("fields") or []) + (value.get("columns") or []):
            if typed.get("type") == FieldFamilies.ARRAY:
                typed["type"] = FieldType.LIST.value
        for field in value.get("fields") or []:
            if field.get("type") == FieldType.TIME.value:
                field["type"] = FieldType.DURATION.value
            if field.get("type") == FieldType.USDATE.value:
                field |= {"type": FieldType.DATE.value, "policy": PolicyModel.USDATE}
            if field.get("type") == FieldType.STRING.value and field.get("constraints"):
                field["constraints"] = {self.LENGTHS.get(k, k): v for k, v in field["constraints"].items()}
        return value

    def downgrade(self, value):
        """The current format to 1.x, which holds one checksum per data source: the table as 1.x read it.

        The byte hash and an embedded schema's content checksum are left out, since whyqd recomputes both, and so is a
        dialect that says only what the data source's 1.x settings say. An edit's time is written without its zone, as
        1.x wrote it, being UTC. A part new in 2.0 is an error, naming it.
        """
        return self.walk(value, self.downgrade_one)

    def downgrade_one(self, value: dict) -> dict:
        if "mime" in value and "dialect" in value and value["dialect"] == self.dialect_1x(value):
            value.pop("dialect")
        if value.get("type") == FieldType.DATE.value and value.get("policy") == PolicyModel.USDATE:
            value.pop("policy")
            value["type"] = FieldType.USDATE.value
        where = value.get("name") or value.get("path") or "a field’s constraints"
        for key in self.NEW:
            if key in value:
                raise ValueError(
                    (
                        f"`{key}` on `{where}` is new in 2.0, so 1.x does not support it. Save in format 2.0. "
                        f"{self.UNSUPPORTED_1X}"
                    )
                )
        for key in self.TEXTS:
            if isinstance(value.get(key), dict):
                raise ValueError(
                    (
                        f"`{key}` on `{where}` is in several languages, which 1.x does not support. Save in format 2.0. "
                        f"{self.UNSUPPORTED_1X}"
                    )
                )
        if isinstance(value.get("updated"), str):
            value["updated"] = value["updated"].removesuffix(settings.UTC_DESIGNATOR)
        for field in value.get("fields") or []:
            self.downgrade_field(field)
        for column in value.get("columns") or []:
            if column.get("type") == FieldType.LIST.value:
                column["type"] = FieldFamilies.ARRAY
        for key in self.SCHEMAS:
            if isinstance(value.get(key), dict):
                value[key].pop("checksums", None)
        if "mime" in value and "checksums" in value:
            table = [c for c in value.pop("checksums") if c["content"] == ChecksumContent.TABLE_1X.value]
            if not table:
                raise ValueError(
                    (
                        f"`{value.get('path')}` has no `table-1x` checksum among its `checksums`, so 1.x does not support it. "
                        f"Save in format 2.0. {self.UNSUPPORTED_1X}"
                    )
                )
            value["checksum"] = table[0]["checksumValue"]
        return value

    def dialect_1x(self, value: dict) -> dict | None:
        """The dialect that reads a 1.x data source's rows as 1.x read them, as written, or `None` for one read with
        pandas' `attributes`, which no dialect holds.

        1.x named the columns from row `header` and kept every row as data, so a `header` below row 0, or none, reads as
        a file with no header row, by the names 1.x read and stored; `sheet_name` is the dialect's `sheet`.
        """
        if value.get("attributes"):
            return None
        dialect = {} if value.get("header", 0) == 0 else {"headerRowCount": 0}
        if value.get("sheet_name"):
            dialect["sheet"] = value["sheet_name"]
        return dialect

    def downgrade_field(self, field: dict) -> None:
        """Write a field's type and bounds as 1.x names them, with an error for a time of day, which 1.x's `time` is
        not, a list of anything but text, a length on anything but a string, a category with a `title`, and a field's
        `currency`, which 1.x's lack."""
        name, kind = field.get("name"), field.get("type")
        constraints = field.get("constraints") or {}
        categories = constraints.get("enum", []) + [d for d in [constraints.get("default")] if isinstance(d, dict)]
        if titled := next((c["name"] for c in categories if "title" in c), None):
            raise ValueError(
                (
                    f"Category `{titled}` of field `{name}` has a `title`, which 1.x does not support. Save in format "
                    f"2.0. {self.UNSUPPORTED_1X}"
                )
            )
        if "currency" in field:
            raise ValueError(
                (
                    f"Field `{name}` has a `currency`, which 1.x does not support. Save in format 2.0. "
                    f"{self.UNSUPPORTED_1X}"
                )
            )
        if kind == FieldType.LIST.value:
            if field.pop("itemType", FieldType.STRING.value) != FieldType.STRING.value:
                raise ValueError(
                    (
                        f"Field `{name}` is a list of typed items, which 1.x does not support: its `array` contains text. "
                        f"Save in format 2.0. {self.UNSUPPORTED_1X}"
                    )
                )
            field["type"] = FieldFamilies.ARRAY
        if kind == FieldType.TIME.value:
            raise ValueError(
                (
                    f"Field `{name}` is a time of day, which 1.x does not support: its `time` is a length of time. Save "
                    f"in format 2.0. {self.UNSUPPORTED_1X}"
                )
            )
        if kind == FieldType.DURATION.value:
            field["type"] = FieldType.TIME.value
        if not any(k in constraints for k in self.VALUES):
            return
        if kind != FieldType.STRING.value:
            raise ValueError(
                (
                    f"Field `{name}` limits the length of a `{kind}`, which 1.x does not support. Save in format 2.0. "
                    f"{self.UNSUPPORTED_1X}"
                )
            )
        if any(k in constraints for k in self.LENGTHS):
            raise ValueError(
                (
                    f"String field `{name}` limits both its value and its length, which 1.x does not support. Save in "
                    f"format 2.0. {self.UNSUPPORTED_1X}"
                )
            )
        field["constraints"] = {self.VALUES.get(k, k): v for k, v in constraints.items()}

    def name_schemas(self, value):
        """Give each embedded schema a checksum of its content, so two versions under one uuid are told apart.

        The checksum says which copy, not which came first: that is the edit history's latest `updated`. It leaves
        out the edit history, which changes on every save, and `release`, a label for people.
        """
        return self.walk(value, self.name_schema)

    def name_schema(self, value: dict) -> dict:
        for key in self.SCHEMAS:
            schema = value.get(key)
            if isinstance(schema, dict):
                content = {k: v for k, v in schema.items() if k not in self.UNHASHED}
                schema["checksums"] = [self.digest(content=content)]
        return value

    def digest(self, *, content: dict) -> dict:
        """The `definition` checksum of a definition's content: its JSON canonicalised by the
        [JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785) and hashed, so equal content gives one
        checksum whatever its keys' order."""
        value = hashlib.blake2b(rfc8785.dumps(content)).hexdigest()
        return self.checksum(value=value, content=ChecksumContent.DEFINITION)

    def drop_listed_terms(self, value):
        """Leave out the categories of a field referencing a term list, which come from the list as the schema loads, so
        a saved definition says the list once, by its reference; its default keeps only its identity and name, by which
        the list's term is found again."""

        def drop(field: dict) -> dict:
            if "termList" in field and isinstance(field.get("constraints"), dict):
                constraints = {k: v for k, v in field["constraints"].items() if k != "enum"}
                if isinstance(constraints.get("default"), dict):
                    default = constraints["default"]
                    constraints["default"] = {k: v for k, v in default.items() if k in CategoryModel.IDENTITY}
                field = {k: v for k, v in field.items() if k != "constraints"} | (
                    {"constraints": constraints} if constraints else {}
                )
            return field

        return self.walk(value, drop)

    def drop_empty_attributes(self, value):
        """Leave out a data source's empty `attributes`, which 1.x always wrote."""
        return self.walk(value, lambda d: {k: v for k, v in d.items() if not (k == "attributes" and v == {})})

    def drop_uuid(self, value):
        """Leave out every `uuid`, for comparing two definitions that differ only by them."""
        return self.walk(value, lambda d: {k: v for k, v in d.items() if k != "uuid"})
