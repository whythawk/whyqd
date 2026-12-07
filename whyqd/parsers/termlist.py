# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import ClassVar

from whyqd.config.settings import settings
from whyqd.dtypes import FindingKind, TermChange, TermValue
from whyqd.models import (
    CategoryModel,
    ChecksumModel,
    ConstraintsModel,
    FieldModel,
    FindingModel,
    ReferenceModel,
    TermListModel,
    TermModel,
)
from whyqd.models.identifier import IdentifierParser
from whyqd.parsers.definition import DefinitionParser
from whyqd.sources.location import LocationParser


class TermListParser:
    """Find the term list a citation names, by the checksum it pins: among the lists given, then among the copies held,
    then, only when asked, at the citation's `source`.

    A term list's checksum is of what the list says: its `definition` content without the wrangler's bookkeeping
    (`TermListModel.BOOKKEEPING`), so two copies of one list carry one checksum however they were named. Held copies sit in a folder, `settings.WHYQD_TERM_LISTS` unless another is given, each saved under its
    checksum, so two versions of a list sit side by side.

    Examples:
      ```python
      from whyqd.parsers.termlist import TermListParser

      lists = TermListParser()
      reference = lists.cite(model=edam_formats)
      lists.hold(model=edam_formats, directory="term-lists")
      lists.find(reference=reference, directory="term-lists")  # the held copy
      ```
    """

    SUFFIX = "termlist"
    # What a wrangler does about each change to a term a definition names, as a message ends
    ACTIONS: ClassVar[dict[TermChange, str]] = {
        TermChange.REMOVED: "name another of its terms, or keep the version cited",
        TermChange.RELABELLED: "name it by its IRI or code",
        TermChange.DEPRECATED: "assign the term that replaces it, or cite the version you mean",
    }

    def __init__(self) -> None:
        self.definitions = DefinitionParser()
        self.location = LocationParser()

    def checksum(self, *, model: TermListModel) -> ChecksumModel:
        """The checksum of what the list says, which a citation pins."""
        written = self.definitions.formats.write(model=model)
        return ChecksumModel(
            **self.definitions.formats.digest(
                content={k: v for k, v in written.items() if k not in TermListModel.BOOKKEEPING}
            )
        )

    def cite(self, *, model: TermListModel, source: str | None = None) -> ReferenceModel:
        """A citation of the list: where it is published or kept, its release, and its checksum.

        Parameters:
          model: The term list.
          source: Where the list is kept, for a private list, which has no IRI; a published list's IRI otherwise.

        Raises:
          ValueError: If the list has no IRI and no `source` is given.
        """
        source = source or model.iri
        if not source:
            raise ValueError(
                f"Term list `{model.name}` is private, with no IRI, so a citation cannot say where it is. Give its "
                "`source`, the path where it is kept. [whyqd:term-list-source]"
            )
        return ReferenceModel(source=source, version=model.release, checksum=self.checksum(model=model))

    def folder(self, *, directory: Path | str | None = None) -> Path | None:
        """The folder of held copies, `settings.WHYQD_TERM_LISTS` where none is given; `None` where neither names one."""
        named = directory or settings.WHYQD_TERM_LISTS
        return Path(named) if named else None

    def path(self, *, folder: Path, checksum: ChecksumModel) -> Path:
        return folder / f"{checksum.checksumValue}.{self.SUFFIX}"

    def hold(self, *, model: TermListModel, directory: Path | str | None = None) -> Path:
        """Save a copy of the list among the held copies, under its checksum.

        Raises:
          ValueError: If no folder is given and `settings.WHYQD_TERM_LISTS` names none.

        Returns:
          The held copy's path.
        """
        folder = self.folder(directory=directory)
        if folder is None:
            raise ValueError(
                f"No folder is named to hold term list `{model.name}`. Give a `directory`, or set `WHYQD_TERM_LISTS`. "
                "[whyqd:term-list-folder]"
            )
        folder.mkdir(parents=True, exist_ok=True)
        path = self.path(folder=folder, checksum=self.checksum(model=model))
        formats = self.definitions.formats
        self.definitions.save(text=formats.dumps(formats.write(model=model)), path=path)
        return path

    def find(
        self,
        *,
        reference: ReferenceModel,
        given: Iterable[TermListModel] = (),
        directory: Path | str | None = None,
        fetch: bool = False,
    ) -> TermListModel:
        """The list a citation names, by its checksum: one given, else a held copy, else, with `fetch`, the whyqd term
        list at the citation's `source`, held once fetched where a folder is named. A publisher's own file is never
        read here: import it first.

        Parameters:
          reference: The citation, with its checksum.
          given: Term lists to look among first.
          directory: The folder of held copies, where it is not `settings.WHYQD_TERM_LISTS`.
          fetch: Fetch the list where none given or held matches. Off unless asked, so no network is reached unasked.

        Raises:
          ValueError: If a list found differs from the checksum cited, or none is found.
        """
        given = list(given)
        for model in given:
            if self.checksum(model=model) == reference.checksum:
                return model
        folder = self.folder(directory=directory)
        held = self.path(folder=folder, checksum=reference.checksum) if folder else None
        if held is not None and held.exists():
            return self.matching(model=self.load(path=held), reference=reference, where=f"held at `{held}`")
        if fetch:
            with tempfile.TemporaryDirectory() as temporary:
                path = self.location.download(source=reference.source, directory=temporary)
                model = self.matching(model=self.load(path=path), reference=reference, where="fetched")
            if folder is not None:
                self.hold(model=model, directory=folder)
            return model
        for model in given:
            if (model.iri, model.release) == (reference.source, reference.version):
                self.matching(model=model, reference=reference, where="given")
        raise ValueError(
            f"Term list `{reference.source}`, version `{reference.version}`, is neither given nor held. Give it, hold "
            "it, or fetch it with `fetch=True`. [whyqd:term-list-missing]"
        )

    def resolve(
        self, *, fields: Iterable[FieldModel], given: Iterable[TermListModel] = (), fetch: bool = False
    ) -> dict[str, TermListModel]:
        """Give each field citing a term list the list's terms as its categories, the one place a list's terms reach a
        schema, so every reader of a field's categories reads them unchanged.

        Parameters:
          fields: A schema's fields, each citing a list given its categories in place.
          given: Term lists to look among first, before the held copies.
          fetch: Fetch a list where none given or held matches.

        Returns:
          The list each field cites, by the field's name.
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
        every load; a private term, with no IRI, by its list's source and its code. A retired term with no label is
        named by its IRI or code, so data or a script naming that still finds it."""
        identifier = IdentifierParser()
        return [
            CategoryModel(
                uuid=identifier.named(name=term.iri or f"{source}#{term.code}"),
                name=term.label or term.identifier,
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
                f"Field `{field.name}` defaults to `{given}`, which its term list `{field.termList.source}` lacks. Name "
                "one of its terms by label, code, or IRI. [whyqd:default-unknown]"
            )
        self.written(field=field, category=category)
        return category

    def written(self, *, field: FieldModel, category: CategoryModel) -> bool | str:
        """What a cell of `field` categorised as `category` holds: for a field citing a term list, the term's part its
        `termValue` names, its IRI where none is named and a private term's code in place of one; otherwise the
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
        return "with nothing named to replace it"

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
        """How a category a definition names reads in `model`, the list its field cites or moves to: removed, named by
        a label the list changes, or retired. Each is its change, what a message says of it, and the term to name
        instead, where there is one.

        Parameters:
          category: The category, as the list its field cites gives it.
          named: How the definition names it: its label, code, or IRI.
          model: The list to read it in.
        """
        term = self.term(model=model, category=category)
        version = f"`{model.name}` {model.release}"
        if term is None:
            return [(TermChange.REMOVED, f"which {version} does not hold", None)]
        found = []
        if named == category.name and named not in (category.iri, category.code) and term.label != named:
            label = f"changes to `{term.label}`" if term.label else "no longer gives"
            found.append((TermChange.RELABELLED, f"by a label {version} {label}", category.iri or category.code))
        if term.deprecated:
            replacement = term.replacedBy[0] if len(term.replacedBy) == 1 else None
            found.append((TermChange.DEPRECATED, f"retired in {version}, {self.instead(term=term)}", replacement))
        return found

    def load(self, *, path: Path) -> TermListModel:
        return self.definitions.build(kind=TermListModel, source=path)

    def matching(self, *, model: TermListModel, reference: ReferenceModel, where: str) -> TermListModel:
        """The list, if its checksum is the one cited.

        Raises:
          ValueError: If it differs, the list having changed since it was cited.
        """
        if self.checksum(model=model) != reference.checksum:
            raise ValueError(
                f"Term list `{reference.source}`, version `{reference.version}`, {where}, is not the copy cited: its "
                "checksum differs. Find the copy cited, or cite this one. [whyqd:term-list-changed]"
            )
        return model
