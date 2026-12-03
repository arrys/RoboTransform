import importlib
import json
import math
import os

import pytest

from robotransform.codegen.api import generate_python_from_aadl
from robotransform.robochart.convert import generate_aadl_bundle
from tests.paths import MODELS

from .support import FakeNode, start_generated, stop, wait_until


@pytest.fixture(scope="module", params=["json", "aadl"])
def navigation_files(tmp_path_factory, request):
    folder = tmp_path_factory.mktemp("navigation_aadl")
    bundle = generate_aadl_bundle(MODELS / "navigation" / "Navigation.rct")
    json_path = folder / "model.aadl.json"
    json_path.write_text(bundle["model.aadl.json"], encoding="utf-8")
    expected = generate_python_from_aadl(json_path)
    if request.param == "json":
        return expected
    aadl_path = folder / "textual"
    aadl_path.mkdir()
    for name, content in bundle.items():
        if name.endswith(".aadl"):
            (aadl_path / name).write_text(content, encoding="utf-8")
    actual = generate_python_from_aadl(aadl_path)
    assert actual == expected

    execute = aadl_path / "Adaptation_Execute.aadl"
    source = execute.read_text(encoding="utf-8")
    changed = source.replace("; adaptationCompleted!", "")
    assert changed != source
    execute.write_text(changed, encoding="utf-8")
    assert generate_python_from_aadl(aadl_path) != actual
    return actual


@pytest.mark.parametrize("blocked_index", [1, 0], ids=["accept", "reject-then-replan"])
@pytest.mark.parametrize("real", [
    False,
    pytest.param(True, marks=pytest.mark.skipif(
        not os.environ.get("ROBOTRANSFORM_SMOKE_REDIS_HOST"), reason="Requires rpclpy and a Redis service",
    )),
], ids=["deterministic", "redis"])
def test_navigation_scan_to_spin(tmp_path, monkeypatch, navigation_files, blocked_index, real):
    # Exercise the complete generated architecture with a simulated Control peer.
    host = os.environ.get("ROBOTRANSFORM_SMOKE_REDIS_HOST", "127.0.0.1")
    port = int(os.environ.get("ROBOTRANSFORM_REDIS_PORT", "6379"))
    app = start_generated(tmp_path, monkeypatch, navigation_files, real=real, host=host, port=port)
    try:
        monitor, analyse, plan, legitimate, execute, store = [app.nodes[f"stm_ref{i}"] for i in range(6)]
        wait_until(app, lambda: all(node._phase == phase for node, phase in [
            (monitor, "ReadInput"), (analyse, "WaitForData"), (plan, "WaitForSignal"),
            (legitimate, "WaitForSignal"), (execute, "WaitForSignal"), (store, "Knowledge"),
        ]))
        binding = next(item["property"] for item in monitor.config["eventIn"]["properties"]
                       if item["property"]["topic"].endswith(".ctrl_ref1/output/laserScan"))
        message_types = importlib.import_module("messages")
        ranges = [2.0] * 8
        ranges[blocked_index] = 13.0
        scan = message_types.LaserScan(math.pi / 4, ranges)
        input_frame = getattr(app.knowledge, binding["class"])(binding["scope"])
        input_frame.value = scan
        def output(node, name):
            return next(item["property"] for item in node.config["eventOut"]["properties"]
                        if item["property"]["name"] == name)

        spin = output(execute, "spinConfig")
        rejected = output(legitimate, "planRejected")
        accepted = output(legitimate, "planAccepted")
        topics = [spin["topic"], accepted["topic"], rejected["topic"]]
        seen = []

        def publish_scan():
            monitor.write_knowledge(input_frame)
            monitor.publish_event(binding["topic"], {"knowledge": input_frame.name})

        if real:
            from redis import Redis

            with Redis(host=host, port=port, decode_responses=True) as redis, redis.pubsub() as observer:
                observer.subscribe(*topics)
                wait_until(app, lambda: all(count for _, count in redis.pubsub_numsub(*topics)))
                publish_scan()

                def got_spin():
                    while event := observer.get_message(ignore_subscribe_messages=True):
                        seen.append(event["channel"])
                        if event["channel"] == spin["topic"]:
                            frame = getattr(app.knowledge, spin["class"])(execute.config["Scope"])
                            assert json.loads(event["data"])["knowledge"] == frame.name
                            return True
                    return False

                wait_until(app, got_spin)
        else:
            publish_scan()
            wait_until(app, lambda: any(topic == spin["topic"] for topic, _ in FakeNode.outputs))
            seen = [topic for topic, _ in FakeNode.outputs if topic in topics]

        result = execute.read_knowledge(lambda: getattr(app.knowledge, spin["class"])(execute.config["Scope"])).value
        commands = [(command.omega, command.duration) for command in result.commands]
        if blocked_index:
            assert seen == [accepted["topic"], spin["topic"]]
            assert commands == [(1, math.pi / 4), (-1, math.pi / 4)]
        else:
            assert seen == [rejected["topic"], accepted["topic"], spin["topic"]]
            assert commands == [(1, 2 * math.pi)]
        assert result.period == 8
        wait_until(app, lambda: execute._phase == "WaitForSignal" and not analyse.var_awaitingAdaptation)
        assert store.var_laserScans_var == [scan]
        assert store.var_lidarMasks_var[-1].values == [value > 12 for value in ranges]
    finally:
        stop(app)
