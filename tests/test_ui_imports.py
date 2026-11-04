import importlib
import pkgutil

import pytest

import exerair.ui as ui_pkg

MODULES = sorted(m.name for m in pkgutil.walk_packages(ui_pkg.__path__, prefix="exerair.ui."))


@pytest.mark.parametrize("name", MODULES)
def test_ui_module_imports_cleanly(name):
    importlib.import_module(name)
