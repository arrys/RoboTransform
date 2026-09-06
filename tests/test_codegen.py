import builtins
import importlib
import sys
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from robotransform.aadl import (
    AADLPackage,
    Assignment,
    BehaviorAction,
    BehaviorGuard,
    BehaviorSpecification,
    BehaviorState,
    BehaviorTransition,
    BehaviorVariable,
    CallOperation,
    ComponentType,
    Connection,
    ConnectionEndpoint,
    DataField,
    Port,
    ProcessImplementation,
    Send,
    Subcomponent,
    SubprogramAccess,
    SubprogramParameter,
    SystemImplementation,
    ThreadImplementation,
    TypeReference,
    Wait,
)
from robotransform.aadl_to_python import PythonCodegenOptions, generate_python_from_aadl
from robotransform.expressions import evaluate_expression
from robotransform.pipeline import generate_python
from robotransform.robochart_to_aadl import generate_aadl_model
from robotransform.utils import find_missing_imports, parse_robochart

from .compiled_runtime import compiled_action, compiled_guard, compiled_transition

_RUNTIME_TEMPLATE = Path(__file__).parents[1] / "src" / "robotransform" / "runtime.py"


def exec(source: object, namespace: dict[str, object]) -> None:
    """Execute generated runtimes with their template filename for coverage attribution."""
    if isinstance(source, str) and "class ThreadStateMachine:" in source and "class EventPort:" in source:
        source = compile(source, _RUNTIME_TEMPLATE, "exec")
    builtins.exec(source, namespace)


def _clear_generated_modules(output: dict[str, str]) -> None:
    for filename in output:
        sys.modules.pop(Path(filename).stem, None)


def test_generate_python_from_aadl_thread_behavior():
    package = AADLPackage(name="Example")
    package.public_types["Controller"] = ComponentType(
        name="Controller",
        category="thread",
        features={"start": Port(name="start", direction="in", port_category="event")},
    )
    package.public_implementations["Controller.impl"] = ThreadImplementation(
        name="Controller.impl",
        type_name="Controller",
        behavior=BehaviorSpecification(
            states=[BehaviorState("Idle", initial=True), BehaviorState("Moving")],
            transitions=[
                BehaviorTransition(
                    "Idle",
                    "Moving",
                    BehaviorGuard("on dispatch start"),
                    [BehaviorAction("speed := 10;", "assignment", operation=Assignment('speed', '10'))],
                )
            ],
        ),
    )

    output = generate_python_from_aadl(package)

    assert "runtime.py" in output
    assert "example.py" in output
    assert "class Controller(ThreadStateMachine):" in output["example.py"]
    assert "self.start = EventPort('start')" in output["example.py"]
    assert "guard=GuardSpec(expression='on dispatch start', kind='expression', predicate=" in output["example.py"]
    assert "ActionSpec(text='speed := 10;', kind='assignment', source=None" in output["example.py"]


def test_generated_runtime_executes_simple_assignment_actions():
    package = AADLPackage(name="Example")
    output = generate_python_from_aadl(package)
    namespace = {}
    exec(output["runtime.py"], namespace)

    machine = namespace["ThreadStateMachine"](
        "Idle",
        [
            compiled_transition(namespace,
                source="Idle",
                destination="Moving",
                actions=[compiled_action(namespace, text="speed := 10;", kind="assignment", operation=Assignment('speed', '10'))],
            )
        ],
    )

    transition = machine.enabled()[0]
    machine.step(transition)

    assert machine.state == "Moving"
    assert machine.speed == 10


def test_generated_runtime_checks_guards_and_consumes_dispatch_events():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"](
        "Idle",
        [
            compiled_transition(namespace,
                source="Idle",
                destination="Moving",
                guard=compiled_guard(namespace,
                    expression="on dispatch start and speed > 0",
                    kind="compound",
                    parts=["on dispatch start", "speed > 0"],
                ),
            ),
            compiled_transition(namespace,
                source="Idle",
                destination="Stopped",
                guard=compiled_guard(namespace, expression="else", kind="else", parts=["else"]),
            ),
        ],
    )
    machine.start = namespace["EventPort"]("start")
    machine.speed = 2

    assert machine.enabled()[0].destination == "Stopped"

    machine.start.send()
    transition = machine.enabled()[0]
    machine.step(transition)

    assert machine.state == "Moving"
    assert machine.start.receive() is None


def test_generated_runtime_splits_dispatch_guard_without_parts():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    transition = compiled_transition(namespace,
        source="Idle",
        destination="Done",
        guard=compiled_guard(namespace, "on dispatch start and ready"),
    )
    machine = namespace["ThreadStateMachine"]("Idle", [transition])
    machine.start = namespace["EventPort"]("start")
    machine.ready = True
    machine.start.send()

    machine.step(machine.enabled()[0])

    assert machine.state == "Done"
    assert machine.start.queue == []


def test_generated_runtime_splits_string_dispatch_guard():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    transition = compiled_transition(namespace, "Idle", "Done", guard="on dispatch start /\\ ready")
    machine = namespace["ThreadStateMachine"]("Idle", [transition])
    machine.start = namespace["EventPort"]("start")
    machine.ready = True
    machine.start.send()

    machine.step(machine.enabled()[0])

    assert machine.state == "Done"
    assert machine.start.queue == []


def test_generated_runtime_executes_expression_assignments():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"](
        "Idle",
        [
            compiled_transition(namespace,
                source="Idle",
                destination="Done",
                actions=[compiled_action(namespace, text="speed := speed + 2 * scale;", kind="assignment", operation=Assignment('speed', 'speed + 2 * scale'))],
            )
        ],
    )
    machine.speed = 1
    machine.scale = 3

    machine.step(machine.enabled()[0])

    assert machine.speed == 7


def test_generated_runtime_assigns_attributes_and_list_items():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"](
        "Idle",
        [
            compiled_transition(namespace,
                source="Idle",
                destination="Done",
                actions=[
                    compiled_action(namespace, text="sample.value := 3;", kind="assignment", operation=Assignment('sample.value', '3')),
                    compiled_action(namespace, text="values[1] := 4;", kind="assignment", operation=Assignment('values[1]', '4')),
                ],
            )
        ],
    )
    machine.sample = type("Sample", (), {"value": 0})()
    machine.values = [0, 0]

    machine.step(machine.enabled()[0])

    assert machine.sample.value == 3
    assert machine.values == [4, 0]


