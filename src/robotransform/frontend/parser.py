import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Iterator

import arklog
from textx import metamodel_from_str

from robotransform.frontend.model import Package, all_concepts
from robotransform.frontend.processors import processors


class MissingImportError(FileNotFoundError):
    def __init__(self, paths: Iterable[Path]):
        self.paths = tuple(paths)
        imports = ", ".join(str(path) for path in self.paths)
        super().__init__(f"The following RoboChart imports do not exist: {imports}.")


@dataclass
class Store:
    packages: Iterable[Path]
    missing_imports: list[Path] = field(default_factory=list, init=False)

    def __iter__(self) -> Iterator[Path]:
        if isinstance(self.packages, Path):
            yield self.packages
            return
        yield from self.packages

    def _is_known(self, path: Path, visited: dict[Path, Package]) -> bool:
        """Report whether ``path`` was already resolved, parsed, or found missing.

        RoboChart imports are resolved through the filesystem, so the authoritative
        identity of an import is the file it points at -- not the spelling of the
        ``Path`` used to reach it.  ``Path.__eq__``/``Path.__hash__`` are
        case-sensitive, yet case-insensitive volumes (Windows, macOS, or a mounted
        Windows drive) map several spellings onto one file.  A package importing
        itself under a different capitalisation would therefore be parsed twice and
        surface as two copies of the same AADL package, which codegen rejects as a
        module-name collision.  Compare with ``os.path.samefile`` so the
        filesystem, rather than the path spelling, decides.
        """
        if path in visited or path in self.missing_imports:
            return True
        try:
            return any(os.path.samefile(path, known) for known in visited)
        except OSError:
            # Path is absent or unreadable: no existing file can match it.
            return False

    def parse_imports(self, package: Package, parent_path: Path, visited: dict[Path, Package]):
        stack = [package]
        while stack:
            current_package = stack.pop()
            for imp in current_package.imports:
                name = imp.name.name.parts[0]
                path = parent_path / f"{name}.rct"

                if any(str(loaded.name) == name for loaded in visited.values()):
                    continue
                if self._is_known(path, visited):
                    continue
                if not path.exists():
                    arklog.debug(f"The import does not exist: {path}.")
                    self.missing_imports.append(path)
                    continue

                sub_package = parse_robochart(path)
                visited[path] = sub_package  # mark visited immediately
                stack.append(sub_package)

        return visited

    def load(self, imports: bool = True, strict_imports: bool = False) -> dict[Path, Package]:
        visited: dict[Path, Package] = {}
        self.missing_imports.clear()

        for path in self:
            if not self._is_known(path, visited):
                package = parse_robochart(path)
                visited[path] = package  # mark visited immediately
                if imports:
                    visited |= self.parse_imports(package, path.parent, visited)

        if strict_imports and self.missing_imports:
            raise MissingImportError(self.missing_imports)
        return visited


class MapleKStore(Store):
    """Load the six MAPLE-K role files and optional shared packages for RPIO."""

    def __init__(
        self, monitor: Path, analysis: Path, plan: Path, legitimate: Path,
        execute: Path, knowledge: Path, additional: Iterable[Path] | None = None,
    ):
        self.monitor = monitor
        self.analysis = analysis
        self.plan = plan
        self.legitimate = legitimate
        self.execute = execute
        self.knowledge = knowledge
        super().__init__((monitor, analysis, plan, legitimate, execute, knowledge, *(additional or ())))


def find_missing_imports(source: Store | Path) -> list[Path]:
    store = source if isinstance(source, Store) else Store((source,))
    store.load()
    return list(store.missing_imports)


@lru_cache(maxsize=1)
def get_robochart_metamodel(name: str = "robochart.tx"):
    arklog.debug(f"Loading ({name}) metamodel.")
    metamodel_path = Path(__file__).resolve().parent / name
    metamodel = metamodel_from_str(
        metamodel_path.read_text(encoding="utf-8"), classes=all_concepts(), memoization=True, autokwd=True,
    )
    metamodel.register_obj_processors(processors)
    return metamodel


def parse_robochart(source: Path | str) -> Package:
    arklog.debug(f"Parsing ({source}).")
    metamodel = get_robochart_metamodel()
    data = source.read_text(encoding="utf-8") if isinstance(source, Path) else source
    model = metamodel.model_from_str(data)
    model._source_text = data
    model._source_path = source.resolve() if isinstance(source, Path) else None
    return model
