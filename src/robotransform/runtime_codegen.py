"""Copy the maintained runtime package without transforming source code."""
from importlib.resources import files


def runtime_files(package_name: str = "runtime") -> dict[str, str]:
    source = files("robotransform.runtime")
    return {
        f"{package_name}/{name}": source.joinpath(name).read_text(encoding="utf-8")
        for name in ("__init__.py", "components.py", "expressions.py")
    }
