import json

import pytest

from robotransform.aadl.io import load_aadl_bundle, loads_aadl
from robotransform.aadl.model import Assignment, ConditionGuard, If, ResetClock, Send, Sequence, Wait
from robotransform.robochart.convert import (
    _aadl_packages_from_input,
    generate_aadl_bundle,
    generate_aadl_model,
)
from robotransform.robochart.parser import MissingImportError, Store, parse_robochart
from tests.paths import MODELS


def test_missing_imports_are_available_through_the_public_api():
    fixture = MODELS / "parser" / "functions.rct"
    missing = fixture.parent / "sequence_toolkit.rct"

    store = Store([fixture])
    store.load()
    assert store.missing_imports == [missing]

    with pytest.raises(MissingImportError, match="The following RoboChart imports do not exist") as error:
        generate_aadl_model(fixture, strict_imports=True)

    assert error.value.paths == (missing,)

def test_turtlebot_conversion(tmp_path):
    datapath = MODELS / "turtlebot"
    store = Store([
        datapath / "Adaptation_Monitor.rct",
        datapath / "Adaptation_Analyse.rct",
        datapath / "Adaptation_Plan.rct",
        datapath / "Adaptation_Legitimate.rct",
        datapath / "Adaptation_Execute.rct",
        datapath / "Adaptation_Knowledge.rct",
    ])
    bundle = generate_aadl_bundle(store)
    messages = bundle["messages.aadl"]
    logical = "\n".join(value for name, value in bundle.items() if name.endswith(".aadl") and name != "messages.aadl")
    assert "package messages" in messages
    assert "<textx:" not in logical
    for name, contents in bundle.items():
        if name.endswith(".aadl"):
            (tmp_path / name).write_text(contents, encoding="utf-8")
    imported, _ = load_aadl_bundle(tmp_path)
    assert [package.name for package in imported] == [
        package.name for package in loads_aadl(bundle["model.aadl.json"])
    ]


def test_screw_conversion():
    datapath = MODELS / "screw"
    store = Store([
        datapath / "Adaptation_Monitor.rct",
        datapath / "Adaptation_Analyse.rct",
        datapath / "Adaptation_Plan.rct",
        datapath / "Adaptation_Legitimate.rct",
        datapath / "Adaptation_Execute.rct",
        datapath / "Adaptation_Knowledge.rct",
    ])
    bundle = generate_aadl_bundle(store)
    messages = bundle["messages.aadl"]
    logical = "\n".join(value for name, value in bundle.items() if name.endswith(".aadl") and name != "messages.aadl")
    assert "package messages" in messages
    assert "thread implementation" in logical


NEGATION_FIXTURE = """package Negation

stm Negation {
  var flag : boolean
  var other : boolean
  initial i0
  state Waiting {}
  state Positive {}
  state Negative {}
  transition initialize { from i0 to Waiting }
  transition whenFlag {
    from Waiting
    to Positive
    condition flag
  }
  transition whenNotFlag {
    from Waiting
    to Negative
    condition not flag
  }
}
"""


def _negation_aadl(condition: str) -> str:
    """Convert the negation fixture with ``whenNotFlag`` using ``condition``."""
    source = NEGATION_FIXTURE.replace("condition not flag", f"condition {condition}")
    return generate_aadl_bundle(source)["Negation.aadl"]


def test_condition_negation_survives_conversion():
    """A negated RoboChart condition must not collapse onto its positive twin.

    ``Not`` used to match the ``not`` keyword without capturing it, so every
    ``condition not x`` rendered as ``x``.  Complementary guards then became
    identical, making one of the two branches unreachable in the state machine.
    """
    logical = _negation_aadl("not flag")

    assert "Waiting -[flag]-> Positive;" in logical
    assert "Waiting -[not flag]-> Negative;" in logical


def test_repeated_negation_is_preserved():
    logical = _negation_aadl("not not flag")

    assert "Waiting -[not flag]-> Negative;" not in logical
    assert "Waiting -[not not flag]-> Negative;" in logical