def test_generated_runtime_executes_conditional_actions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    action_type = partial(compiled_action, namespace)
    machine = namespace["ThreadStateMachine"](
        "Idle",
        [
            compiled_transition(namespace,
                source="Idle",
                destination="Done",
                actions=[
                    action_type(
                        text="-- if ready then ... end;",
                        kind="if",
                        condition="ready",
                        then_actions=[BehaviorAction(text="result := 1;", kind="assignment", operation=Assignment('result', '1'))],
                        else_actions=[BehaviorAction(text="result := 2;", kind="assignment", operation=Assignment('result', '2'))],
                    )
                ],
            )
        ],
    )
    machine.ready = False

    machine.step(machine.enabled()[0])

    assert machine.result == 2


def test_generated_runtime_executes_actions_nested_in_comments():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    action_type = partial(compiled_action, namespace)
    machine = namespace["ThreadStateMachine"](
        "Idle",
        [
            compiled_transition(namespace,
                source="Idle",
                destination="Done",
                actions=[
                    action_type(
                        text="-- entry: result!value;",
                        kind="comment",
                        nested_actions=[
                            BehaviorAction(text="-- send result!value;", kind="communication", operation=Send('result', 'value')),
                        ],
                    )
                ],
            )
        ],
    )
    machine.result = namespace["EventDataPort"]("result")
    machine.value = 4

    machine.step(machine.enabled()[0])

    assert machine.result.receive() == 4


def test_generated_runtime_executes_plain_event_actions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"](
        "Idle",
        [
            compiled_transition(namespace,
                source="Idle",
                destination="Done",
                actions=[compiled_action(namespace, text="-- event ready;", kind="communication", operation=Send('ready'))],
            )
        ],
    )
    machine.ready = namespace["EventPort"]("ready")

    machine.step(machine.enabled()[0])

    assert machine.ready.queue == [None]


def test_generated_runtime_reports_unsupported_actions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    with pytest.raises(ValueError, match='no supported structural operation'):
        compiled_action(namespace, text='Unknown', kind='unsupported')


def test_generated_runtime_executes_during_actions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    action = compiled_action(namespace, text="count := count + 1;", kind="assignment", operation=Assignment('count', 'count + 1'))
    states = [
        namespace["StateSpec"]("Parent", during_actions=[action]),
        namespace["StateSpec"]("Parent__Child", during_actions=[action]),
    ]
    machine = namespace["ThreadStateMachine"]("Parent__Child", [], states=states)
    machine.count = 0

    machine.run_during()

    assert machine.count == 2


def test_generated_runtime_enters_initial_states_once():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    action = compiled_action(namespace, text="count := count + 1;", kind="assignment", operation=Assignment('count', 'count + 1'))
    states = [
        namespace["StateSpec"]("Parent", entry_actions=[action]),
        namespace["StateSpec"]("Parent__Child", entry_actions=[action]),
    ]
    machine = namespace["ThreadStateMachine"]("Parent__Child", [], states=states)
    machine.count = 0

    machine.enter_initial_state()
    machine.enter_initial_state()

    assert machine.count == 2


def test_generated_runtime_matches_ancestor_transitions_and_exits_children():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    exit_action = compiled_action(namespace, text="count := count + 1;", kind="assignment", operation=Assignment('count', 'count + 1'))
    states = [
        namespace["StateSpec"]("Parent"),
        namespace["StateSpec"]("Parent__Child", exit_actions=[exit_action]),
    ]
    transition = compiled_transition(namespace, "Parent", "Outside")
    machine = namespace["ThreadStateMachine"]("Parent__Child", [transition], states=states)
    machine.count = 0

    machine.step(machine.enabled()[0])

    assert machine.state == "Outside"
    assert machine.count == 1


def test_generated_runtime_runs_state_actions_from_direct_aadl():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    action_type = partial(compiled_action, namespace)
    states = [
        namespace["StateSpec"]("Idle", exit_actions=[action_type("count := count + 1;", "assignment", operation=Assignment('count', 'count + 1'))]),
        namespace["StateSpec"]("Done", entry_actions=[action_type("count := count + 10;", "assignment", operation=Assignment('count', 'count + 10'))]),
    ]
    transition = compiled_transition(namespace, "Idle", "Done")
    machine = namespace["ThreadStateMachine"]("Idle", [transition], states=states)
    machine.count = 0

    machine.step(transition)

    assert machine.count == 11


def test_generated_runtime_does_not_repeat_embedded_state_actions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    action = compiled_action(namespace, "count := count + 1;", "assignment", operation=Assignment('count', 'count + 1'))
    states = [namespace["StateSpec"]("Done", entry_actions=[action])]
    transition = compiled_transition(namespace, "Idle", "Done", actions=[action])
    machine = namespace["ThreadStateMachine"]("Idle", [transition], states=states)
    machine.count = 0

    machine.step(transition)

    assert machine.count == 1


def test_generate_python_preserves_during_actions():
    package = AADLPackage(name="Example")
    package.public_types["Controller"] = ComponentType(name="Controller", category="thread")
    package.public_implementations["Controller.impl"] = ThreadImplementation(
        name="Controller.impl",
        type_name="Controller",
        behavior=BehaviorSpecification(
            states=[
                BehaviorState(
                    "Idle",
                    initial=True,
                    during_actions=[BehaviorAction("count := count + 1;", "assignment", operation=Assignment('count', 'count + 1'))],
                )
            ],
        ),
    )

    source = generate_python_from_aadl(package)["example.py"]

    assert "during_actions=[ActionSpec(" in source


