import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from robotransform.__main__ import main


def test_cli_writes_generated_python(monkeypatch):
    fixture = Path(__file__).resolve().parent / "data" / "artificial" / "04_state_machine_basics.rct"
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        output = Path(directory) / "generated"
        aadl = Path(directory) / "aadl"
        monkeypatch.setattr(sys, "argv", ["rt", "to-aadl", str(fixture), "--output", str(aadl)])
        main()
        monkeypatch.setattr(sys, "argv", ["rt", "to-python", str(aadl / "model.aadl.json"), "--output", str(output)])

        main()

        assert (output / "config.json").is_file()
        assert (output / "main.py").is_file()
        assert (output / "nodes").is_dir()


def test_cli_emits_native_rpclpy_application(monkeypatch, tmp_path):
    fixture = Path(__file__).resolve().parent / "data" / "artificial" / "04_state_machine_basics.rct"
    aadl = tmp_path / "aadl"
    output = tmp_path / "python"
    monkeypatch.setattr(sys, "argv", ["rt", "to-aadl", str(fixture), "--output", str(aadl)])
    main()
    monkeypatch.setattr(sys, "argv", ["rt", "to-python", str(aadl / "model.aadl.json"),
                                     "--output", str(output)])
    main()
    assert (output / "rpio_knowledge.py").is_file()
    assert (output / "config.json").is_file()
    assert (output / "main.py").is_file()
    assert not (output / "runtime").exists()


def test_cli_strict_imports_reports_missing_file(monkeypatch, capsys):
    fixture = Path(__file__).resolve().parent / "data" / "parser" / "functions.rct"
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
