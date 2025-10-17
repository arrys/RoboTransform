from pathlib import Path

from src.robotransform.main import MapleKStore, extract_messages, parse_robochart, extract_logical


def test_basic():
    datapath = Path(__file__).resolve().parent / "data" / "turtlebot"
    extract_messages(parse_robochart(datapath / "Adaptation_Simple.rct"))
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
