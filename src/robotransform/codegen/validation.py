"""Check generated Python and its launcher/configuration contract."""
import ast
import json
from collections import Counter


def validate_python_bundle(output: dict[str, str]) -> None:
    modules = {}
    for filename, source in output.items():
        if filename.endswith(".py"):
            try:
                compile(source, filename, "exec")
                modules[filename] = ast.parse(source, filename)
            except SyntaxError as error:
                raise ValueError(f"rpclpy: invalid generated Python at {filename}:{error.lineno}: {error.msg}") from error

    required = {"main.py", "config.json", "nodes/__init__.py", "rpio_knowledge.py",
                "rpio_expressions.py", "requirements.txt"}
    if missing := required - output.keys():
        raise ValueError(f"rpclpy: missing generated files: {sorted(missing)}.")

    def classes(filename):
        return {item.name for item in modules[filename].body if isinstance(item, ast.ClassDef)}

    frames = classes("rpio_knowledge.py")
    expected_imports = Counter()
    for path, entry in json.loads(output["config.json"]).items():
        module, class_name = entry["module"], entry["class"]
        filename = module.replace(".", "/") + ".py"
        if filename not in modules or class_name not in classes(filename):
            raise ValueError(f"rpclpy: config.json node {path} references missing {class_name} in {filename}.")
        expected_imports[module, class_name] += 1
        for section in ("eventIn", "eventOut", "messageIn", "messageOut", "knowledgeIn", "knowledgeOut"):
            for item in entry["config"].get(section, {}).get("properties", []):
                frame = item["property"]["class"]
                if frame not in frames:
                    raise ValueError(f"rpclpy: config.json node {path} {section} references missing frame {frame}.")

    imports = Counter(
        (item.module, alias.name)
        for item in modules["main.py"].body
        if isinstance(item, ast.ImportFrom) and (item.module or "").startswith("nodes.")
        for alias in item.names
    )
    if imports != expected_imports:
        raise ValueError(f"rpclpy: main.py node imports disagree with config.json "
                         f"(missing: {list(expected_imports - imports)}, extra: {list(imports - expected_imports)}).")
