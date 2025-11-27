from pathlib import Path
from robotransform.main import parse_robochart


def test_import_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("imports.rct"))
    assert str(rcpackage.name) == "Adaptation"
    assert len(rcpackage.imports) == 7
    assert str(rcpackage.imports[6]) == "Types::*"


def test_event_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("event.rct"))
    assert str(rcpackage.name) == "Control"
    assert len(rcpackage.imports) == 0
    controller = rcpackage.controllers[0]
    assert len(controller.events) == 1


def test_function_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("functions.rct"))


def test_uses_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("uses.rct"))
    assert str(rcpackage.name) == "Control"
    assert len(rcpackage.imports) == 2
    controller = rcpackage.controllers[0]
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
    rcpackage = parse_robochart(datapath / Path("controller.rct"))
    assert str(rcpackage.name) == "Adaptation"
    assert len(rcpackage.imports) == 7
    assert str(rcpackage.imports[6]) == "Types::*"
    controller = rcpackage.controllers[0]
    print(controller)


def test_state_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("state.rct"))


def test_record_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("record.rct"))


def test_types_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("types.rct"))


def test_module_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("module.rct"))
    print(rcpackage.modules)


def test_problem_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("problem.rct"))

def test_monitor_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("monitor.rct"))

def test_analyse_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("analyse.rct"))

def test_plan_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("plan.rct"))

def test_execute_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("execute.rct"))

def test_knowledge_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    rcpackage = parse_robochart(datapath / Path("knowledge.rct"))

def test_case_parsing():
    datapath = Path(__file__).resolve().parent / "data" / "screw"
    for file_path in datapath.iterdir():
        rcpackage = parse_robochart(file_path)
