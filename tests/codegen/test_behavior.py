import json
import os
from dataclasses import replace

import pytest

import robotransform
from robotransform.aadl.io import AADLModelError, dumps_aadl, loads_aadl
from robotransform.aadl.model import (
    AADLPackage,
    Assignment,
    BehaviorSpecification,
    BehaviorState,
    BehaviorTransition,
    CallOperation,
    ConditionGuard,
    ElseGuard,
    If,
    Receive,
    ResetClock,
    Send,
    Sequence,
    Skip,
    ThreadImplementation,
    Wait,
)
from robotransform.codegen.api import generate_python_from_aadl
from robotransform.codegen.node import _action_key
from robotransform.output import write_generated_files
from robotransform.pipeline import generate_python
from robotransform.robochart.convert import generate_aadl_bundle, generate_aadl_model
from tests.codegen.support import FakeNode, drain, start_generated, stop, wait_until
from tests.paths import MODELS


@pytest.fixture(params=["robochart", "saved-aadl"])
def connected_controller_output(tmp_path, request):
    fixture = MODELS / "artificial" / "05_controller_connections.rct"
    if request.param == "saved-aadl":
        aadl_dir = tmp_path / "aadl"
        write_generated_files(aadl_dir, generate_aadl_bundle(fixture, strict_imports=True))
        return generate_python_from_aadl(aadl_dir / "model.aadl.json")
    return generate_python(fixture, strict_imports=True)


def controller_snapshot(app, outputs):
    producer, consumer = app.nodes["Producer"], app.nodes["Consumer"]
    return (producer._phase, consumer._phase, consumer.var_received,
            [(topic.split("/", 1)[1], value) for topic, value in outputs])


CONTROLLER_REQUEST = "artificialcontroller.Coordination/output/request"
CONTROLLER_READY = "artificialcontroller.Coordination.Producer/output/ready"
CONTROLLER_RESPONSE = "artificialcontroller.Coordination.Consumer/output/response"
CONTROLLER_INITIAL = ("Waiting", "Waiting", 0, [])
CONTROLLER_COMPLETE = ("Produced", "Consumed", 7, [
    (CONTROLLER_REQUEST, None), (CONTROLLER_READY, 7), (CONTROLLER_RESPONSE, None),
])


def test_connected_controller_trace(tmp_path, monkeypatch, connected_controller_output):
    app = start_generated(tmp_path / "python", monkeypatch, connected_controller_output)
    try:
        drain(app)
        assert controller_snapshot(app, FakeNode.outputs) == CONTROLLER_INITIAL
        producer = app.nodes["Producer"]
        namespace = producer.config["Scope"].split("/", 1)[0]
        producer.publish_event(namespace + "/" + CONTROLLER_REQUEST)
        drain(app)
        assert controller_snapshot(app, FakeNode.outputs) == CONTROLLER_COMPLETE
    finally:
        stop(app)


@pytest.mark.skipif(not os.environ.get("ROBOTRANSFORM_SMOKE_REDIS_HOST"), reason="Requires rpclpy and a Redis service")
def test_connected_controller_redis_smoke(tmp_path, monkeypatch, connected_controller_output):
    from redis import Redis

    host = os.environ["ROBOTRANSFORM_SMOKE_REDIS_HOST"]
    port = int(os.environ.get("ROBOTRANSFORM_REDIS_PORT", "6379"))
    app = start_generated(tmp_path / "python", monkeypatch, connected_controller_output,
                          real=True, host=host, port=port, begin=False)
    try:
        producer, consumer = app.nodes["Producer"], app.nodes["Consumer"]
        scope = producer.config["Scope"]
        namespace = scope.split("/", 1)[0]
        request, ready, response = [namespace + "/" + topic
                                    for topic in (CONTROLLER_REQUEST, CONTROLLER_READY, CONTROLLER_RESPONSE)]
        subscriptions = {request: 2, ready: 2, response: 1,
                         scope + "/begin": 1, consumer.config["Scope"] + "/begin": 1}
        ready_frame = next(item["property"]["class"] for item in producer.config["eventOut"]["properties"]
                           if item["property"]["topic"] == ready)
        outputs = []
        with Redis(host=host, port=port, decode_responses=True, socket_timeout=2) as redis, redis.pubsub() as observer:
            def collect_events():
                while message := observer.get_message(ignore_subscribe_messages=True):
                    if key := json.loads(message["data"]).get("knowledge"):
                        frame = producer.read_knowledge(lambda: getattr(app.knowledge, ready_frame)(scope))
                        assert frame.name == key
                        assert type(frame.value) is int
                        value = frame.value
                    else:
                        value = None
                    outputs.append((message["channel"], value))

            observer.subscribe(request, ready, response)
            wait_until(app, lambda: all(count >= subscriptions[topic]
                                        for topic, count in redis.pubsub_numsub(*subscriptions)))
            for node in app.nodes.values():
                node.begin()
            wait_until(app, lambda: producer._phase == consumer._phase == "Waiting")
            collect_events()
            assert controller_snapshot(app, outputs) == CONTROLLER_INITIAL

            def trace_complete():
                collect_events()
                return len(outputs) >= 3 and consumer._phase == "Consumed"

            producer.publish_event(request)
            wait_until(app, trace_complete)
            assert controller_snapshot(app, outputs) == CONTROLLER_COMPLETE
    finally:
        stop(app)