def test_generated_thread_runs_initial_entry_actions_after_field_setup():
    package = AADLPackage(name="Example")
    package.public_types["Controller"] = ComponentType(name="Controller", category="thread")
    package.public_implementations["Controller.impl"] = ThreadImplementation(
        name="Controller.impl",
        type_name="Controller",
        behavior=BehaviorSpecification(
            variables=[BehaviorVariable("count", "Base_Types::Integer")],
            states=[
                BehaviorState(
                    "Idle",
                    initial=True,
                    entry_actions=[BehaviorAction("count := count + 1;", "assignment", operation=Assignment('count', 'count + 1'))],
                )
            ],
        ),
    )
    output = generate_python_from_aadl(package)
    runtime_namespace: dict[str, object] = {}
    exec(output["runtime.py"], runtime_namespace)
    module_namespace = dict(runtime_namespace)
    module_source = "\n".join(
        line for line in output["example.py"].splitlines() if not line.startswith("from runtime import ")
    )
    exec(module_source, module_namespace)

    machine = module_namespace["Controller"]()

    assert machine.count == 1


def test_generate_python_initializes_behavior_variables():
    package = AADLPackage(name="Example")
    package.public_types["Controller"] = ComponentType(name="Controller", category="thread")
    package.public_implementations["Controller.impl"] = ThreadImplementation(
        name="Controller.impl",
        type_name="Controller",
        behavior=BehaviorSpecification(
            variables=[
                BehaviorVariable("active", "Base_Types::Boolean"),
                BehaviorVariable("count", "Base_Types::Integer"),
                BehaviorVariable("speed", "Base_Types::Float"),
                BehaviorVariable("label", "Base_Types::String"),
                BehaviorVariable("sample", "messages::Sample"),
            ],
            states=[BehaviorState("Idle", initial=True)],
        ),
    )

    source = generate_python_from_aadl(package)["example.py"]

    assert "self.active = False" in source
    assert "self.count = 0" in source
    assert "self.speed = 0.0" in source
    assert "self.label = ''" in source
    assert "self.sample = None" in source


def test_generate_python_emits_typed_operation_stubs():
    package = AADLPackage(name="Example")
    package.public_types["Controller"] = ComponentType(
        name="Controller",
        category="process",
        features={
            "moveTo": SubprogramAccess(
                name="moveTo",
                parameters=[
                    SubprogramParameter("target", "messages::Goal"),
                    SubprogramParameter("speed", "Base_Types::Float"),
                ],
            )
        },
    )

    source = generate_python_from_aadl(package)["example.py"]

    assert "def __init__(self, operations: dict[str, object] | None = None):" in source
    assert "def moveTo(self, target: Goal, speed: float) -> None:" in source
    assert "operation = self._operations.get('moveTo')" in source
    assert "raise NotImplementedError(\"The operation 'moveTo' is not implemented.\")" in source


def test_generate_python_can_emit_operation_placeholders():
    package = AADLPackage(name="Example")
    component = ComponentType(name="Controller", category="thread")
    component.features["moveTo"] = SubprogramAccess(
        name="moveTo",
        parameters=[SubprogramParameter("target", "messages::Goal")],
    )
    package.public_types[component.name] = component

    source = generate_python_from_aadl(
        package,
        PythonCodegenOptions(operation_placeholders=True),
    )["example.py"]

    assert "# <robotransform:operation name='moveTo'>" in source
    assert "# Replace this statement with the operation implementation." in source
    assert "# </robotransform:operation>" in source
    assert "operation = self._operations.get('moveTo')" not in source
    compile(source, "example.py", "exec")


def test_generated_operation_callbacks_execute(monkeypatch):
    package = AADLPackage(name="Example")
    package.public_types["Controller"] = ComponentType(
        name="Controller",
        category="process",
        features={
            "double": SubprogramAccess(
                name="double",
                parameters=[SubprogramParameter("value", "Base_Types::Integer")],
                return_type="Base_Types::Integer",
            )
        },
    )
    output = generate_python_from_aadl(package)
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        generated_path = Path(directory)
        for filename, source in output.items():
            (generated_path / filename).write_text(source, encoding="utf-8")

        monkeypatch.syspath_prepend(str(generated_path))
        _clear_generated_modules(output)
        importlib.invalidate_caches()
        generated = importlib.import_module("example")
        controller = generated.Controller({"double": lambda value: value * 2})

        assert controller.double(4) == 8

    _clear_generated_modules(output)


def test_generated_runtime_evaluates_membership_and_data_access():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"](
        "Idle",
        [
            compiled_transition(namespace,
                source="Idle",
                destination="Done",
                guard=compiled_guard(namespace, "sample.value in values and flags[1]"),
            )
        ],
    )
    machine.sample = type("Sample", (), {"value": 2})()
    machine.values = [1, 2, 3]
    machine.flags = [True]

    assert machine.enabled()[0].destination == "Done"


def test_generated_runtime_uses_one_based_sequence_indices():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine.values = [10, 20, 30]
    machine.matrix = [[1, 2], [3, 4]]

    assert evaluate_expression("values[1]", machine._expression_names()) == 10
    assert evaluate_expression("values[3]", machine._expression_names()) == 30
    assert evaluate_expression("matrix[2, 1]", machine._expression_names()) == 3
    with pytest.raises(IndexError, match="greater than zero"):
        evaluate_expression("values[0]", machine._expression_names())


def test_generated_runtime_evaluates_robochart_logical_operators():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    expressions = [
        "ready /\\ active",
        "ready \\/ blocked",
        "ready => active",
        "ready iff active",
        "ready /\\ (active \\/ blocked)",
    ]
    transitions = [
        compiled_transition(namespace,
            source="Idle",
            destination=f"Done{index}",
            guard=compiled_guard(namespace, expression),
        )
        for index, expression in enumerate(expressions)
    ]
    machine = namespace["ThreadStateMachine"]("Idle", transitions)
    machine.ready = True
    machine.active = True
    machine.blocked = False

    assert machine.enabled() == transitions

    machine.ready = False
    machine.active = False

    assert machine.enabled() == transitions[2:4]


