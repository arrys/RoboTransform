import io
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Iterator, Optional, Union

import arklog
from jinja2 import Environment, FileSystemLoader, Template
from textx import metamodel_from_str

from robotransform.concepts import Package, all_concepts
from robotransform.filters import type_to_aadl_type
from robotransform.processors import processors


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

    def parse_imports(self, package: Package, parent_path: Path, visited: dict[Path, Package]):
        stack = [package]
        while stack:
            current_package = stack.pop()
            for imp in current_package.imports:
                name = imp.name.name.parts[0]
                path = parent_path / f"{name}.rct"

                if any(str(loaded.name) == name for loaded in visited.values()):
                    continue
                if path in visited or path in self.missing_imports:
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
            if path not in visited:
                package = parse_robochart(path)
                visited[path] = package  # mark visited immediately
                if imports:
                    visited |= self.parse_imports(package, path.parent, visited)

        if strict_imports and self.missing_imports:
            raise MissingImportError(self.missing_imports)
        return visited


def find_missing_imports(source: Store | Path) -> list[Path]:
    store = source if isinstance(source, Store) else Store((source,))
    store.load()
    return list(store.missing_imports)


@dataclass
class MapleKStore(Store):
    monitor: Path
    analysis: Path
    plan: Path
    legitimate: Path
    execute: Path
    knowledge: Path

    def __init__(self, monitor: Path, analysis: Path, plan: Path, legitimate: Path, execute: Path, knowledge: Path,
                 additional: Optional[Iterable[Path]] = None):
        self.monitor = monitor
        self.analysis = analysis
        self.plan = plan
        self.legitimate = legitimate
        self.execute = execute
        self.knowledge = knowledge
        self.packages = [monitor, analysis, plan, legitimate, execute, knowledge]
        self.missing_imports = []
        if additional is not None:
            self.packages += additional

    def verify(self):
        pass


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


@lru_cache(maxsize=3)
def get_template(name: str) -> Template:
    environment = Environment(loader=FileSystemLoader(Path(__file__).resolve().parent / "templates"))
    environment.filters["type_to_aadl_type"] = type_to_aadl_type  # For use with pipes
    templates = {
        "messages": "messages.aadl.jinja",
        "logical": "logical.aadl.jinja",
    }
    if found := templates.get(name):
        return environment.get_template(found)
    else:
        raise ValueError(f"No template found for name ({name}).")


def write_output(data: str, output: Optional[Union[io.TextIOBase, Path, str]] = None) -> str:
    if output is None:
        return data
    if isinstance(output, (str, Path)):
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(data)
    elif isinstance(output, io.TextIOBase):
        output.write(data)
        output.flush()
    else:
        raise TypeError(f"Unsupported output type ({type(output)}).")
    return data
