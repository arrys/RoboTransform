import os

import pytest

from robotransform.codegen.api import PythonCodegenOptions, generate_python_from_aadl
from robotransform.output import write_generated_files
from robotransform.pipeline import generate_python
from robotransform.robochart.convert import generate_aadl_bundle
from tests.codegen.support import inject, start_generated, stop, wait_until


MODEL = """package TimedWorkflow
operation report(value: int) {
  initial i
  state Active { entry wait(0.08); reported!(value + 1) }
  final done
  transition init { from i to Active }
  transition finish { from Active to done }
}
stm Worker {
  clock started
  event go
  event sample: int
  event reported: int
  event result: int
  var sampleValue: int
  var elapsed: real
  initial i
  state Idle {}
  state Waiting {
    entry #started; wait(0.30); report(6); sample?sampleValue
  }
  state Done { entry elapsed = since(started); result!sampleValue }
  transition init { from i to Idle }
  transition launch { from Idle to Waiting trigger go }
  transition finish {
    from Waiting
    to Done
    condition sinceEntry(Waiting) >= 0.50
  }
}
"""


@pytest.mark.parametrize("input_kind", ["robochart", "saved-aadl"])
@pytest.mark.parametrize("real", [
    False,
    pytest.param(True, marks=pytest.mark.skipif(
        not os.environ.get("ROBOTRANSFORM_SMOKE_REDIS_HOST"), reason="Requires rpclpy and Redis",
    )),
], ids=["fake", "redis"])
def test_fully_generated_timed_workflow(tmp_path, monkeypatch, input_kind, real):
    options = PythonCodegenOptions(fully_generated=True)
    if input_kind == "saved-aadl":
        aadl = tmp_path / "aadl"
        write_generated_files(aadl, generate_aadl_bundle(MODEL))
        output = generate_python_from_aadl(aadl / "model.aadl.json", options)
    else:
        output = generate_python(MODEL, options=options)
    host = os.environ.get("ROBOTRANSFORM_SMOKE_REDIS_HOST", "127.0.0.1")
    port = int(os.environ.get("ROBOTRANSFORM_REDIS_PORT", "6379"))
    app = start_generated(tmp_path / "python", monkeypatch, output, real=real, host=host, port=port, begin=False)
    try:
        worker = app.nodes["Worker"]
        scope = worker.config["Scope"]
        if real:
            from redis import Redis

            with Redis(host=host, port=port) as redis:
                topics = [scope + suffix for suffix in ("/begin", "/input/go", "/input/sample", "/timer")]
                wait_until(app, lambda: all(count for _, count in redis.pubsub_numsub(*topics)))
        worker.begin()
        inject(app, "Worker", "go", None)
        wait_until(app, lambda: worker._wait is not None)
        inject(app, "Worker", "sample", 42)
        input_frame = app.knowledge.Input_TimedWorkflow_Worker_sample
        wait_until(app, lambda: worker.read_knowledge(lambda: input_frame(scope)).pending)
        assert worker._wait is not None
        wait_until(app, lambda: worker._phase == "Done" and worker.var_elapsed >= 0.50)
        assert worker.var_sampleValue == 42

        for port_name, expected in (("reported", 7), ("result", 42)):
            binding = next(item["property"] for item in worker.config["eventOut"]["properties"]
                           if item["property"]["name"] == port_name)
            frame = getattr(app.knowledge, binding["class"])
            assert worker.read_knowledge(lambda: frame(scope)).value == expected
    finally:
        stop(app)