def test_generated_runtime_evaluates_conditional_expressions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine.ready = True
    machine.values = [1, 2, 3]

    assert evaluate_expression("if ready then 1 else 2 end", machine._expression_names()) == 1
    assert evaluate_expression("if ready then if false then 1 else 2 end else 3 end", machine._expression_names()) == 2
    expression = "mapSeq(lambda x : int @ if x > 1 then x else 0 end, values)"
    assert evaluate_expression(expression, machine._expression_names()) == [0, 2, 3]


def test_generated_runtime_evaluates_let_expressions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine.values = [1, 2, 3]

    assert evaluate_expression("let x == 1, y == 2 @ x + y", machine._expression_names()) == 3
    expression = "let mapped == mapSeq(lambda x : int @ x * 2, values) @ head(mapped)"
    assert evaluate_expression(expression, machine._expression_names()) == 2


def test_generated_runtime_evaluates_let_with_multi_argument_lambda():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])

    expression = "let add == lambda x : int, y : int @ x + y, value == 3 @ add(value, 4)"

    assert evaluate_expression(expression, machine._expression_names()) == 7


def test_generated_runtime_evaluates_finite_quantifiers():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine.values = [1, 2, 3]
    machine.flags = [True, False]

    assert evaluate_expression("forall x: int | x in values @ x > 0", machine._expression_names()) is True
    assert evaluate_expression("exists x: int | x in values @ x == 2", machine._expression_names()) is True
    assert evaluate_expression("exists1 x: int | x in values @ x > 2", machine._expression_names()) is True
    expression = "exists x: int, flag: boolean | x in values and flag in flags @ x == 3 and flag"
    assert evaluate_expression(expression, machine._expression_names()) is True


def test_generated_runtime_rejects_unbounded_quantifiers():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])

    with pytest.raises(ValueError, match="finite domain"):
        evaluate_expression("forall x: int @ x > 0", machine._expression_names())


def test_generated_runtime_evaluates_finite_set_comprehensions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine.values = [1, 2, 3]
    machine.flags = [True, False]

    assert evaluate_expression("{x: int | x in values @ x + 1}", machine._expression_names()) == {2, 3, 4}
    assert evaluate_expression("{x: int | x in values}", machine._expression_names()) == {1, 2, 3}
    expression = "{x: int, flag: boolean | x in values and flag in flags @ (|x, flag|)}"
    assert evaluate_expression(expression, machine._expression_names()) == {(1, False), (1, True), (2, False), (2, True), (3, False), (3, True)}


def test_generated_runtime_rejects_unbounded_set_comprehensions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])

    with pytest.raises(ValueError, match="finite domain"):
        evaluate_expression("{x: int @ x + 1}", machine._expression_names())


def test_generated_runtime_evaluates_finite_definite_descriptions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine.values = [1, 2, 3]

    expression = "the x: int | x in values and x == 2 @ x * 10"
    assert evaluate_expression(expression, machine._expression_names()) == 20

    with pytest.raises(ValueError, match="0 matches"):
        evaluate_expression("the x: int | x in values and x > 3 @ x", machine._expression_names())
    with pytest.raises(ValueError, match="3 matches"):
        evaluate_expression("the x: int | x in values @ x", machine._expression_names())


def test_generated_runtime_evaluates_collection_functions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine.values = [1, 2, 3]
    machine.other = [4, 5, 6]
    machine.double = lambda value: value * 2
    machine.even = lambda value: value % 2 == 0
    machine.add = lambda left, right: left + right

    assert evaluate_expression("size(values)", machine._expression_names()) == 3
    assert evaluate_expression("head(values)", machine._expression_names()) == 1
    assert evaluate_expression("tail(values)", machine._expression_names()) == [2, 3]
    assert evaluate_expression("front(values)", machine._expression_names()) == [1, 2]
    assert evaluate_expression("last(values)", machine._expression_names()) == 3
    assert evaluate_expression("mapSeq(double, values)", machine._expression_names()) == [2, 4, 6]
    assert evaluate_expression("filter(even, values)", machine._expression_names()) == [2]
    assert evaluate_expression("foldSeq(add, values, 0)", machine._expression_names()) == 6
    assert evaluate_expression("zipSeqs(values, other)", machine._expression_names()) == [(1, 4), (2, 5), (3, 6)]


def test_generated_runtime_evaluates_safe_numeric_functions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])

    assert evaluate_expression("abs(-3)", machine._expression_names()) == 3
    assert evaluate_expression("round(2.6)", machine._expression_names()) == 3
    assert evaluate_expression("round(2.65, 1)", machine._expression_names()) == 2.6


def test_generated_runtime_evaluates_registered_operations():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine._expression_operations = {"double": lambda value: value * 2}

    assert evaluate_expression("double(3)", machine._expression_names()) == 6


def test_generated_runtime_evaluates_set_expressions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])

    assert evaluate_expression("{1, 2, 3}", machine._expression_names()) == {1, 2, 3}
    assert evaluate_expression("{1 to 3}", machine._expression_names()) == {1, 2, 3}
    assert evaluate_expression("{3 to 1}", machine._expression_names()) == {1, 2, 3}
    assert evaluate_expression("2 in {1 to 3}", machine._expression_names()) is True


def test_generated_runtime_evaluates_interval_membership():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])

    assert evaluate_expression("1 in [1, 3]", machine._expression_names()) is True
    assert evaluate_expression("1 in (1, 3]", machine._expression_names()) is False
    assert evaluate_expression("3 in [1, 3)", machine._expression_names()) is False
    assert evaluate_expression("2 in (1, 3)", machine._expression_names()) is True


def test_generated_runtime_evaluates_vector_and_matrix_expressions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])

    assert evaluate_expression("[|1, 2, 3|]", machine._expression_names()) == [1, 2, 3]
    assert evaluate_expression("[|1, 2; 3, 4|]", machine._expression_names()) == [[1, 2], [3, 4]]
    assert evaluate_expression("transpose([|1, 2; 3, 4|])", machine._expression_names()) == [[1, 3], [2, 4]]
    inverse = evaluate_expression("inverse([|4, 7; 2, 6|])", machine._expression_names())
    assert inverse[0] == pytest.approx([0.6, -0.7])
    assert inverse[1] == pytest.approx([-0.2, 0.4])