def test_negation_of_a_conjunction_is_preserved():
    logical = _negation_aadl("not (flag /\\ other)")

    assert "Waiting -[not (flag  and  other)]-> Negative;" in logical


def test_navigation_conversion_preserves_architecture_and_behavior():
    navigation = MODELS / "navigation"

    files = {name: text for name, text in generate_aadl_bundle(navigation / "Navigation.rct").items() if name.endswith(".aadl")}
    # Generate from source so this test also works in a clean checkout.
    assert all(filename.endswith(".aadl") for filename in files)
    assert "ApplyRotation, VerificationDone: state;" in files["Adaptation_Legitimate.aadl"]

    logical = "\n".join(files.values())
    assert logical.count("annex behavior_specification {**") == 7
    assert "package Turtlebot" in logical
    assert "package Adaptation_Analyse" in logical
    assert "package Adaptation_Execute" in logical
    assert "package mask_functions" in logical
    assert "with Base_Types, Adaptation, Control;" in files["Turtlebot.aadl"]
    assert "ctrl_ref0: process Adaptation::Adaptation;" in logical
    assert "ctrl_ref1: process Control::Control;" in logical
    assert "Turtlebot_lidar_to_ctrl_ref1_lidar: port Turtlebot.lidar -> ctrl_ref1.lidar;" in logical
    assert "sequence_toolkit" not in files["Types.aadl"]
    assert "s0: initial complete state;" in files["Control.aadl"]
    assert "WaitForSignal, SendOutputs: complete state;" in files["Adaptation_Execute.aadl"]
    assert "directions?(directions_var); spinConfig!(directions_var); adaptationCompleted!" in files["Adaptation_Execute.aadl"]
    assert "{ set_laserScans?(laserScans_var) };" in files["Adaptation_Knowledge.aadl"]
    assert "Initialise: initial complete state;" not in files["Adaptation_Execute.aadl"]
    assert "WindowUpdated, MaskCalculated, AnalysisComplete: state;" in files["Adaptation_Analyse.aadl"]
    assert "data Adaptation_Monitor_LaserScan extends messages::LaserScan" in files["Adaptation_Monitor.aadl"]
    assert "Data_Model" not in files["messages.aadl"]

    for source in files.values():
        with_line = next(
            (line.strip() for line in source.splitlines() if line.strip().startswith("with ")),
            None,
        )
        if with_line is None:
            continue
        body = source.replace(with_line, "", 1)
        imported_packages = with_line.removeprefix("with ").removesuffix(";").split(", ")
        assert all(f"{package}::" in body for package in imported_packages)


def test_state_machine_to_thread_behavior_annex():
    datapath = MODELS / "parser"
    package = parse_robochart(datapath / "state.rct")
    bundle = generate_aadl_bundle(package)
    _ = bundle["messages.aadl"]
    output = "\n".join(value for name, value in bundle.items() if name.endswith(".aadl") and name != "messages.aadl")

    assert "thread Adaptation_Execute" in output
    assert "thread implementation Adaptation_Execute.impl" in output
    assert "Initialise: initial state;" in output
    assert "t0: Initialise -[]-> WaitForSignal;" in output
    assert "t1: WaitForSignal -[on dispatch executePlan]-> SendOutputs" in output
    assert "{ get_directions!; directions?(directions_var); spinConfig!(directions_var) };" in output
    assert "{ adaptationCompleted! };" in output


def test_typed_event_to_event_data_port():
    datapath = MODELS / "parser"
    package = parse_robochart(datapath / "event.rct")
    bundle = generate_aadl_bundle(package)
    _ = bundle["messages.aadl"]
    output = "\n".join(value for name, value in bundle.items() if name.endswith(".aadl") and name != "messages.aadl")

    assert "process Control" in output
    assert "spinConfig: in out event data port messages::SpinConfig;" in output


def test_connection_to_aadl_connection_with_component_ports():
    datapath = MODELS / "parser"
    package = parse_robochart(datapath / "controller.rct")
    bundle = generate_aadl_bundle(package)
    _ = bundle["messages.aadl"]
    output = "\n".join(value for name, value in bundle.items() if name.endswith(".aadl") and name != "messages.aadl")

    assert "process implementation Adaptation.impl" in output
    assert "connections" in output
    assert "Adaptation_laserScan_to_stm_ref0_laserScan: port laserScan -> stm_ref0.laserScan;" in output


