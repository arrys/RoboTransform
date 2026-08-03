from __future__ import annotations

from importlib.resources import files


def render_runtime() -> str:
    template = files("robotransform").joinpath("templates/runtime.py.jinja")
    return template.read_text(encoding="utf-8")

