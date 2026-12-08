import json
import subprocess
import sys

import pytest

from robotransform.aadl.io import AADLModelError, dumps_aadl, load_aadl, loads_aadl
from robotransform.aadl.model import (
    AADLPackage,
    BehaviorSpecification,
    BehaviorState,
    BehaviorTransition,
    ComponentType,
    SubprogramAccess,
    ThreadImplementation,
)
from robotransform.codegen.api import PythonCodegenOptions, generate_python_from_aadl
from robotransform.output import write_generated_files
from robotransform.pipeline import generate_python
from robotransform.robochart.convert import generate_aadl_bundle, generate_aadl_model
from robotransform.robochart.parser import Store
from tests.paths import MODELS, ROOT


def test_generated_expression_helpers_are_copied_unchanged():
    from importlib.resources import files

    from tests.codegen.models import example_model

    generated = generate_python_from_aadl(example_model())
    assert generated['rpio_expressions.py'] == files('robotransform.expressions').joinpath('helpers.py').read_text(encoding='utf-8')
    assert not any(path.startswith('runtime/') for path in generated)


def test_expression_handoff_replays_without_repository_imports(tmp_path):
    subprocess.run([sys.executable, '-m', 'tests.expressions.export', '--output', str(tmp_path)], check=True)
    replay = subprocess.run(
        [sys.executable, '-I', str(tmp_path / 'run_cases.py')],
        cwd=tmp_path, check=True, capture_output=True, text=True,
    )
    assert 'Matched 576 rows' in replay.stdout
    assert '0 compile-rejected' in replay.stdout


@pytest.mark.parametrize("fixture", sorted((MODELS / "artificial").glob("*.rct")), ids=lambda p: p.stem)
def test_lossless_aadl_boundary(fixture, tmp_path):
    model = generate_aadl_model(fixture)
    serialized = dumps_aadl(model)
    assert json.loads(serialized)["schema"] == "robotransform.aadl"
    assert loads_aadl(serialized) == model
    assert dumps_aadl(loads_aadl(serialized)) == serialized
    bundle = generate_aadl_bundle(fixture)
    for package in model:
        name = f"{package.name}.aadl"
        assert bundle[name] == package.to_aadl() + "\n"
        (tmp_path / name).write_text(bundle[name], encoding="utf-8")
    assert {package.name: package for package in load_aadl(tmp_path)} == {
        package.name: package for package in model
    }
    path = tmp_path / "model.aadl.json"
    path.write_text(bundle["model.aadl.json"], encoding="utf-8")
    assert load_aadl(path) == model
    # Compare both paths so saving and loading the model cannot change which designs generate Python.
    try:
        generated = generate_python_from_aadl(path)
    except ValueError as error:
        with pytest.raises(ValueError, match='rpclpy'):
            generate_python(fixture)
        assert 'rpclpy' in str(error)
    else:
        assert generated == generate_python(fixture)
        assert generated == generate_python_from_aadl(tmp_path)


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
    (aadl / "model.aadl.json").unlink()
    subprocess.run([sys.executable, "-m", "robotransform", "to-python", str(aadl),
                    "--output", str(python)], check=True)
    assert (python / 'nodes' / 'counter_counter.py').is_file()
    assert (python / 'config.json').is_file()
    assert 'class Counter(Node):' in (python / 'nodes' / 'counter_counter.py').read_text(encoding='utf-8')
    assert not (python / 'runtime').exists()