def test_generated_runtime_constructs_record_expressions():
    @dataclass
    class Point:
        x: int
        y: int

    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine._expression_types = {"Point": Point}

    assert evaluate_expression("Point (| x = 1, y = 2 |)", machine._expression_names()) == Point(1, 2)

    received: list[tuple[Point, list[int]]] = []
    machine.record = lambda point, values: received.append((point, values))
    action = compiled_action(namespace, "record(Point (| x = 3, y = 4 |), [|1, 2|]);", kind="call", operation=CallOperation('record', ['Point (| x = 3, y = 4 |)', '[|1, 2|]']))
    machine._apply_action(action)

    assert received == [(Point(3, 4), [1, 2])]


def test_generated_runtime_evaluates_type_operations():
    @dataclass
    class Point:
        x: int
        y: int

    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine._expression_types = {"Point": Point}
    machine.point = Point(1, 2)

    assert evaluate_expression("1 as real", machine._expression_names()) == 1.0
    assert evaluate_expression("1.9 as int", machine._expression_names()) == 1
    assert evaluate_expression("point is Point", machine._expression_names()) is True
    assert evaluate_expression("point.x is real", machine._expression_names()) is False


def test_generated_runtime_evaluates_tuple_expressions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])

    assert evaluate_expression("(||)", machine._expression_names()) == ()
    assert evaluate_expression("(|1|)", machine._expression_names()) == (1,)
    assert evaluate_expression("(|1, 2|)", machine._expression_names()) == (1, 2)


def test_generated_runtime_rejects_invalid_matrix_inverse():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])

    with pytest.raises(ValueError, match="nonempty and square"):
        evaluate_expression("inverse([|1, 2, 3; 4, 5, 6|])", machine._expression_names())
    with pytest.raises(ValueError, match="must not be singular"):
        evaluate_expression("inverse([|1, 2; 2, 4|])", machine._expression_names())


def test_generated_runtime_concatenates_collections():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine.left = [1, 2]
    machine.right = [3, 4]

    assert evaluate_expression("left cat right", machine._expression_names()) == [1, 2, 3, 4]
    assert evaluate_expression("left ^ right", machine._expression_names()) == [1, 2, 3, 4]


def test_generated_runtime_evaluates_sequence_literals():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine.values = [2, 3]

    assert evaluate_expression("<>", machine._expression_names()) == []
    assert evaluate_expression("<1>", machine._expression_names()) == [1]
    assert evaluate_expression("<1> ^ values", machine._expression_names()) == [1, 2, 3]


def test_generated_runtime_evaluates_robochart_lambdas():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"]("Idle", [])
    machine.values = [1, 2, 3]

    assert evaluate_expression("mapSeq(lambda x : int @ x * 2, values)", machine._expression_names()) == [2, 4, 6]
    assert evaluate_expression("filter(lambda x : int @ x > 1, values)", machine._expression_names()) == [2, 3]


def test_generated_runtime_executes_communications_and_calls():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    machine = namespace["ThreadStateMachine"](
        "Idle",
        [
            compiled_transition(namespace,
                source="Idle",
                destination="Done",
                actions=[
                    compiled_action(namespace, text="-- send result!speed + 1;", kind="communication", operation=Send('result', 'speed + 1')),
                    compiled_action(namespace, text="record(speed);", kind="call", operation=CallOperation('record', ['speed'])),
                ],
            )
        ],
    )
    machine.result = namespace["EventDataPort"]("result")
    machine.speed = 4
    calls: list[int] = []
    machine.record = calls.append

    machine.step(machine.enabled()[0])

    assert machine.result.receive() == 5
    assert calls == [4]


def test_generated_event_data_ports_check_value_types():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    port = namespace["EventDataPort"]("speed", expected_type=float)

    port.send(2.5)
    assert port.receive() == 2.5

    try:
        port.send("fast")
    except TypeError as error:
        assert str(error) == "The value for port 'speed' must have type float."
    else:
        raise AssertionError("The event-data port accepted an incorrect type.")


def test_generate_python_adds_event_data_port_types():
    package = AADLPackage(name="Example")
    package.public_types["Goal"] = ComponentType(name="Goal", category="data")
    package.public_types["Controller"] = ComponentType(
        name="Controller",
        category="thread",
        features={
            "speed": Port("speed", "in", "event_data", "Base_Types::Float"),
            "goal": Port("goal", "in", "event_data", "messages::Goal"),
        },
    )

    source = generate_python_from_aadl(package)["example.py"]

    assert "self.speed = EventDataPort('speed', expected_type=float)" in source
    assert "self.goal = EventDataPort('goal', expected_type=Goal)" in source


def test_generated_runtime_uses_virtual_time_for_waits_and_clocks():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    clock = namespace["VirtualClock"]()
    machine = namespace["ThreadStateMachine"](
        "Idle",
        [
            compiled_transition(namespace,
                source="Idle",
                destination="Done",
                guard=compiled_guard(namespace, "since(timer) >= 5"),
                actions=[compiled_action(namespace, text="-- wait(2);", kind="wait", operation=Wait('2'))],
                resets=["timer"],
            )
        ],
        clock,
    )

    assert machine.enabled() == []
    clock.advance(5)
    machine.step(machine.enabled()[0])

    assert clock.now() == 7


def test_generated_runtime_tracks_nested_state_entry_time():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    clock = namespace["VirtualClock"]()
    states = [
        namespace["StateSpec"]("Parent"),
        namespace["StateSpec"]("Parent__A"),
        namespace["StateSpec"]("Parent__B"),
    ]
    transition = compiled_transition(namespace, "Parent__A", "Parent__B")
    machine = namespace["ThreadStateMachine"]("Parent__A", [transition], clock, states)
    clock.advance(2)

    machine.step(transition)

    assert evaluate_expression("sinceEntry(Parent)", machine._expression_names()) == 2
    assert evaluate_expression("sinceEntry(Parent__B)", machine._expression_names()) == 0


