"""Shared isolated-process assertions for generated application modules."""
import subprocess
import sys

import pytest


@pytest.fixture
def run_python(tmp_path):
    def run(source):
        bootstrap = f"import sys; sys.path.insert(0, {str(tmp_path)!r})\n"
        result = subprocess.run([sys.executable, '-I', '-c', bootstrap + source],
                                capture_output=True, text=True, cwd=tmp_path)
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout
    return run
