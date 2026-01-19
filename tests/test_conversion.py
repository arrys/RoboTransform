from pathlib import Path

from robotransform.convert import robocart_package_to_aadl_full, dump_aadl
from robotransform.main import parse_robochart, MapleKStore


def test_conversion():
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
    dump_aadl(store, Path("aadl.aadl"))
