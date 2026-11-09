"""Checks for development-tool and package metadata drift."""

import runpy
import tomllib
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

import tasks
from docs.development.benchmark import benchmark_function
from tests.paths import ROOT


class Context:
    def __init__(self):
        self.commands = []

    def cd(self, _path):
        return nullcontext()

    def run(self, command):
        self.commands.append(command)


def test_development_tasks_use_declared_groups(monkeypatch):
    context = Context()
    browser = Mock()
    monkeypatch.setattr(tasks.webbrowser, 'open', browser)
    tasks.test.body(context)
    tasks.preview.body(context)
    assert context.commands == [
        'uv run --group dev pytest tests',
        'uv run --no-dev --group doc sphinx-build -b html docs docs/_build/html',
    ]
    browser.assert_called_once_with((ROOT / 'docs/_build/html/index.html').as_uri())


def test_clean_removes_only_build_directories(tmp_path, monkeypatch):
    monkeypatch.setattr(tasks, 'PROJECT_ROOT', tmp_path.resolve())
    for name in ('build', 'dist', 'docs/build', 'docs/_build'):
        directory = tmp_path / name
        directory.mkdir(parents=True)
        (directory / 'artifact').write_text('generated', encoding='utf-8')
    source = tmp_path / 'source.py'
    source.write_text('keep', encoding='utf-8')
    tasks.clean.body(None)
    assert source.read_text(encoding='utf-8') == 'keep'
    assert not (tmp_path / 'build').exists()
    assert not (tmp_path / 'docs/_build').exists()


def test_clean_rejects_redirected_paths(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    monkeypatch.setattr(tasks, 'PROJECT_ROOT', root)
    original = Path.resolve
    monkeypatch.setattr(Path, 'resolve', lambda path: root / 'source' if path == root / 'build' else original(path))
    remove = Mock()
    monkeypatch.setattr(tasks.shutil, 'rmtree', remove)
    with pytest.raises(ValueError, match='escapes'):
        tasks.clean.body(None)
    remove.assert_not_called()


def test_version_update_preserves_other_versions_and_line_endings(tmp_path):
    project = tmp_path / 'pyproject.toml'
    before = b'[project]\r\nname = "example"\r\nversion = "1.2.3" # keep\r\n[tool.other]\r\nversion = "1.2.3"\r\n'
    project.write_bytes(before)
    tasks._set_project_version(project, '1.2.3', '1.3.0')
    assert project.read_bytes() == before.replace(b'version = "1.2.3" # keep', b'version = "1.3.0" # keep')
    changed = project.read_bytes()
    with pytest.raises(ValueError, match='exactly one'):
        tasks._set_project_version(project, '1.2.3', '2.0.0')
    assert project.read_bytes() == changed


def test_docs_ci_and_lockfile_match_project_metadata():
    project = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']
    namespace = runpy.run_path(str(ROOT / 'docs/conf.py'))
    assert namespace['release'] == project['version']
    lock = tomllib.loads((ROOT / 'uv.lock').read_text(encoding='utf-8'))
    assert next(item['version'] for item in lock['package'] if item['name'] == project['name']) == project['version']
    assert lock['requires-python'] == project['requires-python']
    ci = yaml.safe_load((ROOT / '.gitlab-ci.yml').read_text(encoding='utf-8'))
    python = project['requires-python'].removeprefix('>=')
    for job in ci.values():
        if isinstance(job, dict) and isinstance(job.get('image'), str) and job['image'].startswith('ghcr.io/astral-sh/uv:'):
            assert f'python{python}-' in job['image']


def test_benchmark_accepts_one_sample_and_rejects_empty_runs():
    result = benchmark_function(lambda: None, number_of_runs=1)
    assert result['runs'] == 1
    assert result['sigma'] == 0
    assert result['outliers'] == []
    with pytest.raises(ValueError, match='positive'):
        benchmark_function(lambda: None, number_of_runs=0)
