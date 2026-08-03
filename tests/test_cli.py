import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from robotransform.__main__ import main


def test_cli_writes_generated_python(monkeypatch):
    fixture = Path(__file__).resolve().parent / "data" / "artificial" / "01_minimal_package.rct"
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        output = Path(directory) / "generated"
        monkeypatch.setattr(sys, "argv", ["rt", str(fixture), "--python", "--output", str(output)])

        main()

        assert (output / "runtime.py").is_file()
        assert (output / "artificialminimal.py").is_file()


def test_cli_strict_imports_reports_missing_file(monkeypatch, capsys):
    fixture = Path(__file__).resolve().parent / "data" / "parser" / "functions.rct"
    monkeypatch.setattr(sys, "argv", ["rt", str(fixture), "--python", "--strict-imports"])

    with pytest.raises(SystemExit, match="2"):
        main()

    assert "The following RoboChart imports do not exist" in capsys.readouterr().err
