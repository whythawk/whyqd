# SPDX-License-Identifier: BSD-3-Clause
"""The `whyqd schema` commands."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import click
from pydantic import BaseModel, Field

from whyqd.cli.options import (
    AS_JSON,
    LIST_HELP,
    OUTPUT,
    REPLACE,
    SAVED,
    References,
    specified,
    extending,
    holds,
    kebab,
    quoted,
    referencing,
)
from whyqd.cli.terminal import Group, terminal
from whyqd.config.settings import settings
from whyqd.core import DataSourceDefinition, SchemaDefinition
from whyqd.core.termlist import TermListDefinition
from whyqd.dtypes import CellType, ExtensionKind, FieldFamilies, FieldType, SerialDate, TermValue
from whyqd.models import (
    ConstraintsModel,
    FieldModel,
    FindingModel,
    NumberFormatModel,
    PolicyModel,
    ProposalModel,
    RulesModel,
)
from whyqd.parsers.termlist import TermListParser


class Written(BaseModel):
    """A definition a command wrote, and how many fields it holds."""

    written: str = Field(..., description="The file written.")
    fields: int = Field(..., description="How many fields the schema has.")


class Shown(BaseModel):
    """A field of a schema, its categories counted and, only where asked for, named."""

    field: FieldModel = Field(..., description="The field, without its categories unless they were requested.")
    categories: int = Field(0, description="How many categories the field has.")


CHANGED = click.option(
    "--output",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Save the changed schema to this file, and leave FILE unchanged.",
)


@click.group(cls=Group)
def schema() -> None:
    """Define the fields of a source or destination schema, and how their values are coerced."""


@schema.command("derive")
@click.argument("data", type=SAVED)
@click.option("--name", help="The schema's name. Its file's name by default.")
@OUTPUT
@REPLACE
@AS_JSON
def schema_derive(data: Path, name: str | None, output: Path | None, replace: bool, as_json: bool) -> None:
    """Derive a source schema from DATA, a saved data source, with a text field for each column.

    The schema is saved as DATA's name ending in `.schema`, unless `--output` specifies another.
    """

    def call() -> Written:
        path = terminal.output(output or Path(f"{data.stem}.schema"), replace=replace)
        definition = SchemaDefinition()
        definition.set(schema={"name": name or path.stem})
        definition.derive_model(data=DataSourceDefinition(source=data).get)
        definition.save(path=path)
        return Written(written=str(path), fields=len(definition.fields.get_all()))

    terminal.run(call, as_json=as_json, render=lambda made: f"{made.fields} fields, each text.\nWrote {made.written}.")


NAMED = click.option(
    "--categories",
    "named",
    is_flag=True,
    help="Also list each category. Those derived from a source are cells of its data.",
)


def shown_field(field: FieldModel, *, named: bool, matching: str | None = None) -> Shown:
    """A field as a command shows it, its categories left out unless they are to be named, or those holding a text."""
    categories = (field.constraints.category if field.constraints else None) or []
    if categories and not (named and matching is None):
        kept = [c for c in categories if holds(matching, c.name, c.code, c.iri)] if matching is not None else None
        field = field.model_copy(update={"constraints": field.constraints.model_copy(update={"category": kept})})
    return Shown(field=field, categories=len(categories))


@schema.command("set")
@click.argument("file", type=SAVED)
@click.option("--title", help="A human-readable title.")
@click.option("--description", help="What the schema describes.")
@click.option(
    "--missing-value",
    "missing",
    multiple=True,
    help="Text that means there is no value, such as `..`. Replaces any specified before." + LIST_HELP,
)
@extending(ExtensionKind.TYPE)
@CHANGED
@REPLACE
@AS_JSON
@referencing
def schema_set(
    file: Path,
    title: str | None,
    description: str | None,
    missing: tuple[str, ...],
    extensions: tuple[str, ...],
    output: Path | None,
    replace: bool,
    references: References,
    as_json: bool,
) -> None:
    """Specify the missing values of FILE, a saved schema, such as `N/A`, or its title or description, or specify an
    extension type its fields will use."""
    change = {"title": title, "description": description, "missingValues": list(missing) or None}
    change = {key: value for key, value in change.items() if value is not None}
    if not (change or extensions):
        raise click.UsageError("Give something to change; `schema show` lists the schema.")

    def call() -> Written:
        path = terminal.output(output, replace=replace) if output else file
        definition = SchemaDefinition(source=file, **references.lists())
        if extensions:
            change["extensions"] = specified(extensions, kind=ExtensionKind.TYPE, held=definition.get.extensions)
        for key, value in change.items():
            setattr(definition.get, key, value)
        definition.save(path=path)
        return Written(written=str(path), fields=len(definition.fields.get_all()))

    terminal.run(call, as_json=as_json, render=lambda made: f"Wrote {made.written}.")


@schema.command("show")
@click.argument("file", type=SAVED)
@NAMED
@click.option(
    "--all",
    "every",
    is_flag=True,
    help="Show each name and policy whole, and, with `--categories`, each category on a line of its own.",
)
@AS_JSON
@referencing
def schema_show(file: Path, named: bool, every: bool, references: References, as_json: bool) -> None:
    """List the fields of FILE, a saved schema: the type of each, whether it is required, its categories, and its
    policy; then the schema's missing values, if it has any.

    A long name or list of categories is cut, unless you add `--all`. To find a category among many, use `schema field
    FILE NAME --matching TEXT`.
    """

    missing: list[str] = []

    def render(fields: list[Shown]) -> str:
        head, rows, listed = ["Field", "Type", "Required", "Categories", "Policy"], [], []
        for shown in fields:
            names = [str(c.name) for c in shown.field.constraints.category] if named and shown.categories else []
            listed.append([f"    {terminal.line(name)}" for name in names] if every else [])
            rows.append(
                [
                    shown.field.name,
                    shown.field.dtype,
                    "yes" if shown.field.constraints and shown.field.constraints.required else "",
                    ", ".join(names) if names and not every else shown.categories or "",
                    policy_text(shown.field),
                ]
            )
        top, *lines = terminal.table(head, rows, whole=every).split("\n")
        text = "\n".join([top, *(line for row, below in zip(lines, listed, strict=True) for line in (row, *below))])
        if missing:
            # Quoted, so empty text and spaces show
            text += f"\nMissing values: {', '.join(json.dumps(value, ensure_ascii=False) for value in missing)}"
        return text if every else text + cut(rows)

    def call() -> list[Shown]:
        definition = SchemaDefinition(source=file, **references.lists())
        missing.extend(definition.get.missingValues)
        return [shown_field(field, named=named) for field in definition.fields.get_all()]

    terminal.run(call, as_json=as_json, render=render)


def cut(rows: list[list[Any]]) -> str:
    """A line reporting how many names, lists of categories, and policies a schema's table cuts, or nothing."""
    width, found = settings.REPORT_CELL_WIDTH, []
    for place, one, many in (
        (0, "name", "names"),
        (3, "list of categories", "lists of categories"),
        (4, "policy", "policies"),
    ):
        if count := sum(len(terminal.line(row[place])) > width for row in rows):
            found.append(f"{count} {one if count == 1 else many}")
    listed = FindingModel.listed(found, limit=None)
    return f"\nCut at {width} characters: {listed}. Add `--all` to show them whole." if found else ""