def test_generated_runtime_enforces_action_deadlines():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    clock = namespace["VirtualClock"]()
    transition = compiled_transition(namespace,
        source="Idle",
        destination="Done",
        actions=[compiled_action(namespace, text="-- wait(5);", kind="wait", deadline="3", operation=Wait('5'))],
    )
    machine = namespace["ThreadStateMachine"]("Idle", [transition], clock)

    try:
        machine.step(transition)
    except TimeoutError as error:
        assert str(error) == "The action exceeded its deadline."
    else:
        raise AssertionError("The action deadline did not expire.")

    assert clock.now() == 5


def test_generated_runtime_disables_expired_transitions():
    namespace: dict[str, object] = {}
    exec(generate_python_from_aadl(AADLPackage(name="Example"))["runtime.py"], namespace)
    clock = namespace["VirtualClock"]()
    transition = compiled_transition(namespace, "Idle", "Done", deadline="10")
    machine = namespace["ThreadStateMachine"]("Idle", [transition], clock)

    assert machine.enabled() == [transition]
    clock.advance(11)

    assert machine.enabled() == []


def test_generate_python_preserves_transition_timing_metadata():
    package = AADLPackage(name="Example")
    package.public_types["Timer"] = ComponentType(name="Timer", category="thread")
    package.public_implementations["Timer.impl"] = ThreadImplementation(
        name="Timer.impl",
        type_name="Timer",
        behavior=BehaviorSpecification(
            states=[BehaviorState("Idle", initial=True), BehaviorState("Done")],
            transitions=[BehaviorTransition("Idle", "Done", deadline="10", resets=["timer"])],
        ),
    )

    source = generate_python_from_aadl(package)["example.py"]

    assert "deadline=lambda _ctx:" in source


def test_generate_python_from_aadl_data_fields():
    package = AADLPackage(name="Example")
    package.public_types["Direction"] = ComponentType(
        name="Direction",
        category="data",
        data_fields=[
            DataField("omega", "Base_Types::Float"),
            DataField("duration", "Base_Types::Float"),
        ],
    )

    output = generate_python_from_aadl(package)

    assert "class Direction:" in output["example.py"]
    assert "omega: float" in output["example.py"]
    assert "duration: float" in output["example.py"]


def test_generate_python_from_aadl_sequence_data_field():
    package = AADLPackage(name="Example")
    package.public_types["SpinConfig"] = ComponentType(
        name="SpinConfig",
        category="data",
        data_fields=[
            DataField(
                "commands",
                TypeReference(
                    name="Direction",
                    collection_kind="sequence",
                    element_type="Direction",
                    source="[Direction]",
                ),
            ),
        ],
    )

    output = generate_python_from_aadl(package)

    assert "commands: list[Direction]" in output["example.py"]


def test_generate_python_from_aadl_product_vector_and_matrix_data_fields():
    package = AADLPackage(name="Example")
    package.public_types["Samples"] = ComponentType(
        name="Samples",
        category="data",
        data_fields=[
            DataField(
                "coordinates",
                TypeReference(
                    name="Base_Types::Float",
                    collection_kind="product",
                    element_types=["Base_Types::Float", "Base_Types::Float"],
                    source="real*real",
                ),
            ),
            DataField(
                "direction",
                TypeReference(
                    name="Base_Types::Float",
                    collection_kind="vector",
                    element_type="Base_Types::Float",
                    dimensions=[3],
                    source="vector(real, 3)",
                ),
            ),
            DataField(
                "transform",
                TypeReference(
                    name="Base_Types::Float",
                    collection_kind="matrix",
                    element_type="Base_Types::Float",
                    dimensions=[3, 3],
                    source="matrix(real, 3, 3)",
                ),
            ),
        ],
    )

    output = generate_python_from_aadl(package)

    assert "coordinates: tuple[float, float]" in output["example.py"]
    assert "direction: list[float]" in output["example.py"]
    assert "transform: list[list[float]]" in output["example.py"]


def test_generate_python_from_aadl_instantiates_known_subcomponents():
    package = AADLPackage(name="Example")
    package.public_types["Worker"] = ComponentType(name="Worker", category="thread")
    package.public_types["Controller"] = ComponentType(name="Controller", category="process")
    package.public_implementations["Controller.impl"] = ProcessImplementation(
        name="Controller.impl",
        type_name="Controller",
        subcomponents={
            "worker": Subcomponent(
                name="worker",
                category="thread",
                component_type="Worker",
                component_implementation="impl",
            )
        },
    )

    output = generate_python_from_aadl(package)

    assert "self.worker = Worker()" in output["example.py"]


def test_generate_python_from_aadl_wires_connection_endpoints():
    package = AADLPackage(name="Example")
    package.public_types["Worker"] = ComponentType(
        name="Worker",
        category="thread",
        features={"start": Port(name="start", direction="in", port_category="event")},
    )
    package.public_types["Controller"] = ComponentType(
        name="Controller",
        category="process",
        features={"start": Port(name="start", direction="in", port_category="event")},
    )
    package.public_implementations["Controller.impl"] = ProcessImplementation(
        name="Controller.impl",
        type_name="Controller",
        subcomponents={
            "worker": Subcomponent(
                name="worker",
                category="thread",
                component_type="Worker",
                component_implementation="impl",
            )
        },
        connections=[
            Connection(
                name="start_to_worker",
                source=ConnectionEndpoint(feature="start"),
                destination=ConnectionEndpoint(component="worker", feature="start"),
            )
        ],
    )

    output = generate_python_from_aadl(package)

    assert "self.worker = Worker()" in output["example.py"]
    assert "self.worker.start = self.start" in output["example.py"]


def test_generate_python_from_aadl_does_not_use_a_wrong_component_category():
    package = AADLPackage(name="Example")
    package.public_types["Example"] = ComponentType(name="Example", category="system")
    package.public_implementations["Example.impl"] = SystemImplementation(
        name="Example.impl",
        type_name="Example",
        subcomponents={
            "controller": Subcomponent(
                name="controller",
                category="process",
                component_type="Example",
            )
        },
        connections=[
            Connection(
                name="invalid_connection",
                source=ConnectionEndpoint(component="controller", feature="start"),
                destination=ConnectionEndpoint(feature="start"),
            )
        ],
    )

    source = generate_python_from_aadl(package)["example.py"]

    assert "self.controller = None" in source
    assert "The subcomponent 'controller' is unresolved." in source
    assert "The connection 'invalid_connection' is omitted" in source
    assert "self.start = self.controller.start" not in source