def test_generate_aadl_model_preserves_structured_connection_endpoints():
    datapath = MODELS / "parser"
    package = parse_robochart(datapath / "controller.rct")

    aadl_package = generate_aadl_model(package)[0]
    connection = next(
        conn
        for conn in aadl_package.public_implementations["Adaptation.impl"].connections
        if conn.name == "Adaptation_laserScan_to_stm_ref0_laserScan"
    )

    assert connection.source.component is None
    assert connection.source.feature == "laserScan"
    assert connection.destination.component == "stm_ref0"
    assert connection.destination.feature == "laserScan"
    assert connection.to_aadl("    ") == (
        "    Adaptation_laserScan_to_stm_ref0_laserScan: port laserScan -> stm_ref0.laserScan;"
    )


def test_connected_controller_preserves_signal_path_in_aadl():
    fixture = MODELS / "artificial" / "05_controller_connections.rct"
    bundle = generate_aadl_bundle(fixture, strict_imports=True)
    package, = [item for item in loads_aadl(bundle["model.aadl.json"]) if item.name == "ArtificialController"]
    controller = package.public_implementations["Coordination.impl"]
    expected_connections = [
        ((None, "request"), ("Producer", "request")),
        (("Producer", "ready"), ("Consumer", "ready")),
        (("Consumer", "response"), (None, "response")),
    ]
    assert [
        ((link.source.component, link.source.feature), (link.destination.component, link.destination.feature))
        for link in controller.connections
    ] == expected_connections
    assert {name: (part.category, part.component_type, part.component_implementation)
            for name, part in controller.subcomponents.items()} == {
        "Producer": ("thread", "Producer", "impl"),
        "Consumer": ("thread", "Consumer", "impl"),
    }

    aadl = bundle["ArtificialController.aadl"]
    assert "port request -> Producer.request;" in aadl
    assert "port Producer.ready -> Consumer.ready;" in aadl
    assert "port Consumer.response -> response;" in aadl
    for component, trigger, destination, signal in (
        ("Producer", "request", "Produced", "ready"),
        ("Consumer", "ready", "Consumed", "response"),
    ):
        behavior = package.public_implementations[f"{component}.impl"].behavior
        assert behavior.initial_state == "Waiting"
        transition, = behavior.transitions
        assert (transition.source, transition.destination) == ("Waiting", destination)
        assert transition.guard == ConditionGuard(dispatch_events=[trigger])
        *trigger_actions, entry = transition.actions
        assert [action.to_aadl() for action in trigger_actions] == (
            ["-- receive ready?received;"] if component == "Consumer" else []
        )
        assert isinstance(entry, Sequence) and entry.role == "entry"
        send, = entry.actions
        assert isinstance(send, Send) and send.port == signal
        assert send.value == ("7" if component == "Producer" else None)
        actions = "ready!(7)" if component == "Producer" else "ready?(received); response!"
        assert f"Waiting -[on dispatch {trigger}]-> {destination} {{ {actions} }};" in aadl


def test_record_types_to_data_components():
    datapath = MODELS / "parser"
    package = parse_robochart(datapath / "record.rct")
    bundle = generate_aadl_bundle(package)
    _ = bundle["messages.aadl"]
    output = "\n".join(value for name, value in bundle.items() if name.endswith(".aadl") and name != "messages.aadl")

    assert "data Direction" in output
    assert "omega: provides data access Base_Types::Float;" in output
    assert "duration: provides data access Base_Types::Float;" in output
    assert "end Direction;" in output


def test_generate_aadl_model_preserves_record_fields():
    datapath = MODELS / "parser"
    package = parse_robochart(datapath / "record.rct")

    aadl_package = generate_aadl_model(package)[0]
    direction = aadl_package.public_types["Direction"]

    assert [field.name for field in direction.data_fields] == ["omega", "duration"]
    assert [field.data_type for field in direction.data_fields] == ["Base_Types::Float", "Base_Types::Float"]