def test_backend_and_expressions_do_not_import_robochart():
    source = ROOT / "src"
    script = f"""import sys
sys.path.insert(0, {str(source)!r})
import builtins
original_import = builtins.__import__
def isolated_import(name, *args, **kwargs):
    assert name.split('.')[0] not in ('textx', 'jinja2', 'arklog')
    assert not name.startswith('robotransform.robochart')
    return original_import(name, *args, **kwargs)
builtins.__import__ = isolated_import
from robotransform.expressions import evaluate_expression
from robotransform.codegen.api import generate_python_from_aadl
from robotransform.aadl.model import AADLPackage
assert evaluate_expression('if true then 1 else 2 end') == 1
from robotransform.aadl.model import ComponentType, ThreadImplementation, BehaviorSpecification, BehaviorState
package = AADLPackage('Independent')
package.public_types['Node'] = ComponentType('Node', 'thread')
package.public_implementations['Node.impl'] = ThreadImplementation(name='Node.impl', type_name='Node', behavior=BehaviorSpecification(states=[BehaviorState('Idle', initial=True)]))
assert 'main.py' in generate_python_from_aadl(package)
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


@pytest.mark.parametrize(
    ("behavior", "error"),
    [
        (BehaviorSpecification(states=[BehaviorState("Idle"), BehaviorState("Idle")]), "duplicate state names"),
        (BehaviorSpecification(states=[BehaviorState("Idle")], initial_state="Missing"), "unknown initial state Missing"),
        (
            BehaviorSpecification(states=[BehaviorState("Idle")], transitions=[BehaviorTransition("Idle", "Missing")]),
            "transition Idle -> Missing references an unknown state",
        ),
    ],
)
def test_load_aadl_rejects_invalid_state_references(behavior, error):
    package = AADLPackage("Example")
    package.private_implementations["Worker.impl"] = ThreadImplementation(
        name="Worker.impl", type_name="Worker", behavior=behavior,
    )

    with pytest.raises(AADLModelError, match=f"Example::Worker.impl: {error}"):
        loads_aadl(dumps_aadl([package]))


def test_regeneration_preserves_operation_bodies(tmp_path):

    model = AADLPackage('Operations')
    for name in ('A', 'B'):
        model.public_types[name] = ComponentType(name, 'thread', features={'run': SubprogramAccess('run')})
        model.public_implementations[name + '.impl'] = ThreadImplementation(name=name + '.impl', type_name=name,
            behavior=BehaviorSpecification(states=[BehaviorState('Idle', initial=True)]))
    generated = generate_python_from_aadl(model, PythonCodegenOptions(operation_placeholders=True))
    write_generated_files(tmp_path, generated)
    for path in (tmp_path / 'nodes').glob('operations_*.py'):
        source = path.read_text(encoding='utf-8')
        source = '\n'.join('        return 42' if 'raise NotImplementedError' in line else line for line in source.splitlines()) + '\n'
        path.write_text(source, encoding='utf-8')
    write_generated_files(tmp_path, generated)
    assert sum(path.read_text(encoding='utf-8').count('return 42') for path in (tmp_path / 'nodes').glob('operations_*.py')) == 2
    with pytest.raises(ValueError, match='remove operation regions'):
        write_generated_files(tmp_path, generate_python_from_aadl(model))


def test_pipeline_writes_output_for_multiple_model_files(tmp_path):
    paths = []
    for role in ('Monitor', 'Analysis', 'Plan', 'Legitimate', 'Execute', 'Knowledge', 'Shared'):
        path = tmp_path / f'{role}.rct'
        path.write_text(f'package {role}\n', encoding='utf-8')
        paths.append(path)
    paths[0].write_text('package Monitor\nstm Worker { initial i state Idle {} '
                        'transition init { from i to Idle } }\n', encoding='utf-8')
    aadl_dir = tmp_path / 'aadl'
    write_generated_files(aadl_dir, generate_aadl_bundle(Store(paths)))
    assert {path.name for path in aadl_dir.glob('*.aadl')} == {
        'messages.aadl', *(path.stem + '.aadl' for path in paths),
    }

    python_dir = tmp_path / 'python'
    generated = generate_python_from_aadl(aadl_dir / 'model.aadl.json')
    write_generated_files(python_dir, generated)
    assert (python_dir / 'nodes/monitor_worker.py').is_file()


def test_backend_rejects_output_collisions():
    with pytest.raises(ValueError, match="collide"):
        generate_python_from_aadl([AADLPackage("Example"), AADLPackage("example")])
    with pytest.raises(ValueError, match="reserved"):
        generate_python_from_aadl(AADLPackage("main"))


def test_robochart_rejects_opaque_state_bodies():
    from textx.exceptions import TextXSyntaxError

    from robotransform.robochart.parser import parse_robochart

    with pytest.raises(TextXSyntaxError):
        parse_robochart("package Invalid stm Machine { state Idle { nonsense unsupported syntax } }")


def test_robochart_rereads_changed_source(tmp_path):
    from robotransform.robochart.parser import parse_robochart

    path = tmp_path / "Changing.rct"
    path.write_text("package Before", encoding="utf-8")
    assert str(parse_robochart(path).name) == "Before"
    path.write_text("package After", encoding="utf-8")
    assert str(parse_robochart(path).name) == "After"
