# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from collections import Counter
from importlib.metadata import EntryPoint, PackageNotFoundError, entry_points, version

from packaging.specifiers import SpecifierSet
from packaging.version import Version
from pydantic import BaseModel

from whyqd.dtypes import ExtensionKind
from whyqd.models import CrosswalkModel, ExtensionModel, FindingModel, SchemaModel, UsedExtensionModel


class ExtensionParser:
    """Actions and types whyqd does not include, provided by installed packages.

    A package registers each through a Python
    [entry point](https://packaging.python.org/en/latest/specifications/entry-points/), in the group
    `whyqd.actions` or `whyqd.types`, named as a definition writes it, beginning `ext_` (`ExtensionModel`). A
    definition declares every extension it uses, and reading one fails, naming what is wrong, never falling back: a
    declared package that is not installed, an installed version outside the declared range, or two declarations of one
    name. An installed pre-release counts as installed, as the
    [version specifier standard](https://packaging.python.org/en/latest/specifications/version-specifiers/#handling-of-pre-releases)
    has it. An extension's class is loaded only when a definition uses it.

    An extension action subclasses one of whyqd's action bases, `BaseSchemaAction`, `BaseMorphAction`, or
    `BaseCategoryAction`, and sets its `name` to its entry point's, so it declares what whyqd asks of an action as
    whyqd's own actions do.

    Examples:
      ```python
      from whyqd.parsers.extension import ExtensionParser

      extensions = ExtensionParser()
      declaration = extensions.declare(name="EXT_NORMALISE_ADDRESS", kind="action")
      # ExtensionModel(name="EXT_NORMALISE_ADDRESS", kind="action", distribution="whyqd-postal", version=">=1.2.3,<2")
      action = extensions.load(declaration=declaration)
      ```
    """

    def declare(self, *, name: str, kind: ExtensionKind | str, distribution: str | None = None) -> ExtensionModel:
        """Declare an installed extension, accepting its installed version up to the next major one.

        Parameters:
          name: The action's or type's name.
          kind: `action` or `type`.
          distribution: The package providing it; needed only where two installed packages provide the name.

        Raises:
          ValueError: If its name lacks the `ext_` prefix, no installed package provides it, or several do and
            `distribution` does not say which.
        """
        ExtensionModel.is_prefixed(name)
        kind = ExtensionKind(kind)
        found = [
            e for e in entry_points(group=kind.group, name=name) if not distribution or e.dist.name == distribution
        ]
        if not found:
            raise ValueError(
                f"No installed package provides the {kind.value} `{name}` in `{kind.group}`. Install the one that "
                "does. [whyqd:extension-not-provided]"
            )
        if len(found) > 1:
            raise ValueError(
                (
                    f"Several packages provide the {kind.value} `{name}`: {', '.join((e.dist.name for e in found))}. "
                    "Specify the one to use as `distribution`. [whyqd:extension-ambiguous]"
                )
            )
        installed = Version(found[0].dist.version)
        return ExtensionModel(
            name=name,
            kind=kind,
            distribution=found[0].dist.name,
            version=f">={installed},<{installed.major + 1}",
        )

    def check(self, *, model: BaseModel) -> None:
        """Raise an error for a definition whose extensions, or those of any schema or crosswalk it holds, cannot be
        used here."""
        declared = self.declared(model)
        names = Counter((e.kind, e.name) for e in declared)
        for (kind, name), count in names.items():
            if count > 1:
                raise ValueError(
                    f"The {kind} `{name}` is specified {count} times. Specify it once. [whyqd:extension-repeated]"
                )
        for extension in declared:
            try:
                installed = version(extension.distribution)
            except PackageNotFoundError:
                raise ValueError(
                    f"The {extension.kind} `{extension.name}` needs `{extension.distribution}`, which is not "
                    "installed. Install it. [whyqd:extension-missing]"
                ) from None
            if not SpecifierSet(extension.version).contains(installed, prereleases=True):
                raise ValueError(
                    f"The {extension.kind} `{extension.name}` needs `{extension.distribution}` "
                    f"{extension.version}, and {installed} is installed. Install a version in that range. "
                    "[whyqd:extension-version]"
                )
            self.entry_point(declaration=extension)

    def entry_point(self, *, declaration: ExtensionModel) -> EntryPoint:
        """The entry point by which the declared package provides the extension.

        Raises:
          ValueError: If the declared package does not provide it.
        """
        group = ExtensionKind(declaration.kind).group
        found = [e for e in entry_points(group=group, name=declaration.name) if e.dist.name == declaration.distribution]
        if not found:
            raise ValueError(
                (
                    f"`{declaration.distribution}` does not provide the {declaration.kind} `{declaration.name}` in `"
                    f"{group}`. Correct the extension's `distribution`. [whyqd:extension-not-provided]"
                )
            )
        return found[0]

    def load(self, *, declaration: ExtensionModel) -> type:
        """The class a declared extension provides, imported only now.

        Parameters:
          declaration: The extension, as a definition declares it.

        Returns:
          The class its entry point names.

        Raises:
          ValueError: If its package does not provide it; if an action subclasses none of whyqd's action bases or
            names itself otherwise than its entry point; or if a type does not subclass `BaseExtensionType`.
        """
        # Imported here, since the action bases import whyqd's parsers, and the type's base the engine
        from whyqd.crosswalk.base import BaseCategoryAction, BaseMorphAction, BaseSchemaAction
        from whyqd.reading.extension import BaseExtensionType

        point = self.entry_point(declaration=declaration)
        extension = point.load()
        action = declaration.kind == ExtensionKind.ACTION.value
        bases = (BaseSchemaAction, BaseMorphAction, BaseCategoryAction) if action else (BaseExtensionType,)
        if not (isinstance(extension, type) and issubclass(extension, bases)):
            named = FindingModel.listed([f"`{base.__name__}`" for base in bases], limit=None)
            raise ValueError(
                f"`{point.value}`, the {declaration.kind} `{declaration.name}` in `{declaration.distribution}`, does "
                f"not subclass {'any of ' if action else ''}{named}. Its package must. [whyqd:extension-interface]"
            )
        if not action:
            return extension
        if (named := extension().name) != declaration.name:
            raise ValueError(
                (
                    f"The action `{declaration.name}` in `{declaration.distribution}` has the name `{named}`. Its package "
                    "must name it as its entry point does. [whyqd:extension-name]"
                )
            )
        return extension

    def used(self, *, declaration: ExtensionModel, data: str | None = None) -> UsedExtensionModel:
        """A declared extension as a run used it: its installed version exact, and the data it reported running with.

        Parameters:
          declaration: The extension, as a definition declares it.
          data: What it ran with apart from its code, as it reports it.
        """
        installed = version(declaration.distribution)
        return UsedExtensionModel(**declaration.model_dump(exclude={"version"}), version=f"=={installed}", data=data)

    def declared(self, model: BaseModel) -> list[ExtensionModel]:
        """Every declaration in a schema or crosswalk, and in those it embeds; a transform's record is not one."""
        found = list(model.extensions) if isinstance(model, (SchemaModel, CrosswalkModel)) else []
        for name in type(model).model_fields:
            value = getattr(model, name)
            if isinstance(value, (SchemaModel, CrosswalkModel)):
                found += self.declared(value)
        return found
