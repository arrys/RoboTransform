import json
import sys

import pytest

from robotransform.cli import main
from tests.paths import MODELS


@pytest.mark.parametrize('message_channels', [False, True])
def test_cli_emits_native_rpclpy_application(monkeypatch, tmp_path, message_channels):
    fixture = MODELS / "artificial" / "04_state_machine_basics.rct"
    aadl = tmp_path / "aadl"
    output = tmp_path / "python"
    monkeypatch.setattr(sys, "argv", ["rt", "to-aadl", str(fixture), "--output", str(aadl)])
    main()
    monkeypatch.setattr(sys, "argv", ["rt", "to-python", str(aadl / "model.aadl.json"),
                                     "--output", str(output),
                                     *(["--message-channels"] if message_channels else [])])
    main()
    assert (output / "rpio_knowledge.py").is_file()
    settings = json.loads((output / "config.json").read_text(encoding="utf-8"))
    channel = "message" if message_channels else "event"
    for entry in settings.values():
        assert {channel + "In", channel + "Out"} <= entry["config"].keys()
    assert (output / "main.py").is_file()
    assert (output / "nodes").is_dir()
    assert not (output / "runtime").exists()


def test_cli_strict_imports_reports_missing_file(monkeypatch, capsys):
    fixture = MODELS / "parser" / "functions.rct"
    monkeypatch.setattr(sys, "argv", ["rt", "to-aadl", str(fixture), "--strict-imports", "--output", "unused"])

    with pytest.raises(SystemExit, match="2"):
        main()

    assert "The following RoboChart imports do not exist" in capsys.readouterr().err
def test_cli_rejects_removed_positional_interface(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["rt", "model.rct", "--python", "--output", "unused"])
    with pytest.raises(SystemExit, match="2"):
        main()
    assert "invalid choice" in capsys.readouterr().err


def test_cli_rejects_removed_backend_selector(monkeypatch, capsys):
    monkeypatch.setattr(sys, 'argv', ['rt', 'to-python', 'unused.json', '--output', 'unused', '--backend', 'standalone'])
    with pytest.raises(SystemExit, match='2'):
        main()
    assert 'unrecognized arguments: --backend standalone' in capsys.readouterr().err
