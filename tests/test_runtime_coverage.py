import ast
from pathlib import Path
from unittest.mock import patch

import pytest

from robotransform.runtime_codegen import render_runtime

TEMPLATE = Path(__file__).parents[1] / "src" / "robotransform" / "runtime.py"


@pytest.fixture(scope="module")
def runtime():
    namespace = {}
    exec(compile(render_runtime(), TEMPLATE, "exec"), namespace)
    return namespace


def test_clocks_ports_and_transition_properties(runtime):
    clock = runtime["VirtualClock"]()
    with pytest.raises(ValueError, match="must not be negative"):
        clock.advance(-1)
    monotonic = runtime["MonotonicClock"]()
    with patch("time.monotonic", return_value=12.5), patch("time.sleep") as sleep:
        assert monotonic.now() == 12.5
        monotonic.sleep(0.25)
        sleep.assert_called_once_with(0.25)

    transition_type = runtime["Transition"]
    guard_type = runtime["GuardSpec"]
    action_type = runtime["ActionSpec"]
    assert transition_type("a", "b").guard_text is None
    assert transition_type("a", "b", guard_type("ready")).guard_text == "ready"
    assert transition_type("a", "b", "ready").guard_text == "ready"
    assert transition_type("a", "b", actions=[action_type("x"), "y"]).action_texts == ["x", "y"]


def test_state_machine_defensive_paths(runtime):
    machine_type, transition_type = runtime["ThreadStateMachine"], runtime["Transition"]
    action_type, event_port_type = runtime["ActionSpec"], runtime["EventPort"]
    machine = machine_type(None, [])
    machine.enter_initial_state()
    machine.run_during()
    machine._apply_action("comment")
    machine._apply_assignment("not an assignment")
    with pytest.raises(ValueError, match="not enabled"):
        machine.step(transition_type("missing", "other"))
    with pytest.raises(ValueError, match="assignment target"):
        machine._assign(ast.parse("a + b", mode="eval").body, 1)
    with pytest.raises(ValueError, match="no entry time"):
        machine.since_entry("missing")

    machine._apply_communication("invalid")
    machine._apply_communication("-- event missing;")
    machine._apply_communication("-- send missing!1;")
    machine.port = event_port_type("port")
    machine.port.send(3)
    machine._apply_communication("-- receive port?target;")
    assert machine.target == 3
    machine.port.send(4)
    machine._apply_communication("-- receive port?not-valid;")
    machine._apply_call("1 + 2;")
    machine._apply_call("missing();")
    machine._apply_clock_reset("invalid")
    machine._apply_wait("invalid")
    assert machine._guard_part_matches("else")
    machine._consume_dispatch_events("on dispatch missing")
    machine._apply_action(action_type("ignored", kind="unknown"))


@pytest.mark.parametrize("text", [
    "R(| invalid |)", "forall x:int | true", "the x:int | true",
    "let x == 1", "let x @ x", "if true end", "else then end",
])
def test_shared_parser_rejects_malformed_expressions(runtime, text):
    with pytest.raises(ValueError):
        runtime["_normalize_expression"](text)


@pytest.mark.parametrize("text", [
    "{x:int | true}", "{x:int | true @ x}", "forall x:int @ x",
    "forall x:int | true @ x", "the x:int @ x", "the x:int | true @ x",
])
def test_shared_parser_requires_finite_domains(runtime, text):
    with pytest.raises(ValueError, match="finite domain"):
        runtime["_normalize_expression"](text)


def test_shared_evaluator_short_circuits_and_preserves_strings(runtime):
    machine = runtime["ThreadStateMachine"](None, [])
    assert machine._evaluate('false and (1 / 0 > 0)') is False
    assert machine._evaluate('true or (1 / 0 > 0)') is True
    assert machine._evaluate('"true and false"') == 'true and false'
    assert machine._evaluate('{}') == set()


def test_expression_evaluator_errors_and_edges(runtime):
    evaluator = runtime["_ExpressionEvaluator"]({})
    with pytest.raises(NameError):
        evaluator.evaluate("missing")
    with pytest.raises(ValueError, match="unsupported item"):
        evaluator.evaluate("obj.method()")
    callable_evaluator = runtime["_ExpressionEvaluator"]({"function": lambda **kwargs: kwargs})
    with pytest.raises(ValueError, match="unsupported item"):
        callable_evaluator.evaluate("function(**{})")
    function = evaluator.evaluate("lambda x: x")
    with pytest.raises(TypeError, match="incorrect number"):
        function()
    assert evaluator.evaluate("-2") == -2
    with pytest.raises(ValueError, match="unsupported item"):
        evaluator.evaluate("+2")
    assert evaluator.evaluate("1 if True else 2") == 1
    assert evaluator.evaluate("2 if False else 1") == 1
    assert not evaluator.evaluate("2 < 1 < 3")
    with pytest.raises(IndexError, match="empty"):
        runtime["_head"]([])
    with pytest.raises(IndexError, match="empty"):
        runtime["_last"]([])
    assert runtime["_sequence_index"](True) is True
    nested = [[0, 1], [2, 3]]
    runtime["_set_item"](nested, (2, 1), 9)
    assert nested == [[0, 1], [9, 3]]
    assert runtime["_transpose"]([]) == []