def test_generate_aadl_model_preserves_sequence_type_metadata():
    datapath = MODELS / "parser"
    package = parse_robochart(datapath / "record.rct")

    aadl_package = generate_aadl_model(package)[0]
    spin_config = aadl_package.public_types["SpinConfig"]
    commands = spin_config.data_fields[0]

    assert commands.name == "commands"
    assert commands.data_type.collection_kind == "sequence"
    assert str(commands.data_type) == "Direction"
    assert commands.data_type.source == "[Direction]"
    assert commands.to_aadl("    ") == "    commands: provides data access Direction;"


def test_collection_types_survive_outside_record_fields_and_json_round_trip():
    from robotransform.aadl.io import dumps_aadl, loads_aadl
    from robotransform.aadl.model import SubprogramAccess, TypeReference
    from robotransform.codegen.api import PythonCodegenOptions, generate_python_from_aadl

    packages = generate_aadl_model("""package Collections
      interface Samples {
        event samples : Seq(real)
        consume(values : Seq(real)) [terminates]
      }
      stm Collector {
        uses Samples
        var values : Seq(real)
        var pair : int * boolean
        var matrixValues : matrix(real, 2, 3)
        initial i0
        state Idle {}
        transition start { from i0 to Idle }
      }
    """)
    restored = loads_aadl(dumps_aadl(packages))
    assert restored == packages
    package = next(item for item in restored if item.name == 'Collections')
    thread = package.public_types['Collector']
    payload = thread.features['samples'].data_type
    assert isinstance(payload, TypeReference)
    assert payload.collection_kind == 'sequence'
    operation = thread.features['consume']
    assert isinstance(operation, SubprogramAccess)
    assert operation.parameters[0].data_type == payload
    implementation = next(item for item in package.public_implementations.values() if item.behavior)
    variables = {item.name: item.data_type for item in implementation.behavior.variables}
    assert variables['values'] == payload
    assert variables['pair'].collection_kind == 'product'
    assert variables['pair'].element_types == ['Base_Types::Integer', 'Base_Types::Boolean']
    assert variables['matrixValues'].dimensions == [2, 3]
    generated = generate_python_from_aadl(restored, PythonCodegenOptions(operation_placeholders=True))
    for name, source in generated.items():
        if name.endswith('.py'):
            compile(source, name, 'exec')


def test_controller_data_preserves_sequence_type_in_json():
    from robotransform.aadl.io import dumps_aadl, loads_aadl

    packages = generate_aadl_model('''package Collections
      controller Storage { var stored : Seq(real) }
    ''')
    restored = loads_aadl(dumps_aadl(packages))
    stored = [item for package in restored for impl in package.public_implementations.values()
              for item in impl.subcomponents.values() if item.name == 'stored']
    assert len(stored) == 1
    assert stored[0].component_type.collection_kind == 'sequence'
    assert stored[0].component_type.element_type == 'Base_Types::Float'


def test_generate_aadl_model_preserves_product_type_metadata():
    package = parse_robochart(
        """
        package ProductTypes

        record Point {
          coordinates : real * real
        }
        """
    )

    aadl_package = generate_aadl_model(package)[0]
    coordinates = aadl_package.public_types["Point"].data_fields[0]

    assert coordinates.data_type.collection_kind == "product"
    assert [str(element_type) for element_type in coordinates.data_type.element_types] == [
        "Base_Types::Float",
        "Base_Types::Float",
    ]
    assert coordinates.to_aadl("    ") == "    coordinates: provides data access Base_Types::Float;"


def test_generate_aadl_model_preserves_vector_and_matrix_type_metadata():
    package = parse_robochart(
        """
        package ArrayTypes

        record Samples {
          direction : vector(real, 3)
          transform : matrix(real, 3, 3)
        }
        """
    )

    aadl_package = generate_aadl_model(package)[0]
    fields = aadl_package.public_types["Samples"].data_fields

    assert fields[0].data_type.collection_kind == "vector"
    assert fields[0].data_type.dimensions == [3]
    assert str(fields[0].data_type.element_type) == "Base_Types::Float"
    assert fields[1].data_type.collection_kind == "matrix"
    assert fields[1].data_type.dimensions == [3, 3]
    assert str(fields[1].data_type.element_type) == "Base_Types::Float"


