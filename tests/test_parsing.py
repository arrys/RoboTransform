from collections import Counter
from pathlib import Path
from robotransform.utils import parse_robochart


def test_import_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("imports.rct"))
    assert str(package.name) == "Adaptation"
    assert len(package.imports) == 7
    assert str(package.imports[6]) == "Types::*"


def test_event_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("event.rct"))
    assert str(package.name) == "Control"
    assert len(package.imports) == 0
    controller = package.controllers[0]
    assert len(controller.events) == 1


def test_function_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("functions.rct"))
    assert package.functions[0].postconditions


def test_transition_reset_without_deadline_parsing():
    package = parse_robochart(
        """
        package ResetCase

        stm ResetCase {
          clock c
          initial i0
          state A {}
          state B {}
          transition t0 {
            from A
            to B
            #c
          }
        }
        """
    )

    transition = package.machines[0].transitions[0]
    assert len(transition.reset) == 1
    assert transition.deadline is None


def test_structured_state_body_parsing():
    package = parse_robochart(
        """
        package StateBodyCase

        stm StateBodyCase {
          event done
          state A {
            entry done
            state Nested {}
            transition t0 {
              from Nested
              to Nested
            }
          }
        }
        """
    )

    state = package.machines[0].nodes[0]
    assert len(state.actions) == 1
    assert len(state.nodes) == 1
    assert len(state.transitions) == 1


def test_textx_range_and_parenthesized_expression_parsing():
    package = parse_robochart(
        """
        package RangeCase

        function f(x : int) : int {
          precondition x in [1, 3)
          postcondition result == (x)
        }
        """
    )
    assert package.functions[0].preconditions


def test_uses_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("uses.rct"))
    assert str(package.name) == "Control"
    assert len(package.imports) == 2
    controller = package.controllers[0]
    assert controller.name == "Control"
    assert len(controller.events) == 2
    assert len(controller.uses) == 1
    assert len(controller.requires) == 1
    assert len(controller.machines) == 1
    machine = controller.machines[0]
    assert len(machine.nodes) == 2
    assert len(machine.transitions) == 1
    transition = machine.transitions[0]


def test_controller_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("controller.rct"))
    assert str(package.name) == "Adaptation"
    assert len(package.imports) == 7
    assert str(package.imports[6]) == "Types::*"
    controller = package.controllers[0]


def test_state_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("state.rct"))
    assert str(package.name) == "Adaptation_Execute"
    assert len(package.imports) == 1
    assert str(package.imports[0]) == "Types::*"
    assert len(package.machines) == 1
    machine = package.machines[0]
    assert str(machine.name) == "Adaptation_Execute"
    nodes = machine.nodes
    assert len(nodes) == 5
    transitions = machine.transitions

    assert len(transitions) == 5
    assert len(machine.variables) == 0
    assert len(machine.provides) == 0
    assert len(machine.requires) == 0


def test_record_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("record.rct"))


def test_types_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("types.rct"))


def test_module_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("module.rct"))
    assert len(package.modules) == 1


def test_problem_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("problem.rct"))


def test_monitor_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("monitor.rct"))


def test_analyse_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("analyse.rct"))


def test_plan_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("plan.rct"))


def test_execute_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("execute.rct"))


def test_knowledge_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("knowledge.rct"))


def test_variable_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("analyse.rct"))
    assert len(package.machines) == 1
    state_machine = package.machines[0]
    assert len(state_machine.variables) == 10
    modifier_counts = Counter()
    for variable in state_machine.variables:
        if variable.modifier in ("const", "var"):
            modifier_counts[variable.modifier] += 1
    assert modifier_counts["const"] == 4
    assert modifier_counts["var"] == 6


def test_case_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "screw"
    for file_path in datapath.iterdir():
        package = parse_robochart(file_path)


def test_artificial_progression_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "artificial"
    files = sorted(datapath.glob("*.rct"))

    assert [file_path.name for file_path in files] == [
        "01_minimal_package.rct",
        "02_records_and_collections.rct",
        "03_interfaces_functions.rct",
        "04_state_machine_basics.rct",
        "05_controller_connections.rct",
        "06_module_platform.rct",
        "07_nested_states_timing.rct",
        "08_integrated_architecture.rct",
    ]
    for file_path in files:
        package = parse_robochart(file_path)
        assert str(package.name).startswith("Artificial")