def policy_text(field: FieldModel) -> str:
    """A field's policy as it is saved, on one line, or nothing."""
    if not field.policy:
        return ""
    return json.dumps(field.policy.model_dump(mode="json", by_alias=True, exclude_unset=True), ensure_ascii=False)


# A rule's option where its own name would mislead beside the others: a field's `currency` is a code, such as `GBP`, and a
# rule's is a mark in the text, such as `£`
RULES = {
    "currency": "currency-mark",
    "marks": "mark",
    "alternateFormats": "alternate-format",
    "cellFormats": "cell-format",
}
# The rules an option gives; those holding lists of names are given by `--policy`
RULED = [name for name in RulesModel.model_fields if name not in ("monthNames", "dayPeriods")]
NUMBERED = {"decimalChar": "decimal-char", "groupChar": "group-char", "pattern": "number-pattern"}
# What a policy option's value is passed under, before its part's name, so no part meets an option of the field's own
RULE, NUMBER = "rule_", "number_"


def policy_options(command: Callable) -> Callable:
    """Give a command an option for each part of a field's policy, named and described by its model."""
    for name in reversed(RULED):
        field = RulesModel.model_fields[name]
        option, kind = f"--{RULES.get(name, kebab(name))}", {"help": field.description}
        if field.annotation == list[str]:
            kind |= {"multiple": True, "help": field.description + LIST_HELP}
        elif name in ("exponent", "nonFinite"):
            option, kind["default"] = f"{option}/--no-{kebab(name)}", None
        elif name == "yearStart":
            kind["type"] = int
        elif name == "serial":
            kind["type"] = click.Choice([s.value for s in SerialDate])
        elif name == "cellFormats":
            kind = {
                "metavar": "PATTERN",
                "callback": lambda context, option, value: value and {CellType.DATE.value: value},
                "help": (
                    "The pattern by which a workbook's stored dates are coerced, if it differs from the text's: "
                    "`yyyy-dd-MM` for a column in which Excel exchanged the day and month of each date it stored."
                ),
            }
        command = click.option(option, f"{RULE}{name}", **kind)(command)
    for name, option in reversed(NUMBERED.items()):
        command = click.option(f"--{option}", f"{NUMBER}{name}", help=NumberFormatModel.model_fields[name].description)(
            command
        )
    return command