def test_int_type_maps_to_aadl_integer():
    package = parse_robochart(
        """
        package IntegerTypes

        stm Counter {
          var count : int
          state Idle {}
        }
        """
    )

    bundle = generate_aadl_bundle(package)

    _ = bundle["messages.aadl"]

    output = "\n".join(value for name, value in bundle.items() if name.endswith(".aadl") and name != "messages.aadl")

    assert "count: Base_Types::Integer;" in output
    assert "messages::int" not in output


def test_generate_aadl_model_preserves_structured_behavior_actions():
    package = parse_robochart(
        """
        package BehaviorActions

        stm DriveController {
          var speed : int
          initial i0
          state Idle {}
          state Moving {}
          transition t0 {
            from i0
            to Idle
          }
          transition t1 {
            from Idle
            to Moving
            action speed = 10
          }
        }
        """
    )

    aadl_package = generate_aadl_model(package)[0]
    transition = aadl_package.public_implementations["DriveController.impl"].behavior.transitions[0]

    assert isinstance(transition.actions[0], Assignment)
    assert transition.actions[0].to_aadl() == "speed := 10;"


def test_generate_aadl_model_preserves_arithmetic_operators():
    package = parse_robochart(
        """
        package ArithmeticActions

        stm Controller {
          var speed : int
          var scale : int
          initial i0
          state Idle {}
          state Active {}
          transition t0 { from i0 to Idle }
          transition t1 {
            from Idle
            to Active
            action speed = speed + 2 * scale
          }
        }
        """
    )

    behavior = generate_aadl_model(package)[0].public_implementations["Controller.impl"].behavior
    action = next(transition.actions[0] for transition in behavior.transitions if transition.actions)

    assert action.to_aadl() == "speed := speed + 2 * scale;"


def test_generate_aadl_model_preserves_conditional_action_branches():
    package = parse_robochart(
        """
        package ConditionalActions

        stm Controller {
          var ready : boolean
          var result : int
          initial i0
          state Idle {}
          state Active {
            entry if ready then result = 1 else result = 2 end
          }
          transition t0 {
            from i0
            to Idle
          }
          transition t1 {
            from Idle
            to Active
          }
        }
        """
    )

    behavior = generate_aadl_model(package)[0].public_implementations["Controller.impl"].behavior
    wrapper = next(transition.actions[0] for transition in behavior.transitions if transition.actions)
    action = wrapper.actions[0]

    assert isinstance(wrapper, Sequence)
    assert isinstance(action, If)
    assert action.condition == "ready"
    assert action.then_actions[0].to_aadl() == "result := 1;"
    assert action.else_actions[0].to_aadl() == "result := 2;"


def test_state_actions_keep_structured_runtime_actions():
    package = parse_robochart(
        """
        package StateActions

        stm Controller {
          event result : int
          var value : int
          initial i0
          state Idle {}
          state Active {
            entry result!value
          }
          transition t0 { from i0 to Idle }
          transition t1 { from Idle to Active }
        }
        """
    )

    behavior = generate_aadl_model(package)[0].public_implementations["Controller.impl"].behavior
    wrapper = next(transition.actions[0] for transition in behavior.transitions if transition.actions)

    assert wrapper.to_aadl() == "-- entry: result!value;"
    assert isinstance(wrapper.actions[0], Send)
    assert wrapper.actions[0].to_aadl() == "-- send result!value;"


def test_state_wait_actions_keep_their_duration():
    package = parse_robochart(
        """
        package WaitActions

        stm Controller {
          initial i0
          state Idle {}
          state Active { entry wait(5) }
          transition t0 { from i0 to Idle }
          transition t1 { from Idle to Active }
        }
        """
    )

    behavior = generate_aadl_model(package)[0].public_implementations["Controller.impl"].behavior
    wrapper = next(transition.actions[0] for transition in behavior.transitions if transition.actions)

    assert wrapper.to_aadl() == "-- entry: wait(5);"
    assert isinstance(wrapper.actions[0], Wait)
    assert wrapper.actions[0].to_aadl() == "-- wait(5);"


