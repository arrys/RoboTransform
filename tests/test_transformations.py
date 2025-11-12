from pathlib import Path

from src.robotransform.main import MapleKStore, dump_messages, parse_robochart, dump_logical


def test_messages():
    datapath = Path(__file__).resolve().parent / "data" / "turtlebot"
    package = parse_robochart(datapath / Path("Types.rct"))
    dump_messages(package, Path("messages.aadl"))

    # store = MapleKStore(
    #     datapath / Path("Adaptation_Monitor.rct"),
    #     datapath / Path("Adaptation_Analyse.rct"),
    #     datapath / Path("Adaptation_Plan.rct"),
    #     datapath / Path("Adaptation_Legitimate.rct"),
    #     datapath / Path("Adaptation_Execute.rct"),
    #     datapath / Path("Adaptation_Knowledge.rct"),
    # )
    # store.verify()
    # extract_logical(store)

def test_logical():
    datapath = Path(__file__).resolve().parent / "data" / "turtlebot"
    package = parse_robochart(datapath / Path("Types.rct"))

    store = MapleKStore(
        datapath / Path("Adaptation_Monitor.rct"),
        datapath / Path("Adaptation_Analyse.rct"),
        datapath / Path("Adaptation_Plan.rct"),
        datapath / Path("Adaptation_Legitimate.rct"),
        datapath / Path("Adaptation_Execute.rct"),
        datapath / Path("Adaptation_Knowledge.rct"),
    )
    store.verify()
    dump_logical(store, Path("logical.aadl"))
