# SPDX-License-Identifier: BSD-3-Clause
from __future__ import annotations
from typing import TYPE_CHECKING

from whyqd.crosswalk.base.action import BaseAction
from whyqd.dtypes import FieldType
from whyqd.parsers.script import ScriptParser

if TYPE_CHECKING:
    import pandas as pd
    from whyqd.models import CategoryActionModel, CategoryStepModel, CategoryTermsModel, FieldModel
    from whyqd.reading.frame import FrameParser


class BaseCategoryAction(BaseAction):
    """Category Actions are support utilities for CATEGORY actions. These inherit from this base class which describes
    the core functions and methodology for this support Action.

    Actions should redefine `name`, `title`, `description`, and `structure`.

    `structure` is defined by these parameters:

    * `boolean`: terms will be unique.
    * `unique`: the specific columns effected by the morph, a `list` of `ColumnModel` or, rarely, `FieldModel`.

    A standard script is::

        "ACTION > 'destination_column::destination_category' < ['unique_term', 'unique_term', etc.]"

    Where the structure of the source array is defined by the ACTION.
    """

    def __init__(self) -> None:
        self._frame = None
        self.parser = ScriptParser()
        self.name = ""
        self.title = ""
        self.description = ""
        self.structure = []

    @property
    def frame(self) -> FrameParser:
        # The bridge loads the engine, which reading a definition must not
        if self._frame is None:
            from whyqd.reading.frame import FrameParser

            self._frame = FrameParser()
        return self._frame

    @property
    def settings(self) -> CategoryActionModel:
        """
        Returns the CategoryActionModel representation of the Action.

        Returns
        -------
        CategoryActionModel
            CategoryActionModel representation of an Action.
        """
        from whyqd.models import CategoryActionModel

        action_settings = {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "structure": self.structure,
        }
        return CategoryActionModel(**action_settings)

    def parse(self, *, script: str) -> CategoryTermsModel:
        """A script of the form `"ACTION > 'destination'::term < 'source'::[term, ...]"` split into its terms as
        written, each found in its schema later.

        Parameters:
          script: An action script.

        Raises:
          ValueError: If the source, the destination, or the destination's term is missing.
        """
        from whyqd.models import CategoryTermsModel

        root = self.parser.get_split_terms(script=script, by=self.parser.SOURCE)
        if len(root) != 2:
            raise ValueError(f"Category action script has no source terms ({script}).")
        source_terms = self.parser.get_split_terms(script=root[1], by=self.parser.PARAMETER)
        root = self.parser.get_split_terms(script=root[0], by=self.parser.DESTINATION)
        if len(root) != 2:
            raise ValueError(f"Category action script has no destination terms ({script}).")
        destination_terms = self.parser.get_split_terms(script=root[1], by=self.parser.PARAMETER)
        if len(destination_terms) != 2:
            raise ValueError(f"Category action script has no destination category term ({script}).")
        return CategoryTermsModel(
            action=root[0],
            destination=destination_terms[0],
            category=destination_terms[1],
            source=source_terms[0],
            source_category=source_terms[1] if len(source_terms) == 2 else None,
        )

    def typed(self, field: FieldModel) -> bool:
        """Whether a field declares a type other than text, so its cells are read as that type."""
        return bool(field.dtype) and field.dtype != FieldType.STRING.value

    def transform(self, *, df: pd.DataFrame, step: CategoryStepModel) -> pd.DataFrame:
        """The table with the destination's term set wherever the source holds an assigned term, or, where the one
        assigned term is a boolean, wherever the source holds a value or not; a destination of type `array` gains the
        term in each row's list. The destination field must hold the categories, so it must be a schema field.

        Parameters:
          df: The table.
          step: The action's script as parsed.

        Returns:
          The table, the destination written.
        """
        import numpy as np
        import pandas as pd

        destination, source, category, assigned = step.destination, step.source, step.category, step.assigned
        # Defaults
        default = None
        if destination.constraints and destination.constraints.default:
            default = destination.constraints.default.name
        if destination.name in df.columns and destination.dtype != "array":
            default = df[destination.name]
        # Conditions
        conditions = df[source.name]
        if len(assigned) == 1 and isinstance(assigned[0].name, bool):
            # Conditions are contingent on values in a column
            # A zero is absent unless the field's `zeroAsTrue` counts it, and a blank always is
            zero_counts = bool(source.constraints and source.constraints.zeroAsTrue)
            if self.typed(source):
                if pd.api.types.is_numeric_dtype(conditions) and not pd.api.types.is_bool_dtype(conditions):
                    conditions = conditions if zero_counts else conditions.replace({0: np.nan})
            else:
                conditions = self.frame.without_blanks(column=conditions)
            present = [not (pd.isnull(x) or (not x and not zero_counts)) for x in conditions.tolist()]
            conditions = pd.Series(present if assigned[0].name else [not p for p in present])
        else:
            if self.typed(source):
                from whyqd.reading.conformance import ConformanceParser

                array = ConformanceParser()
                conditions = conditions.map(lambda v: None if pd.isna(v) else array.as_item(v))
            conditions = conditions.isin([c.name for c in assigned])
        # Array-based categorisation adds additional terms to existing columns
        if destination.dtype == "array":
            new_column = []
            if destination.name in df.columns:
                new_column = [df[destination.name].tolist()]
            if destination.dtype == "array" and not conditions.empty:
                new_column.append(
                    [
                        [x] if not isinstance(x, list) else x
                        for x in np.where(conditions, category.name, default).tolist()
                    ]
                )
            # Sorted to avoid hashing errors later ...
            if len(new_column) > 1:
                # Moving sorting to the hashing function so we can maintain None's for ordered lists
                # Permits reconstruction of datasets using array transformations
                # https://stackoverflow.com/a/18411610
                # new_column = [sorted(list(set([c for clist in x for c in clist])), key=lambda x: (x is None, x)) for x in zip(*new_column)]
                new_column = [[c for clist in x for c in clist] for x in zip(*new_column, strict=False)]
            else:
                new_column = [[x] if not isinstance(x, list) else x for x in new_column[0]]
            # for n in new_column:
            #     if None in n:
            #         n.remove(None)
            df[destination.name] = new_column
        else:
            df[destination.name] = np.where(conditions, category.name, default)
        return df