def test_root_package_does_not_export_generator_api():
    for name in (
        'MapleKStore', 'PythonCodegenOptions', 'generate_logical_aadl',
        'generate_messages_aadl', 'generate_python', 'write_output', 'generate_aadl_model',
    ):
        assert not hasattr(robotransform, name)


def model_with_actions():
    actions = [
        Assignment('x', '1'), Send('out', 'x'), Receive('input', 'x'),
        CallOperation('record', ['x']), Wait('1'), ResetClock('timer'),
        If('ready', [Skip()], [Sequence([Assignment('x', '2')])]),
    ]
    package = AADLPackage('Example')
    package.public_implementations['Example.impl'] = ThreadImplementation(
        name='Example.impl', type_name='Example', behavior=BehaviorSpecification(
            states=[BehaviorState('Idle', initial=True), BehaviorState('Done')],
            transitions=[
                BehaviorTransition('Idle', 'Done', ConditionGuard('ready', ['start']), actions),
                BehaviorTransition('Idle', 'Done', ElseGuard(['cancel'])),
            ],
        ),
    )
    return package


def test_all_action_and_guard_variants_roundtrip():
    model = model_with_actions()
    assert loads_aadl(dumps_aadl([model])) == [model]


def test_previous_model_version_is_rejected():
    document = json.loads(dumps_aadl([model_with_actions()]))
    document['version'] = 2
    with pytest.raises(AADLModelError):
        loads_aadl(json.dumps(document))


def test_robochart_builds_else_guard_with_explicit_trigger():
    model = generate_aadl_model('''package Choice
stm Choice {
  event cancel
  initial i
  state Idle {}
  state Done {}
  transition init { from i to Idle }
  transition fallback { from Idle to Done trigger cancel condition else }
}''')
    guard = model[0].public_implementations['Choice.impl'].behavior.transitions[0].guard
    assert guard == ElseGuard(['cancel'])


@pytest.mark.parametrize('field', ['kind', 'operation', 'nested_actions'])
def test_old_action_wrapper_fields_are_rejected(field):
    document = json.loads(dumps_aadl([model_with_actions()]))
    action = document['packages'][0]['public_implementations']['Example.impl']['behavior']['transitions'][0]['actions'][0]
    action[field] = None
    with pytest.raises(AADLModelError, match='Invalid Assignment fields'):
        loads_aadl(json.dumps(document))


def test_else_guard_cannot_carry_an_expression():
    with pytest.raises(TypeError):
        ElseGuard(condition='ready')
    with pytest.raises(TypeError):
        Assignment('x', '1', then_actions=[Skip()])


def test_display_metadata_does_not_change_action_identity():
    action = Assignment('count', 'count + 1')
    relabeled = replace(action, text='-- send unrelated!99;', source='unrelated source')
    assert _action_key(action) == _action_key(relabeled)
    assert _action_key(Skip()) != _action_key(Sequence())