def test_action_deadlines_are_attached_to_structured_actions():
    package = parse_robochart(
        """
        package ActionDeadlines

        stm Controller {
          initial i0
          state Idle {}
          state Active {}
          transition t0 { from i0 to Idle }
          transition t1 {
            from Idle
            to Active
            action wait(5) <{ 3 }
          }
        }
        """
    )

    behavior = generate_aadl_model(package)[0].public_implementations["Controller.impl"].behavior
    actions = next(transition.actions for transition in behavior.transitions if transition.actions)

    assert isinstance(actions[0], Wait)
    assert actions[0].deadline == "3"
    assert len(actions) == 1


def test_during_actions_are_preserved_on_behavior_states():
    package = parse_robochart(
        """
        package DuringActions

        stm Controller {
          var count : int
          initial i0
          state Idle {
            during count = count + 1
          }
          transition t0 { from i0 to Idle }
        }
        """
    )

    behavior = generate_aadl_model(package)[0].public_implementations["Controller.impl"].behavior
    wrapper = behavior.states[0].during_actions[0]

    assert wrapper.to_aadl() == "-- during: count := count + 1;"
    assert isinstance(wrapper.actions[0], Assignment)


def test_operation_parameter_types_are_preserved_for_codegen():
    package = parse_robochart(
        """
        package TypedOperations

        robotic platform Robot {
          moveTo(target : real, attempts : int) [terminates]
        }
        """
    )

    aadl_package = generate_aadl_model(package)[0]
    operation = aadl_package.public_types["Robot"].features["moveTo"]

    assert [parameter.name for parameter in operation.parameters] == ["target", "attempts"]
    assert [parameter.data_type for parameter in operation.parameters] == [
        "Base_Types::Float",
        "Base_Types::Integer",
    ]


def test_generate_aadl_model_preserves_structured_behavior_guards():
    package = parse_robochart(
        """
        package BehaviorGuards

        stm DriveController {
          event start
          var speed : int
          initial i0
          state Idle {}
          state Moving {}
          transition t0 {
            from i0
            to Idle
          }
          transition t1 {
            from Idle
            to Moving
            trigger start
            condition speed == 0
          }
        }
        """
    )

    aadl_package = generate_aadl_model(package)[0]
    transition = aadl_package.public_implementations["DriveController.impl"].behavior.transitions[0]

    assert isinstance(transition.guard, ConditionGuard)
    assert transition.guard.dispatch_events == ["start"]
    assert transition.guard.condition == "speed == 0"
    assert transition.guard.to_expression() == "on dispatch start and (speed == 0)"
    exported = aadl_package.to_aadl()
    assert "initialise_variables -[]-> Idle { speed := 0 };" in exported
    assert "Idle -[on dispatch start]-> dispatch_guard_2;" in exported
    assert "t0: dispatch_guard_2 -[speed = 0]-> Moving;" in exported
    assert "dispatch_guard_2 -[otherwise]-> Idle;" in exported


def test_generate_aadl_model_preserves_transition_timing_metadata():
    package = parse_robochart(
        """
        package BehaviorTiming

        stm Timer {
          clock c
          initial i0
          state Idle {}
          state Moving {}
          transition t0 {
            from i0
            to Idle
          }
          transition t1 {
            from Idle
            to Moving
            #c
            <{ 10 }
          }
        }
        """
    )

    aadl_package = generate_aadl_model(package)[0]
    transition = aadl_package.public_implementations["Timer.impl"].behavior.transitions[0]

    assert transition.deadline == "10"
    assert transition.resets == ["c"]
    assert len(transition.actions) == 1
    assert isinstance(transition.actions[0], ResetClock)


