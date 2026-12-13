"""Loads one scored entry (Mira or Renewal) read-only, so both can live in one process.

Both entries ship top-level modules named `chief`, `starter` and `demo`. For each entry we drop any
cached copies of those names, put the entry folder first on sys.path, import what we need, keep the
module objects, then take the folder off the path again. Nothing is written into the entry folders:
bytecode caching is turned off before any import.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import ModuleType
from typing import Dict, Iterable

SHARED_NAMES = ('chief', 'starter', 'demo')


def _forget_shared_modules() -> None:
    for name in list(sys.modules):
        if any(name == prefix or name.startswith(prefix + '.') for prefix in SHARED_NAMES):
            del sys.modules[name]


def load_entry(folder: Path, module_names: Iterable[str]) -> Dict[str, ModuleType]:
    """Import `module_names` from `folder` and return them by name. Raises ImportError with the folder named."""
    if not folder.is_dir():
        raise ImportError('Entry folder not found: %s' % folder)
    sys.dont_write_bytecode = True  # never touch the scored folders
    _forget_shared_modules()
    sys.path.insert(0, str(folder))
    try:
        return {name: importlib.import_module(name) for name in module_names}
    except Exception as error:
        raise ImportError('Could not import %s from %s: %s' % (list(module_names), folder, error)) from error
    finally:
        sys.path.remove(str(folder))
        _forget_shared_modules()  # the next entry must not pick up these copies
