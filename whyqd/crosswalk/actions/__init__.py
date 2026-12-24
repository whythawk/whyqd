# SPDX-License-Identifier: BSD-3-Clause
"""whyqd's own actions, each a module with a class named `Action`, found when this package is imported.

Each class inherits from one of the bases in `whyqd.crosswalk.base`, which describe what an action must define.
"""

import pkgutil
import importlib.util as _importlib_util
from pathlib import Path

__action_path__ = str(Path(__file__).resolve().parent)


def load_dynamic(name, module_path):
    """Import one module of this package by its name, and return its `Action`."""
    # https://bugs.python.org/issue43540
    module_path = f"{module_path}/{name}"
    if not module_path.endswith(".py"):
        module_path = f"{module_path}.py"
    spec = _importlib_util.spec_from_file_location(name, module_path)
    module = _importlib_util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Action


loaded = [load_dynamic(name, finder.path) for finder, name, _ispkg in pkgutil.iter_modules([__action_path__])]
actions = {action().name: action for action in loaded}
default_actions = [a for a in [actn().settings for actn in actions.values()]]
