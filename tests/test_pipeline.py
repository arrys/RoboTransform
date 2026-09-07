import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from robotransform.aadl import AADLPackage, ComponentType, SubprogramAccess
from robotransform.aadl_io import AADLModelError, dumps_aadl, load_aadl, loads_aadl
from robotransform.aadl_to_python import PythonCodegenOptions, generate_python_from_aadl
from robotransform.output import write_generated_files
from robotransform.pipeline import generate_python
from robotransform.robochart_to_aadl import generate_aadl_bundle, generate_aadl_model
from robotransform.runtime_codegen import runtime_files

DATA = Path(__file__).parent / "data"


def test_runtime_modules_are_copied_unchanged():
    from importlib.resources import files

    generated = generate_python_from_aadl(AADLPackage('Example'), PythonCodegenOptions(runtime_module='support'))
    for path, source in runtime_files('support').items():
        assert source == files('robotransform.runtime').joinpath(Path(path).name).read_text(encoding='utf-8')
        assert generated[path] == source
    assert 'support.py' not in generated


def test_expression_handoff_replays_without_repository_imports(tmp_path):
    subprocess.run([sys.executable, '-m', 'tests.export_expressions', '--output', str(tmp_path)], check=True)
    replay = subprocess.run(
        [sys.executable, '-I', str(tmp_path / 'run_cases.py')],
        cwd=tmp_path, check=True, capture_output=True, text=True,
    )
    assert 'Matched 511 rows' in replay.stdout
    assert '65 compile-rejected' in replay.stdout


@pytest.fixture
def tmp_path():
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        yield Path(directory)


@pytest.mark.parametrize("fixture", sorted((DATA / "artificial").glob("*.rct")), ids=lambda p: p.stem)
def test_lossless_aadl_boundary(fixture, tmp_path):
    model = generate_aadl_model(fixture)
    serialized = dumps_aadl(model)
    assert loads_aadl(serialized) == model
    assert dumps_aadl(loads_aadl(serialized)) == serialized
    bundle = generate_aadl_bundle(fixture)
    for package in model:
        assert bundle[f"{package.name}.aadl"] == package.to_aadl() + "\n"
    path = tmp_path / "model.aadl.json"
    path.write_text(bundle["model.aadl.json"], encoding="utf-8")
    assert load_aadl(path) == model
    assert generate_python_from_aadl(path) == generate_python(fixture)


def test_cli_stages_work_after_source_is_removed(tmp_path):
    model = tmp_path / "Counter.rct"
    model.write_text("""package Counter
stm Counter {
  var value: int = 0
  initial i
  state Idle {}
  state Done {}
  transition init { from i to Idle }
  transition count { from Idle to Done action value = value + 1 }
}
""", encoding="utf-8")
    aadl = tmp_path / "aadl"
    python = tmp_path / "python"
    subprocess.run([sys.executable, "-m", "robotransform", "to-aadl", str(model), "--output", str(aadl)], check=True)
    model.unlink()
    subprocess.run([sys.executable, "-m", "robotransform", "to-python", str(aadl / "model.aadl.json"),
                    "--output", str(python)], check=True)
    # Isolated Python imports only the generated directory, not this repository.
    script = f"""import sys
sys.path.insert(0, {str(python)!r})
from counter import Counter
machine = Counter()
machine.step(machine.enabled()[0])
assert machine.value == 1
assert machine.state == 'Done'
"""
    subprocess.run([sys.executable, "-I", "-c", script], check=True)


def test_backend_and_expressions_do_not_import_frontend():
    source = Path(__file__).parents[1] / "src"
    script = f"""import sys
sys.path.insert(0, {str(source)!r})
import builtins
original_import = builtins.__import__
def isolated_import(name, *args, **kwargs):
    assert name.split('.')[0] not in ('textx', 'jinja2', 'arklog')
    assert name not in ('robotransform.utils', 'robotransform.robochart_to_aadl')
    return original_import(name, *args, **kwargs)
builtins.__import__ = isolated_import
from robotransform.expressions import evaluate_expression
from robotransform.aadl_to_python import generate_python_from_aadl
from robotransform.aadl import AADLPackage
assert evaluate_expression('if true then 1 else 2 end') == 1
generate_python_from_aadl(AADLPackage('Independent'))
"""
    subprocess.run([sys.executable, "-I", "-c", script], check=True)


@pytest.mark.parametrize("change", [
    lambda doc: doc.update(version=999),
    lambda doc: doc.update(version=True),
    lambda doc: doc.update(schema="other"),
    lambda doc: doc.update(packages="invalid"),
    lambda doc: doc["packages"][0].update(name=3),
    lambda doc: doc["packages"][0].update(unknown="field"),
    lambda doc: doc["packages"][0].update({"$type": "RoboChartPackage"}),
    lambda doc: doc["packages"].append(doc["packages"][0]),
])
def test_invalid_interchange_is_rejected(change):
    document = json.loads(dumps_aadl([AADLPackage("Example")]))
    change(document)
    with pytest.raises(AADLModelError):
        loads_aadl(json.dumps(document))


def test_rpio_style_regeneration_preserves_operation_bodies(tmp_path):
    model = AADLPackage("Operations")
    for name in ("A", "B"):
        model.public_types[name] = ComponentType(name, "process", features={"run": SubprogramAccess("run")})
    files = generate_python_from_aadl(model, PythonCodegenOptions(operation_placeholders=True))
    write_generated_files(tmp_path, files)
    path = tmp_path / "operations.py"
    source = path.read_text(encoding="utf-8")
    # Replace repr's single/double quote choice robustly through the line itself.
    source = '\n'.join('        return 42' if 'raise NotImplementedError' in line else line for line in source.splitlines()) + '\n'
    path.write_text(source, encoding="utf-8")
    write_generated_files(tmp_path, files)
    assert path.read_text(encoding="utf-8").count('return 42') == 2
    with pytest.raises(ValueError, match="remove operation regions"):
        write_generated_files(tmp_path, generate_python_from_aadl(model))
    assert path.read_text(encoding="utf-8").count('return 42') == 2


def test_backend_rejects_output_collisions():
    with pytest.raises(ValueError, match="collide"):
        generate_python_from_aadl([AADLPackage("Example"), AADLPackage("example")])
    with pytest.raises(ValueError, match="collide"):
        generate_python_from_aadl(AADLPackage("runtime"))


def test_frontend_rejects_opaque_state_bodies():
    from textx.exceptions import TextXSyntaxError

    from robotransform.utils import parse_robochart

    with pytest.raises(TextXSyntaxError):
        parse_robochart("package Invalid stm Machine { state Idle { nonsense unsupported syntax } }")


def test_frontend_rereads_changed_source(tmp_path):
    from robotransform.utils import parse_robochart

    path = tmp_path / "Changing.rct"
    path.write_text("package Before", encoding="utf-8")
    assert str(parse_robochart(path).name) == "Before"
    path.write_text("package After", encoding="utf-8")
    assert str(parse_robochart(path).name) == "After"
