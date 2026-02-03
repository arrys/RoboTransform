from pathlib import Path

from robotransform.convert import dump_aadl
from robotransform.main import parse_robochart, MapleKStore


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
    dump_aadl(store, Path("turtlebot.aadl"))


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
    dump_aadl(store, Path("screw.aadl"))


def test_state_machine_to_process_modes_threads_transitions():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("state.rct"))
    output = dump_aadl(package)

    assert "process Adaptation_Execute" in output
    assert "process implementation Adaptation_Execute.impl for Adaptation_Execute" in output
    assert "Initialise: initial mode;" in output
    assert "WaitForSignal -[executePlan]-> SendOutputs;" in output
    assert "Initialise_thread: thread Adaptation_Execute_Initialise_Thread.impl;" in output


def test_typed_event_to_event_data_port():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("event.rct"))
    output = dump_aadl(package)

    assert "system Control" in output
    assert "spinConfig: in out event data port messages::SpinConfig;" in output


def test_connection_to_aadl_connection_with_component_ports():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("controller.rct"))
    output = dump_aadl(package)

    assert "system implementation Adaptation.impl for Adaptation" in output
    assert "connections" in output
    assert "Adaptation_laserScan_to_stm_ref0_laserScan: laserScan -> stm_ref0.laserScan;" in output


def test_record_types_to_data_components():
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("record.rct"))
    output = dump_aadl(package)

    assert "data Direction" in output
    assert "end Direction;" in output


def test_dump_aadl_writes_messages_aadl(tmp_path):
    datapath = Path(__file__).resolve().parent / "data" / "parser"
    package = parse_robochart(datapath / Path("controller.rct"))
    output_path = tmp_path / "main.aadl"
    dump_aadl(package, output_path)

    messages_path = tmp_path / "messages.aadl"
    messages_output = messages_path.read_text()

    assert "package messages" in messages_output
    assert "data LaserScan" in messages_output
    assert "data SpinConfig" in messages_output