def test_nested_states_are_flattened_into_behavior_states():
    package = parse_robochart(
        """
        package NestedStates

        stm Controller {
          initial i0
          state Parent {
            initial ni
            state ChildA {}
            state ChildB {}
            transition n0 {
              from ni
              to ChildA
            }
            transition n1 {
              from ChildA
              to ChildB
            }
          }
          transition t0 {
            from i0
            to Parent
          }
        }
        """
    )

    aadl_package = generate_aadl_model(package)[0]
    behavior = aadl_package.public_implementations["Controller.impl"].behavior

    states = {state.name: state for state in behavior.states}
    transitions = {(transition.source, transition.destination) for transition in behavior.transitions}

    assert {"Parent", "Parent__ChildA", "Parent__ChildB"}.issubset(states)
    assert states["Parent"].initial
    assert states["Parent__ChildA"].initial
    assert behavior.initial_state == "Parent__ChildA"
    assert ("Parent__ChildA", "Parent__ChildB") in transitions


def test_aadl_bundle_includes_nested_state_trace_sidecar():
    fixture = MODELS / "artificial" / "07_nested_states_timing.rct"

    bundle = generate_aadl_bundle(fixture)
    trace = json.loads(bundle["ArtificialNestedTiming.trace.json"])
    elements = trace["elements"]
    state = elements["ArtificialNestedTiming::RecoveryLoop.impl.Recovering__Attempt"]
    transition = next(
        value
        for key, value in elements.items()
        if key.startswith("ArtificialNestedTiming::RecoveryLoop.impl.t")
        and value["source_state"] == ["Recovering", "Attempt"]
        and value["target_state"] == ["Recovering", "Backoff"]
    )

    assert trace["schema_version"] == 2
    assert trace["aadl_file"] == "ArtificialNestedTiming.aadl"
    summary = trace["state_machines"]["ArtificialNestedTiming::RecoveryLoop.impl"]
    assert summary["max_nesting_depth"] == 1
    assert summary["states_by_depth"] == {"0": 2, "1": 2}
    assert state["source_file"] == fixture.name
    assert state["aadl_name"] == "Recovering__Attempt"
    assert state["robochart_path"] == ["Recovering", "Attempt"]
    assert state["parent"] == "Recovering"
    assert state["parent_path"] == ["Recovering"]
    assert state["ancestors"] == ["Recovering"]
    assert state["nesting_depth"] == 1
    assert transition["scope"] == ["Recovering"]
    assert transition["source_depth"] == 1
    assert transition["target_depth"] == 1
    assert transition["depth_change"] == 0
    assert transition["common_ancestor"] == ["Recovering"]
    assert transition["exited_states"] == [["Recovering", "Attempt"]]
    assert transition["entered_states"] == [["Recovering", "Backoff"]]
    assert transition["source_line"] > 0


def test_nested_state_transitions_preserve_crossed_entry_and_exit_actions():
    package = parse_robochart(
        """
        package NestedStateActions

        stm Controller {
          event done
          initial i0
          state Parent {
            entry enterParent
            exit exitParent
            initial ni
            state ChildA {
              entry enterA
              exit exitA
            }
            state ChildB {
              entry enterB
            }
            transition n0 {
              from ni
              to ChildA
            }
            transition n1 {
              from ChildA
              to ChildB
              action done
            }
          }
          state Outside {}
          transition t0 {
            from i0
            to Parent
          }
          transition t1 {
            from Parent
            to Outside
          }
        }
        """
    )

    aadl_package = generate_aadl_model(package)[0]
    behavior = aadl_package.public_implementations["Controller.impl"].behavior
    nested_transition = next(
        transition
        for transition in behavior.transitions
        if transition.source == "Parent__ChildA" and transition.destination == "Parent__ChildB"
    )
    parent_exit_transition = next(
        transition
        for transition in behavior.transitions
        if transition.source == "Parent" and transition.destination == "Outside"
    )

    assert [action.to_aadl() for action in nested_transition.actions] == [
        "-- exit: exitA;",
        "-- event done;",
        "-- entry: enterB;",
    ]
    assert [action.to_aadl() for action in parent_exit_transition.actions] == ["-- exit: exitParent;"]