def test_generate_python_from_aadl_uses_external_data_types_at_runtime():
    types_package = AADLPackage(name="Types")
    types_package.public_types["Point"] = ComponentType(name="Point", category="data")
    worker_package = AADLPackage(name="Worker")
    worker_package.public_types["Worker"] = ComponentType(
        name="Worker",
        category="thread",
        features={
            "target": Port(
                name="target",
                direction="in",
                port_category="event_data",
                data_type="Types::Point",
            )
        },
    )
    worker_package.public_implementations["Worker.impl"] = ThreadImplementation(
        name="Worker.impl",
        type_name="Worker",
        behavior=BehaviorSpecification(
            variables=[BehaviorVariable("point", "Types::Point")],
            states=[BehaviorState("Ready", initial=True)],
        ),
    )

    source = generate_python_from_aadl([types_package, worker_package])["worker.py"]

    assert "from robo_types import Point" in source
    assert "self.target = EventDataPort('target', expected_type=Point)" in source
    assert "self._expression_types = {'Point': Point}" in source


def test_generate_python_from_aadl_resolves_equal_names_by_category():
    processes = AADLPackage(name="Processes")
    processes.public_types["Worker"] = ComponentType(name="Worker", category="process")
    systems = AADLPackage(name="Systems")
    systems.public_types["Worker"] = ComponentType(name="Worker", category="system")
    host = AADLPackage(name="Host")
    host.public_types["Host"] = ComponentType(name="Host", category="system")
    host.public_implementations["Host.impl"] = SystemImplementation(
        name="Host.impl",
        type_name="Host",
        subcomponents={
            "worker": Subcomponent(
                name="worker",
                category="process",
                component_type="Worker",
            )
        },
    )

    source = generate_python_from_aadl([processes, systems, host])["host.py"]

    assert "from processes import Worker" in source
    assert "from systems import Worker" not in source
    assert "self.worker = Worker()" in source


def test_generate_python_from_aadl_honors_qualified_type_names():
    alpha = AADLPackage(name="Alpha")
    alpha.public_types["Worker"] = ComponentType(name="Worker", category="process")
    beta = AADLPackage(name="Beta")
    beta.public_types["Worker"] = ComponentType(name="Worker", category="process")
    host = AADLPackage(name="Host")
    host.public_types["Host"] = ComponentType(name="Host", category="system")
    host.public_implementations["Host.impl"] = SystemImplementation(
        name="Host.impl",
        type_name="Host",
        subcomponents={
            "qualified": Subcomponent(
                name="qualified",
                category="process",
                component_type="Alpha::Worker",
            ),
            "ambiguous": Subcomponent(
                name="ambiguous",
                category="process",
                component_type="Worker",
            ),
        },
    )

    source = generate_python_from_aadl([alpha, beta, host])["host.py"]

    assert "from alpha import Worker" in source
    assert "from beta import Worker" not in source
    assert "self.qualified = Worker()" in source
    assert "self.ambiguous = None" in source


def test_generate_python_from_aadl_aliases_equal_imported_class_names():
    alpha = AADLPackage(name="Alpha")
    alpha.public_types["Worker"] = ComponentType(name="Worker", category="process")
    beta = AADLPackage(name="Beta")
    beta.public_types["Worker"] = ComponentType(name="Worker", category="process")
    host = AADLPackage(name="Host")
    host.public_types["Host"] = ComponentType(name="Host", category="system")
    host.public_implementations["Host.impl"] = SystemImplementation(
        name="Host.impl",
        type_name="Host",
        subcomponents={
            "alpha": Subcomponent(
                name="alpha",
                category="process",
                component_type="Alpha::Worker",
            ),
            "beta": Subcomponent(
                name="beta",
                category="process",
                component_type="Beta::Worker",
            ),
        },
    )

    source = generate_python_from_aadl([alpha, beta, host])["host.py"]

    assert "from alpha import Worker as Alpha_Worker" in source
    assert "from beta import Worker as Beta_Worker" in source
    assert "self.alpha = Alpha_Worker()" in source
    assert "self.beta = Beta_Worker()" in source


def test_generate_python_from_robochart_fixture():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("state.rct"))

    output = generate_python(package)

    assert "runtime.py" in output
    assert "adaptation_execute.py" in output
    assert "class Adaptation_Execute(ThreadStateMachine):" in output["adaptation_execute.py"]
    for filename, source in output.items():
        compile(source, filename, "exec")


@pytest.mark.parametrize("fixture_group", ["screw", "turtlebot"])
def test_generate_python_compiles_full_fixture_groups(fixture_group: str):
    datapath = Path(__file__).resolve().parent / "data" / fixture_group

    for fixture in datapath.glob("*.rct"):
        output = generate_python(fixture)
        for filename, source in output.items():
            compile(source, filename, "exec")


def test_generate_python_path_loads_imported_packages():
    fixture = Path(__file__).resolve().parent / "data" / "turtlebot" / "Turtlebot.rct"

    output = generate_python(fixture)

    assert "turtlebot.py" in output
    assert "robo_types.py" in output
    assert "class Turtlebot(System):" in output["turtlebot.py"]
    assert "class Turtlebot_Platform(System):" in output["turtlebot.py"]
    assert "self.Turtlebot = Turtlebot_Platform()" in output["turtlebot.py"]


def test_generated_imported_package_files_import(monkeypatch):
    fixture = Path(__file__).resolve().parent / "data" / "turtlebot" / "Turtlebot.rct"
    output = generate_python(fixture)
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        generated_path = Path(directory)
        for filename, source in output.items():
            (generated_path / filename).write_text(source, encoding="utf-8")

        monkeypatch.syspath_prepend(str(generated_path))
        _clear_generated_modules(output)
        importlib.invalidate_caches()
        generated = importlib.import_module("turtlebot")

        system = generated.Turtlebot()

        assert isinstance(system.Turtlebot, generated.Turtlebot_Platform)

    _clear_generated_modules(output)


