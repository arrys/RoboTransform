import json
import subprocess
import sys

import pytest

from robotransform.aadl.io import AADLModelError, dumps_aadl, load_aadl, loads_aadl
from robotransform.aadl.model import AADLPackage, ComponentType, SubprogramAccess
from robotransform.codegen.api import PythonCodegenOptions, generate_python_from_aadl
from robotransform.frontend.convert import generate_aadl_bundle, generate_aadl_model
from robotransform.output import write_generated_files
from robotransform.pipeline import generate_python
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
        assert bundle[f"{package.name}.aadl"] == package.to_aadl() + "\n"
    path = tmp_path / "model.aadl.json"
    path.write_text(bundle["model.aadl.json"], encoding="utf-8")
    assert load_aadl(path) == model
    # The AADL boundary supports all source constructs, including ones rpclpy
    # cannot schedule; both entry points must agree on generation or rejection.
    try:
        generated = generate_python_from_aadl(path)
    except ValueError as error:
        with pytest.raises(ValueError, match='rpclpy'):
            generate_python(fixture)
        assert 'rpclpy' in str(error)
    else:
        assert generated == generate_python(fixture)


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
    assert (python / 'nodes' / 'counter_counter.py').is_file()
    assert (python / 'config.json').is_file()
    assert 'class Counter(Node):' in (python / 'nodes' / 'counter_counter.py').read_text(encoding='utf-8')
    assert not (python / 'runtime').exists()


def test_backend_and_expressions_do_not_import_frontend():
    source = ROOT / "src"
    script = f"""import sys
sys.path.insert(0, {str(source)!r})
import builtins
original_import = builtins.__import__
def isolated_import(name, *args, **kwargs):
    assert name.split('.')[0] not in ('textx', 'jinja2', 'arklog')
    assert not name.startswith('robotransform.frontend')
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


@pytest.mark.parametrize('single_file', [False, True])
def test_rpio_style_regeneration_preserves_operation_bodies(tmp_path, single_file):
    from robotransform import write_output
    from robotransform.aadl.model import BehaviorSpecification, BehaviorState, ThreadImplementation

    def write(files):
        if single_file:
            for filename, source in files.items():
                write_output(source, tmp_path / filename)
        else:
            write_generated_files(tmp_path, files)

    model = AADLPackage('Operations')
    for name in ('A', 'B'):
        model.public_types[name] = ComponentType(name, 'thread', features={'run': SubprogramAccess('run')})
        model.public_implementations[name + '.impl'] = ThreadImplementation(name=name + '.impl', type_name=name,
            behavior=BehaviorSpecification(states=[BehaviorState('Idle', initial=True)]))
    generated = generate_python_from_aadl(model, PythonCodegenOptions(operation_placeholders=True))
    write(generated)
    for path in (tmp_path / 'nodes').glob('operations_*.py'):
        source = path.read_text(encoding='utf-8')
        source = '\n'.join('        return 42' if 'raise NotImplementedError' in line else line for line in source.splitlines()) + '\n'
        path.write_text(source, encoding='utf-8')
    write(generated)
    assert sum(path.read_text(encoding='utf-8').count('return 42') for path in (tmp_path / 'nodes').glob('operations_*.py')) == 2
    with pytest.raises(ValueError, match='remove operation regions'):
        write(generate_python_from_aadl(model))


def test_rpio_workflow_imports_and_writes_current_pipeline_output(tmp_path):
    from robotransform import (
        MapleKStore,
        PythonCodegenOptions,
        generate_logical_aadl,
        generate_messages_aadl,
        generate_python,
        write_output,
    )

    paths = []
    for role in ('Monitor', 'Analysis', 'Plan', 'Legitimate', 'Execute', 'Knowledge', 'Shared'):
        path = tmp_path / f'{role}.rct'
        path.write_text(f'package {role}\n', encoding='utf-8')
        paths.append(path)
    paths[0].write_text('package Monitor\nstm Worker { initial i state Idle {} '
                        'transition init { from i to Idle } }\n', encoding='utf-8')
    store = MapleKStore(*paths[:6], paths[6:])
    bundle = generate_aadl_bundle(store)
    messages = write_output(generate_messages_aadl(store), tmp_path / 'Design/messages.aadl')
    assert messages == bundle['messages.aadl']
    logical = write_output(generate_logical_aadl(store), tmp_path / 'Design/logical.aadl')
    assert logical == ''.join(bundle[path.stem + '.aadl'] for path in paths)
    generated = generate_python(store, options=PythonCodegenOptions(operation_placeholders=True))
    for filename, source in generated.items():
        target = tmp_path / 'Realization/Nodes' / filename
        write_output(source, target)
        assert target.read_text(encoding='utf-8') == source
    assert 'nodes/monitor_worker.py' in generated


def test_backend_rejects_output_collisions():
    with pytest.raises(ValueError, match="collide"):
        generate_python_from_aadl([AADLPackage("Example"), AADLPackage("example")])
    with pytest.raises(ValueError, match="reserved"):
        generate_python_from_aadl(AADLPackage("main"))


def test_frontend_rejects_opaque_state_bodies():
    from textx.exceptions import TextXSyntaxError

    from robotransform.frontend.parser import parse_robochart

    with pytest.raises(TextXSyntaxError):
        parse_robochart("package Invalid stm Machine { state Idle { nonsense unsupported syntax } }")


def test_frontend_rereads_changed_source(tmp_path):
    from robotransform.frontend.parser import parse_robochart

    path = tmp_path / "Changing.rct"
    path.write_text("package Before", encoding="utf-8")
    assert str(parse_robochart(path).name) == "Before"
    path.write_text("package After", encoding="utf-8")
    assert str(parse_robochart(path).name) == "After"
