from pathlib import Path

from robotransform.main import MapleKStore, dump_messages, dump_logical, Store


def test_messages():
    datapath = Path(__file__).resolve().parent / "data" / "turtlebot"
    dump_messages(Store((datapath / Path("Types.rct"),)), Path("messages.aadl"))


def test_logical():
    datapath = Path(__file__).resolve().parent / "data" / "turtlebot"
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


def test_nested_state_machines():
    datapath = Path(__file__).resolve().parent / "data" / "turtlebot"
    for filepath in (Path("Adaptation_Analyse.rct"), Path("Adaptation_Plan.rct")):
        store = Store((datapath / filepath,))
        package = store.load().get(datapath / filepath)
        dump_logical(store, Path(f"{filepath.stem}_logical.aadl"))
