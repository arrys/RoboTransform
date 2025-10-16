from pathlib import Path

from src.robotransform.main import MapleKStore, extract_messages, parse_robochart, extract_logical


def test_basic():
    datapath = Path(__file__).resolve().parent / "data"
    extract_messages(parse_robochart(datapath / "robo.rct"))
    store = MapleKStore(
        datapath / Path("monitor.rct"),
        datapath / Path("analyse.rct"),
        datapath / Path("plan.rct"),
        datapath / Path("legitimate.rct"),
        datapath / Path("execute.rct"),
        datapath / Path("knowledge.rct"),
    )
    store.verify()
    extract_logical(store)
