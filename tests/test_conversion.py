from pathlib import Path

from robotransform.convert import (
    _aadl_packages_from_input,
    generate_aadl,
    generate_aadl_model,
    generate_logical_aadl,
    generate_messages_aadl,
)
from robotransform.utils import MapleKStore, Store, parse_robochart, write_output


def test_turtlebot_conversion():
    datapath = Path(__file__).resolve().parent / "data" / "turtlebot"
    store = MapleKStore(
        datapath / Path("Adaptation_Monitor.rct"),
        datapath / Path("Adaptation_Analyse.rct"),
        datapath / Path("Adaptation_Plan.rct"),
        datapath / Path("Adaptation_Legitimate.rct"),
        datapath / Path("Adaptation_Execute.rct"),
        datapath / Path("Adaptation_Knowledge.rct"),
        # (
        #     datapath / Path("Turtlebot.rct"),
        #     datapath / Path("sequence_functions.rct"),
        # )
    )
    messages, logical = generate_aadl(store)
    write_output(messages, Path(__file__).resolve().parent / Path("messages.aadl"))
    write_output(logical, Path(__file__).resolve().parent / Path("turtlebot.aadl"))
    assert "<textx:" not in logical
    assert "-- entry: get_laserScans; laserScans?laserScans_var; set_laserScans!(laserScans_var ^ <laserScan_data>);" in logical


def test_screw_conversion():
    datapath = Path(__file__).resolve().parent / "data" / "screw"
    store = MapleKStore(
        datapath / Path("Adaptation_Monitor.rct"),
        datapath / Path("Adaptation_Analyse.rct"),
        datapath / Path("Adaptation_Plan.rct"),
        datapath / Path("Adaptation_Legitimate.rct"),
        datapath / Path("Adaptation_Execute.rct"),
        datapath / Path("Adaptation_Knowledge.rct"),
    )
    messages, logical = generate_aadl(store)
    write_output(messages, Path(__file__).resolve().parent / Path("messages.aadl"))
    write_output(logical, Path(__file__).resolve().parent / Path("screw.aadl"))

def test_state_machine_to_thread_behavior_annex():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("state.rct"))
    _, output = generate_aadl(package)

    assert "thread Adaptation_Execute" in output
    assert "thread implementation Adaptation_Execute.impl for Adaptation_Execute" in output
    assert "Initialise: initial state;" in output
    assert "WaitForSignal -[on dispatch executePlan]-> SendOutputs" in output
    assert "-- entry: get_directions; directions?directions_var; spinConfig!directions_var;" in output
    assert "-- event adaptationCompleted;" in output


def test_typed_event_to_event_data_port():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("event.rct"))
    _, output = generate_aadl(package)

    assert "process Control" in output
    assert "spinConfig: in out event data port messages::SpinConfig;" in output


def test_connection_to_aadl_connection_with_component_ports():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("controller.rct"))
    _, output = generate_aadl(package)

    assert "process implementation Adaptation.impl for Adaptation" in output
    assert "connections" in output
    assert "Adaptation_laserScan_to_stm_ref0_laserScan: laserScan -> stm_ref0.laserScan;" in output


def test_record_types_to_data_components():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("record.rct"))
    _, output = generate_aadl(package)

    assert "data Direction" in output
    assert "end Direction;" in output


def test_generate_aadl_returns_messages_and_logical():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("controller.rct"))
    messages_output, logical_output = generate_aadl(package)

    assert "package messages" in messages_output
    assert "data LaserScan" in messages_output
    assert "package Adaptation" in logical_output


def test_aadl_packages_from_input_package():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("controller.rct"))

    robo_packages, packages = _aadl_packages_from_input(package)

    assert len(robo_packages) == 1
    assert len(packages) == 1
    assert str(robo_packages[0].name) == "Adaptation"
    assert packages[0].name == "Adaptation"


def test_aadl_packages_from_input_store():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    store = Store(packages=[datapath / Path("controller.rct")])

    robo_packages, packages = _aadl_packages_from_input(store)

    assert {str(package.name) for package in robo_packages} == {"Adaptation", "Types"}
    assert {package.name for package in packages} == {"Adaptation", "Types"}


def test_generate_aadl_model_returns_in_memory_packages():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("state.rct"))

    packages = generate_aadl_model(package)

    assert len(packages) == 1
    assert packages[0].name == "Adaptation_Execute"
    assert "Adaptation_Execute.impl" in packages[0].public_implementations


def test_generate_logical_aadl_returns_output():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("controller.rct"))
    output = generate_logical_aadl(package)

    assert "package Adaptation" in output


def test_generate_messages_aadl_returns_output():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("controller.rct"))
    output = generate_messages_aadl(package)

    assert "package messages" in output
    assert "data LaserScan" in output
