"""Profiles: what differs per context (task, period, series) as TOML; plugins by dotted path."""
from __future__ import annotations

import importlib
import json
import tomllib
from pathlib import Path
from typing import Any, Callable


def load(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if not p.is_absolute() and not p.exists():
        p = Path(__file__).parent / "profiles" / p
    prof = tomllib.loads(p.read_text())
    prof["_dir"] = str(p.parent)
    return prof


def read_json(prof: dict, rel: str) -> Any:
    return json.loads((Path(prof["_dir"]) / rel).read_text())


def plugin(spec: str) -> Callable:
    """``package.module:function`` → the function (a date parser, a seed-list loader)."""
    mod, _, fn = spec.partition(":")
    return getattr(importlib.import_module(mod), fn)