def test_generate_aadl_returns_messages_and_logical():
    datapath = MODELS / "parser"
    package = parse_robochart(datapath / "controller.rct")
    bundle = generate_aadl_bundle(package)
    messages_output = bundle["messages.aadl"]
    logical_output = "\n".join(value for name, value in bundle.items() if name.endswith(".aadl") and name != "messages.aadl")

    assert "package messages" in messages_output
    assert "data LaserScan" in messages_output
    assert "package Adaptation" in logical_output


def test_aadl_packages_from_input_package():
    datapath = MODELS / "parser"
    package = parse_robochart(datapath / "controller.rct")

    robo_packages, packages = _aadl_packages_from_input(package)

    assert len(robo_packages) == 1
    assert len(packages) == 1
    assert str(robo_packages[0].name) == "Adaptation"
    assert packages[0].name == "Adaptation"


def test_aadl_packages_from_input_store():
    datapath = MODELS / "parser"
    store = Store(packages=[datapath / "controller.rct"])

    robo_packages, packages = _aadl_packages_from_input(store)

    assert {str(package.name) for package in robo_packages} == {"Adaptation", "Types"}
    assert {package.name for package in packages} == {"Adaptation", "Types"}


def test_generate_aadl_model_returns_in_memory_packages():
    datapath = MODELS / "parser"
    package = parse_robochart(datapath / "state.rct")

    packages = generate_aadl_model(package)

    assert len(packages) == 2
    assert packages[-1].name == "messages"
    assert packages[0].name == "Adaptation_Execute"
    assert "Adaptation_Execute.impl" in packages[0].public_implementations


def test_bundle_contains_logical_aadl():
    datapath = MODELS / "parser"
    package = parse_robochart(datapath / "controller.rct")
    output = generate_aadl_bundle(package)["Adaptation.aadl"]

    assert "package Adaptation" in output


def test_bundle_contains_messages_aadl():
    datapath = MODELS / "parser"
    package = parse_robochart(datapath / "controller.rct")
    output = generate_aadl_bundle(package)["messages.aadl"]

    assert "package messages" in output
    assert "data LaserScan" in output


def test_artificial_progression_conversion():
    datapath = MODELS / "artificial"
    files = sorted(datapath.glob("*.rct"))

    for file_path in files:
        package = parse_robochart(file_path)
        bundle = generate_aadl_bundle(package)
        messages = bundle["messages.aadl"]
        logical = "\n".join(value for name, value in bundle.items() if name.endswith(".aadl") and name != "messages.aadl")
        assert "package messages" in messages
        assert f"package {package.name}" in logical

    records = generate_aadl_model(parse_robochart(datapath / "02_records_and_collections.rct"))[0]
    scan_window = records.public_types["ScanWindow"]
    assert scan_window.data_fields[0].data_type.collection_kind == "sequence"
    assert scan_window.data_fields[1].data_type.collection_kind == "product"
    assert scan_window.data_fields[2].data_type.collection_kind == "vector"
    assert scan_window.data_fields[3].data_type.collection_kind == "matrix"

    controller = generate_aadl_model(parse_robochart(datapath / "05_controller_connections.rct"))[0]
    controller_impl = controller.public_implementations["Coordination.impl"]
    assert {"Producer", "Consumer"}.issubset(controller.public_types)
    assert len(controller_impl.connections) == 3

    nested = generate_aadl_model(parse_robochart(datapath / "07_nested_states_timing.rct"))[0]
    nested_behavior = nested.public_implementations["RecoveryLoop.impl"].behavior
    nested_state_names = {state.name for state in nested_behavior.states}
    assert {"Recovering__Attempt", "Recovering__Backoff"}.issubset(nested_state_names)
    timed_transition = next(
        transition
        for transition in nested_behavior.transitions
        if transition.source == "Recovering__Attempt" and transition.destination == "Recovering__Backoff"
    )
    assert timed_transition.deadline == "10"
    assert timed_transition.resets == ["retryClock"]

    integrated = generate_aadl_model(parse_robochart(datapath / "08_integrated_architecture.rct"))[0]
    module_impl = integrated.public_implementations["IntegratedRobot.impl"]
    assert "Adaptation" in module_impl.subcomponents
    assert "Base" in module_impl.subcomponents
    assert len(module_impl.connections) == 2
