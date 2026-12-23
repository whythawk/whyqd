# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections import Counter
from collections.abc import Iterable
from typing import ClassVar

from whyqd.dtypes import FindingKind, TermChange, TermValue
from whyqd.models import (
    CategoryModel,
    ConstraintsModel,
    FieldModel,
    FindingModel,
    TermListModel,
    TermModel,
)
from whyqd.models.identifier import IdentifierParser
from whyqd.parsers.reference import ReferenceParser


class TermListParser(ReferenceParser):
    """Find the term list a reference names, by the checksum it pins (as `ReferenceParser` finds any referenced
    definition), and read its terms into a field: its categories, what a categorised cell holds, a default, and a term's
    changes from one version to another.

    Examples:
      ```python
      from whyqd.parsers.termlist import TermListParser

      lists = TermListParser()
      reference = lists.reference(model=edam_formats)
      lists.store(model=edam_formats, directory="store")
      lists.find(reference=reference, directory="store")  # the stored copy
      ```
    """

    KIND = TermListModel
    SUFFIX = "termlist"
    NOUN = "Term list"
    # What a wrangler does about each change to a term a definition names, as a message ends
    ACTIONS: ClassVar[dict[TermChange, str]] = {
        TermChange.REMOVED: "use another of its terms, or continue to reference the earlier version",
        TermChange.RELABELLED: "use its IRI or code",
        TermChange.DEPRECATED: "assign the term that replaces it, or reference the version you mean",
    }

    def resolve(
        self, *, fields: Iterable[FieldModel], given: Iterable[TermListModel] = (), fetch: bool = False
    ) -> dict[str, TermListModel]:
        """Give each field referencing a term list the list's terms as its categories, the one place a list's terms
        reach a schema, so every reader of a field's categories reads them unchanged.

        Parameters:
          fields: A schema's fields, each referencing a list given its categories in place.
          given: Term lists to look among first, before the stored copies.
          fetch: Fetch a list where none given or stored matches.

        Returns:
          The list each field references, by the field's name.
        """
        given = list(given)
        lists = {}
        for field in fields:
            if field.termList is None:
                continue
            model = self.find(reference=field.termList, given=given, fetch=fetch)
            constraints = field.constraints or ConstraintsModel()
            constraints.category = self.categories(model=model, source=field.termList.source)
            if constraints.default is not None:
                constraints.default = self.default(field=field, categories=constraints.category)
            field.constraints = constraints
            lists[field.name] = model
        return lists

    def categories(self, *, model: TermListModel, source: str) -> list[CategoryModel]:
        """A list's terms as a field's categories, each identified by a UUID from its IRI, so it is the same category at
        every load; a private term, with no IRI, by its list's source and its code. A retired term with no label, or
        with one that another term has, is named by its IRI or code, so data or a script naming that still finds it."""
        identifier = IdentifierParser()
        labels = Counter(term.label for term in model.terms)
        return [
            CategoryModel(
                uuid=identifier.named(name=term.iri or f"{source}#{term.code}"),
                name=term.identifier if term.deprecated and labels[term.label] > 1 else term.label or term.identifier,
                code=term.code,
                iri=term.iri,
                description=term.description,
            )
            for term in model.terms
        ]

    def default(self, *, field: FieldModel, categories: list[CategoryModel]) -> CategoryModel:
        """A field's default as the list's own category, found by its label, code, or IRI, so it is written as every
        term of the list is.

        Raises:
          ValueError: If the list has no such term, or the field writes a code the term lacks.
        """
        given = field.constraints.default.name
        category = next((c for c in categories if given in (c.name, c.code, c.iri)), None)
        if category is None:
            raise ValueError(
                (
                    f"Field `{field.name}` has the default `{given}`, which is not in its term list `"
                    f"{field.termList.source}`. Use one of its terms, by label, code, or IRI. [whyqd:default-unknown]"
                )
            )
        self.written(field=field, category=category)
        return category

    def written(self, *, field: FieldModel, category: CategoryModel) -> bool | str:
        """What a cell of `field` categorised as `category` holds: for a field referencing a term list, the term's part
        its `termValue` names, its IRI where none is named and a private term's code in place of one; otherwise the
        category's name.

        Raises:
          ValueError: If the field writes codes and the term has none.
        """
        if field.termList is None or field.termValue == TermValue.LABEL:
            return category.name
        if field.termValue == TermValue.CODE:
            if category.code is None:
                raise ValueError(
                    f"Field `{field.name}` writes each term's code, but `{category.name}` has none in its term list. "
                    "Set its `termValue` to `iri` or `label`. [whyqd:term-value-missing]"
                )
            return category.code
        return category.iri or category.code

    def term(self, *, model: TermListModel, category: CategoryModel) -> TermModel | None:
        """The list's term a category stands for, by its IRI, else its code."""
        return next((t for t in model.terms if t.identifier == (category.iri or category.code)), None)

    def instead(self, *, term: TermModel) -> str:
        """What a retired term's list names in its place, as a message says it."""
        if term.replacedBy:
            return f"replaced by {FindingModel.listed([f'`{i}`' for i in term.replacedBy])}"
        if term.consider:
            return f"with {FindingModel.listed([f'`{i}`' for i in term.consider])} to consider"
        return "with no term specified to replace it"

    def changes(self, *, was: TermListModel, now: TermListModel) -> list[FindingModel]:
        """Each term that differs from one version of a list to another, each a fact: retired, removed, relabelled, or
        added, by its IRI, or its code in a private list."""
        before = {term.identifier: term for term in was.terms}
        after = {term.identifier: term for term in now.terms}
        found = []

        def fact(change: TermChange, identifier: str, says: str) -> None:
            message = f"From `{was.name}` {was.release} to {now.release}, `{identifier}` {says}."
            found.append(FindingModel(code=change.value, kind=FindingKind.FACT, message=message))

        for identifier, term in before.items():
            later = after.get(identifier)
            if later is None:
                fact(TermChange.REMOVED, identifier, "is removed")
                continue
            if later.deprecated and not term.deprecated:
                fact(TermChange.DEPRECATED, identifier, f"is retired, {self.instead(term=later)}")
            if term.label and later.label and term.label != later.label:
                fact(TermChange.RELABELLED, identifier, f"is relabelled from `{term.label}` to `{later.label}`")
        for identifier in after:
            if identifier not in before:
                fact(TermChange.ADDED, identifier, "is added")
        return found

    def named(
        self, *, category: CategoryModel, named: bool | str, model: TermListModel
    ) -> list[tuple[TermChange, str, str | None]]:
        """How a category a definition names reads in `model`, the list its field references or moves to: removed, named
        by a label the list changes, or retired. Each is its change, what a message says of it, and the term to name
        instead, where there is one.

        Parameters:
          category: The category, as the list its field references gives it.
          named: How the definition names it: its label, code, or IRI.
          model: The list to read it in.
        """
        term = self.term(model=model, category=category)
        version = f"`{model.name}` {model.release}"
        if term is None:
            return [(TermChange.REMOVED, f"which {version} does not contain", None)]
        found = []
        if named == category.name and named not in (category.iri, category.code) and term.label != named:
            label = f"changes to `{term.label}`" if term.label else "no longer contains"
            found.append((TermChange.RELABELLED, f"by a label {version} {label}", category.iri or category.code))
        if term.deprecated:
            replacement = term.replacedBy[0] if len(term.replacedBy) == 1 else None
            found.append((TermChange.DEPRECATED, f"retired in {version}, {self.instead(term=term)}", replacement))
        return found