def policy_proposed(proposal: ProposalModel) -> str:
    """A line with the command that specifies the policy proposed for a field, and its evidence. A part that only
    `--policy` gives is one the field has already, which the command preserves."""
    policy = proposal.model_dump(mode="json")["value"]
    written, rules = policy.get("format"), policy.get("rules") or {}
    options = [("type", proposal.type), ("base", policy.get("base"))]
    options += [(NUMBERED[k], v) for k, v in written.items()] if isinstance(written, dict) else [("format", written)]
    for name in RULED:
        value = rules.get(name)
        if name == "cellFormats" and value:
            value = value[CellType.DATE.value]
        options += [(RULES.get(name, kebab(name)), one) for one in (value if isinstance(value, list) else [value])]
    parts = [
        f"--{'' if value else 'no-'}{option}" if isinstance(value, bool) else f"--{option} {quoted(str(value))}"
        for option, value in options
        if value is not None
    ]
    command = " ".join(["whyqd schema field SCHEMA", quoted(proposal.field), *parts])
    return f"Proposed: `{command}`. {proposal.evidence}"


@schema.command("field")
@click.argument("file", type=SAVED)
@click.argument("name")
@click.option("--add", is_flag=True, help="Add the field to the schema, after its other fields.")
@click.option(
    "--type",
    "dtype",
    metavar="TYPE",
    help=f"The field's type: {', '.join(t.value for t in FieldType)}; or an extension's, named `ext_…`.",
)
@click.option(
    "--item-type",
    type=click.Choice(sorted(FieldFamilies.ITEMS)),
    help="The type of the items in a `list` field. Text by default.",
)
@click.option("--title", help="A human-readable title.")
@click.option("--description", help="What the field contains.")
@click.option("--currency", help=FieldModel.model_fields["currency"].description)
@click.option("--required/--not-required", default=None, help=ConstraintsModel.model_fields["required"].description)
@click.option(
    "--format",
    "pattern",
    help="How the text is written: a date's pattern, such as `dd/MM/yyyy`, or a boolean's pair, such as `Y|N`.",
)
@click.option("--base", help=PolicyModel.model_fields["base"].description)
@policy_options
@click.option(
    "--policy",
    type=click.File("r", encoding=settings.FILE_ENCODING),
    help=(
        "A JSON file containing the field's whole policy, to replace its existing one. Any other option is added to it."
    ),
)
@click.option("--clear-policy", is_flag=True, help="Remove the field's policy, before any other option is applied.")
@click.option(
    "--categories-from",
    type=SAVED,
    help="Derive the field's categories from its column in this saved data source, without printing them.",
)
@click.option(
    "--categories-as-boolean",
    is_flag=True,
    help=(
        "Define the field's categories as `True`, for any value, and `False`, for a blank, so that `CATEGORISE` can "
        "assign a term to any value without listing them. In a number field, a zero is `False`."
    ),
)
@click.option(
    "--term-list", type=SAVED, help="Derive the field's categories from this saved term list, and reference it."
)
@click.option(
    "--term-list-source",
    metavar="PATH",
    help="The term list's location, for its reference. Its IRI by default, or the file of a private list.",
)
@click.option(
    "--term-value",
    type=click.Choice([value.value for value in TermValue]),
    help=FieldModel.model_fields["termValue"].description,
)
@NAMED
@click.option(
    "--matching", metavar="TEXT", help=("List only the categories containing this text, in upper or lower case.")
)
@CHANGED
@REPLACE
@AS_JSON
@referencing
def schema_field(
    file: Path,
    name: str,
    add: bool,
    dtype: str | None,
    item_type: str | None,
    title: str | None,
    description: str | None,
    currency: str | None,
    required: bool | None,
    pattern: str | None,
    base: str | None,
    policy: Any,
    clear_policy: bool,
    categories_from: Path | None,
    categories_as_boolean: bool,
    term_list: Path | None,
    term_list_source: str | None,
    term_value: str | None,
    named: bool,
    matching: str | None,
    output: Path | None,
    replace: bool,
    references: References,
    as_json: bool,
    **given: Any,
) -> None:
    """Show the field NAME of FILE, a saved schema, change it by the options specified, or add it by `--add`.

    Only what you specify is changed. The whole schema is validated before it is saved, so a change with an error leaves
    FILE unchanged. To preserve FILE, save the changed schema to another file by `--output`.

    A field is text until `--type` specifies another type. Its policy then defines how its text is coerced to that type:
    `--format` specifies a date's pattern, `--decimal-char` and `--group-char` a number's marks, and the other options
    anything else a cell may contain. Missing values, such as `N/A`, are specified for the whole schema, by `schema set
    --missing-value`.
    """
    rules = {key.removeprefix(RULE): value for key, value in given.items() if key.startswith(RULE)}
    rules = {key: list(v) if isinstance(v, tuple) else v for key, v in rules.items() if v not in (None, ())}
    number = {key.removeprefix(NUMBER): v for key, v in given.items() if key.startswith(NUMBER) and v is not None}
    if number and pattern:
        raise click.UsageError("`--format` is for a date or a boolean, and `--decimal-char` and its kin for a number.")
    if sum(map(bool, (categories_from, categories_as_boolean, term_list))) > 1:
        raise click.UsageError("Give one of `--categories-from`, `--categories-as-boolean`, and `--term-list`.")
    plain = {"type": dtype, "itemType": item_type, "title": title, "description": description}
    plain |= {"currency": currency, "termValue": term_value}
    plain = {key: value for key, value in plain.items() if value is not None}
    changed = bool(add or plain or rules or number or pattern or base or policy or clear_policy or required is not None)
    changed = changed or term_list is not None

    if output and not (changed or categories_from or categories_as_boolean):
        raise click.UsageError("`--output` is for a changed schema. Specify something to change.")

    def call() -> Shown:
        path = terminal.output(output, replace=replace) if output else file
        referenced = [TermListDefinition(source=term_list)] if term_list else []
        lists = references.lists(*referenced)
        definition = SchemaDefinition(source=file, **lists)
        if add:
            definition.fields.add(term={"name": name, "type": FieldType.STRING})
        field = definition.fields.found(name=name)
        change: dict[str, Any] = {"name": name, "type": field.dtype, **plain}
        for given_list in referenced:
            change["termList"] = given_list.reference(source=term_list_source or given_list.get.iri or str(term_list))
        if policy or clear_policy or rules or number or pattern or base:
            held = json.load(policy) if policy else {}
            if not (policy or clear_policy) and field.policy:
                held = field.policy.model_dump(mode="json", by_alias=True, exclude_unset=True)
            if number:
                was = held.get("format")
                held["format"] = (was if isinstance(was, dict) else {}) | number
            elif pattern:
                held["format"] = pattern
            if base:
                held["base"] = base
            if rules:
                held["rules"] = (held.get("rules") or {}) | rules
            change["policy"] = held or None
        if required is not None:
            constraints = field.constraints or ConstraintsModel()
            change["constraints"] = constraints.model_copy(update={"required": required})
        if changed:
            definition.fields.update(term=change)
        if term_list:
            # The field takes the list's terms as the schema is read, so the change is checked as a load would
            definition.set(schema=definition.get, **lists)
        if categories_from:
            definition.fields.set_categories(name=name, terms=DataSourceDefinition(source=categories_from).get_data())
        elif categories_as_boolean:
            definition.fields.set_categories(name=name, as_bool=True)
        if changed or categories_from or categories_as_boolean:
            definition.save(path=path)
        if term_list:
            references.owed(by=path, copy=term_list, parser=TermListParser(), reference=change["termList"])
        return shown_field(definition.fields.found(name=name), named=named, matching=matching)

    terminal.run(call, as_json=as_json, render=lambda shown: field_text(shown, named=named or matching is not None))


def field_text(shown: Shown, *, named: bool) -> str:
    """A field for a person: what it declares, a line each, and its categories, counted or named."""
    field, limits = shown.field, shown.field.constraints
    categories: Any = shown.categories
    if named and shown.categories:
        categories = f"{shown.categories}: {', '.join(str(c.name) for c in limits.category) or 'none matching'}"
    referenced = f"{field.termList.source} {field.termList.version}" if field.termList else None
    lines = [
        ("type", field.dtype),
        ("items", field.itemType),
        ("title", field.title),
        ("description", field.description),
        ("currency", field.currency),
        ("required", "yes" if limits and limits.required else None),
        ("term list", referenced),
        ("categories", categories or None),
        ("policy", policy_text(field) or None),
    ]
    return "\n".join([field.name, *(f"  {name}: {value}" for name, value in lines if value is not None)])
