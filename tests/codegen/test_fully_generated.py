import inspect
import json
import subprocess
import sys

import pytest

from robotransform.aadl.io import dumps_aadl, loads_aadl
from robotransform.codegen.api import PythonCodegenOptions, generate_python_from_aadl
from robotransform.output import write_generated_files
from robotransform.pipeline import generate_python
from robotransform.robochart.convert import generate_aadl_model
from tests.codegen.support import FakeNode

MODEL = """package Complete
operation report(value: int) {
  initial i
  state Emit { entry result!value }
  final done
  transition init { from i to Emit }
  transition finish { from Emit to done }
}
controller Coordination {
  opref sendResult = Complete::report
  operation calculate(value: int) {
    var increment: int = 2
    initial i
    state Decide {}
    final done
    transition init { from i to Decide }
    transition negative { from Decide to done condition value < 0 action sendResult(0) }
    transition positive { from Decide to done condition else action sendResult(value + increment) }
  }
  stm Worker {
    event result: int
    initial i
    state Ready {}
    transition init { from i to Ready action calculate(5) }
  }
}
"""


@pytest.mark.parametrize("input_kind", ["robochart", "saved-aadl", "text-aadl"])
def test_fully_generated_launcher_runs_in_clean_directory(tmp_path, input_kind):
    out = tmp_path / "application"
    if input_kind == "robochart":
        write_generated_files(out, generate_python(MODEL, options=PythonCodegenOptions(fully_generated=True)))
    else:
        model = tmp_path / "Complete.rct"
        model.write_text(MODEL, encoding="utf-8")
        aadl = tmp_path / "aadl"
        subprocess.run([sys.executable, "-m", "robotransform", "to-aadl", str(model), "--output", str(aadl)],
                       check=True, capture_output=True, text=True)
        model.unlink()
        if input_kind == "text-aadl":
            exported = (aadl / "Complete.aadl").read_text(encoding="utf-8")
            assert "value: in parameter Base_Types::Integer;" in exported
            assert "calculate: subprogram Worker_impl_calculate_operation;" in exported
            assert "initialise_variables -[]-> Ready { calculate!(5) };" in exported
            (aadl / "model.aadl.json").unlink()
            source = aadl
        else:
            source = aadl / "model.aadl.json"
        subprocess.run([sys.executable, "-m", "robotransform", "to-python", str(source),
                        "--output", str(out), "--fully-generated"], check=True, capture_output=True, text=True)

    # Supply the transport in the test process and execute the emitted entry point as __main__.
    script = f"""
import json, pickle, runpy, sys, time, types
from collections import deque
{inspect.getsource(FakeNode)}
FakeNode.subscriptions, FakeNode.values, FakeNode.events, FakeNode.outputs = {{}}, {{}}, deque(), []
client = types.ModuleType('rpclpy.node')
client.Node = FakeNode
sys.modules['rpclpy'] = types.ModuleType('rpclpy')
sys.modules['rpclpy.node'] = client
sys.path.insert(0, '.')
def check_and_stop(seconds):
    for _ in range(100):
        if not FakeNode.events:
            break
        callback, message = FakeNode.events.popleft()
        callback(message)
    assert not FakeNode.events
    assert FakeNode.outputs == [('robotransform/complete.Coordination.Worker/output/result', 7)]
    raise SystemExit(0)
time.sleep = check_and_stop
runpy.run_path('main.py', run_name='__main__')
"""
    result = subprocess.run([sys.executable, "-I", "-c", script], cwd=out, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(("source", "diagnostic"), [
    pytest.param(MODEL.replace("calculate(5)", "external(5)"), "unresolved operation 'external'", id="external"),
    pytest.param(MODEL.replace("calculate(5)", "calculate()"), "expects 1 arguments, got 0", id="arity"),
    pytest.param(MODEL.replace("Complete::report", "Complete::missing"), "lookup failed for 'Complete::missing'", id="alias"),
    pytest.param(MODEL.replace("sendResult(value + increment)", "calculate(value + increment)"), "recursive operation", id="recursion"),
    pytest.param(MODEL.replace("entry result!value", "entry result?value"), "unsupported action Receive", id="receive"),
    pytest.param(MODEL.replace("value + increment", "external(value)"), "unresolved function 'external'", id="expression"),
])
def test_fully_generated_rejects_unusable_operations(source, diagnostic):
    with pytest.raises(ValueError, match=diagnostic):
        generate_python(source, options=PythonCodegenOptions(fully_generated=True))


def test_older_saved_bundles_load_without_operation_fields():
    model = generate_aadl_model("package Legacy stm Worker { initial i state Ready {} transition init { from i to Ready } }")
    document = json.loads(dumps_aadl(model))
    for package in document["packages"]:
        del package["operations"]
    del document["packages"][0]["public_implementations"]["Worker.impl"]["behavior"]["initial_actions"]
    restored = loads_aadl(json.dumps(document))
    assert restored == model
    assert "main.py" in generate_python_from_aadl(restored, options=PythonCodegenOptions(fully_generated=True))
