"""Write generated artifacts while preserving editable operation regions."""
from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import TextIO

_START = re.compile(r"^[ \t]*# <robotransform:operation name=(.+)>[ \t]*$", re.MULTILINE)
_END = re.compile(r"^[ \t]*# </robotransform:operation>[ \t]*$", re.MULTILINE)


def _regions(source: str) -> dict[tuple[str, str], tuple[int, int]]:
    regions = {}
    previous_end = 0
    classes = [(node.lineno, node.end_lineno, node.name) for node in ast.parse(source).body if isinstance(node, ast.ClassDef)]
    for start in _START.finditer(source):
        end = _END.search(source, start.end())
        if end is None or start.start() < previous_end:
            raise ValueError("Malformed operation region markers.")
        name = ast.literal_eval(start.group(1))
        line = source.count('\n', 0, start.start()) + 1
        owner = next((name for first, last, name in classes if first <= line <= last), "")
        if not isinstance(name, str):
            raise ValueError("Invalid operation region name.")
        key = (owner, name)
        if key in regions:
            raise ValueError(f"Duplicate operation region {key!r}.")
        regions[key] = (start.end(), end.start())
        previous_end = end.end()
    if len(list(_END.finditer(source))) != len(regions):
        raise ValueError("Unmatched operation region end marker.")
    return regions


def preserve_operations(generated: str, existing: str) -> str:
    old, new = _regions(existing), _regions(generated)
    removed = old.keys() - new.keys()
    if removed:
        raise ValueError(f"Generation would remove operation regions: {sorted(removed)!r}.")
    for name, (start, end) in sorted(new.items(), key=lambda item: item[1][0], reverse=True):
        if name in old:
            old_start, old_end = old[name]
            generated = generated[:start] + existing[old_start:old_end] + generated[end:]
    return generated


def write_output(data: str, output: str | Path | TextIO | None = None) -> str:
    """Write one generated artifact using the RPIO workflow's writer API."""
    if isinstance(output, (str, Path)):
        target = Path(output)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.suffix == ".py":
            write_generated_files(target.parent, {target.name: data})
        else:
            target.write_text(data, encoding="utf-8")
    elif output is not None:
        output.write(data)
        output.flush()
    return data


def write_generated_files(output: str | Path, files: dict[str, str]) -> None:
    """Validate all files before writing; preserve named Python operation bodies."""
    root = Path(output).resolve()
    prepared = {}
    for filename, source in files.items():
        target = (root / filename).resolve()
        if not target.is_relative_to(root) or target == root:
            raise ValueError(f"Generated filename escapes the output directory: {filename!r}")
        if target.suffix == ".py":
            if target.exists():
                source = preserve_operations(source, target.read_text(encoding="utf-8"))
            compile(source, filename, "exec")
        prepared[target] = source
    for target, source in prepared.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source, encoding="utf-8")
