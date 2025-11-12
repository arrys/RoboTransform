from pathlib import Path

# from src.robotransform.main import MapleKStore, dump_messages, parse_robochart, dump_logical
from src.robotransform.main import MapleKStore, parse_robochart, dump_logical


def test_basic():
    datapath = Path(__file__).resolve().parent / "data" / "turtlebot"
    rcpackage = parse_robochart(datapath / Path("Adaptation.rct"))
    # extract_messages(rcpackage)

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
