from __future__ import annotations

from importlib.resources import files


def render_runtime() -> str:
    """Bundle the maintained Python modules into a dependency-free runtime.

    There is one expression parser and one evaluator in the source tree. The
    deployment artifact embeds those exact modules, so it needs no RoboTransform
    installation, textX, Jinja, or access to the original RoboChart model.
    """
    import ast

    sources = []
    for path in ("expressions/syntax.py", "expressions/runtime.py", "runtime.py"):
        source = files("robotransform").joinpath(path).read_text(encoding="utf-8")
        lines = source.splitlines(keepends=True)
        for node in ast.parse(source).body:
            if isinstance(node, ast.ImportFrom) and (
                node.module == "__future__" or node.level or (node.module or "").startswith("robotransform")
            ):
                for index in range(node.lineno - 1, node.end_lineno):
                    lines[index] = ""
        sources.append("".join(lines))
    return "from __future__ import annotations\n\n" + "\n\n".join(sources)