def test_generated_screw_package_files_import(monkeypatch):
    fixture = Path(__file__).resolve().parent / "data" / "screw" / "ScrewDetection.rct"
    output = generate_python(fixture)
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        generated_path = Path(directory)
        for filename, source in output.items():
            (generated_path / filename).write_text(source, encoding="utf-8")

        monkeypatch.syspath_prepend(str(generated_path))
        _clear_generated_modules(output)
        importlib.invalidate_caches()
        generated = importlib.import_module("screwdetection")
        system = generated.ScrewDetection()

        assert isinstance(system.UR5WithCamera, generated.UR5WithCamera)

    _clear_generated_modules(output)


@pytest.mark.parametrize(
    ("fixture_group", "root_fixture"),
    [("screw", "ScrewDetection.rct"), ("turtlebot", "Turtlebot.rct")],
)
def test_generated_real_fixture_state_machine_executes(
    monkeypatch,
    fixture_group: str,
    root_fixture: str,
):
    fixture = Path(__file__).resolve().parent / "data" / fixture_group / root_fixture
    output = generate_python(fixture)
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        generated_path = Path(directory)
        for filename, source in output.items():
            (generated_path / filename).write_text(source, encoding="utf-8")

        monkeypatch.syspath_prepend(str(generated_path))
        _clear_generated_modules(output)
        importlib.invalidate_caches()
        generated = importlib.import_module("adaptation_execute")
        machine = generated.Adaptation_Execute()

        assert machine.state == "Initialise"
        transition = machine.enabled()[0]
        machine.step(transition)
        assert machine.state == "WaitForSignal"

    _clear_generated_modules(output)


def test_navigation_fixture_runs_full_conversion_and_execution(monkeypatch):
    fixture = Path(__file__).resolve().parent / "data" / "navigation" / "Navigation.rct"
    missing_import = fixture.parent / "sequence_toolkit.rct"

    assert find_missing_imports(fixture) == [missing_import]
    packages = generate_aadl_model(fixture)
    package_names = {package.name for package in packages}
    assert {"Turtlebot", "Adaptation", "Control", "Types", "mask_functions"} <= package_names
    plan_package = next(package for package in packages if package.name == "Adaptation_Plan")
    plan_behavior = plan_package.public_implementations["Adaptation_Plan.impl"].behavior
    assert plan_behavior is not None
    assert {variable.name for variable in plan_behavior.variables} >= {"minRotation", "maxRotation"}

    output = generate_python(fixture)
    assert {"runtime.py", "turtlebot.py", "adaptation.py", "adaptation_execute.py"} <= output.keys()
    for filename, source in output.items():
        compile(source, filename, "exec")

    with TemporaryDirectory(dir=Path.cwd()) as directory:
        generated_path = Path(directory)
        for filename, source in output.items():
            (generated_path / filename).write_text(source, encoding="utf-8")

        monkeypatch.syspath_prepend(str(generated_path))
        _clear_generated_modules(output)
        importlib.invalidate_caches()
        turtlebot = importlib.import_module("turtlebot")
        system = turtlebot.Turtlebot()
        assert isinstance(system.ctrl_ref0, turtlebot.Adaptation)
        assert isinstance(system.ctrl_ref1, turtlebot.Control)

        execute = importlib.import_module("adaptation_execute").Adaptation_Execute()
        types = importlib.import_module("robo_types")
        assert execute.state == "Initialise"
        execute.step(execute.enabled()[0])
        assert execute.state == "WaitForSignal"

        directions = types.SpinConfig([], 8.0)
        execute.directions.send(directions)
        execute.executePlan.send()
        execute.step(execute.enabled()[0])
        assert execute.state == "SendOutputs"
        assert execute.directions_var is directions
        assert execute.get_directions.receive() is None
        assert execute.spinConfig.receive() is directions
        assert not execute.executePlan.queue

        execute.step(execute.enabled()[0])
        assert execute.state == "FinishAdaptation"
        assert execute.adaptationCompleted.receive() is None
        execute.step(execute.enabled()[0])
        assert execute.state == "WaitForSignal"

    _clear_generated_modules(output)


def test_generated_robochart_files_import_and_execute(monkeypatch) -> None:
    fixture = Path(__file__).resolve().parent / "data" / "artificial" / "04_state_machine_basics.rct"
    output = generate_python(parse_robochart(fixture))
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        generated_path = Path(directory)
        for filename, source in output.items():
            (generated_path / filename).write_text(source, encoding="utf-8")

        monkeypatch.syspath_prepend(str(generated_path))
        sys.modules.pop("runtime", None)
        sys.modules.pop("artificialstatemachine", None)
        importlib.invalidate_caches()
        generated = importlib.import_module("artificialstatemachine")
        machine = generated.DriveLoop()

        machine.start.send()
        machine.step(machine.enabled()[0])

        assert machine.state == "Moving"
        assert machine.speed == 10

    sys.modules.pop("runtime", None)
    sys.modules.pop("artificialstatemachine", None)


def test_generated_nested_timing_fixture_executes() -> None:
    fixture = Path(__file__).resolve().parent / "data" / "artificial" / "07_nested_states_timing.rct"
    output = generate_python(parse_robochart(fixture))
    runtime_namespace: dict[str, object] = {}
    exec(output["runtime.py"], runtime_namespace)
    module_namespace = dict(runtime_namespace)
    module_source = "\n".join(
        line for line in output["artificialnestedtiming.py"].splitlines() if not line.startswith("from runtime import ")
    )
    exec(module_source, module_namespace)
    machine = module_namespace["RecoveryLoop"]()

    machine.fault.send()
    machine.step(machine.enabled()[0])

    assert machine.state == "Recovering__Attempt"
    assert machine.retries == 1

    machine.step(machine.enabled()[0])

    assert machine.state == "Recovering__Backoff"
    assert machine.clock.now() == 5

    machine.step(machine.enabled()[0])

    assert machine.state == "Recovering__Attempt"
    assert machine.retries == 2
