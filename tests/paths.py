"""Stable paths for tests, fixtures, and recorded verification evidence."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / 'tests'
FIXTURES = TESTS / 'fixtures'
MODELS = FIXTURES / 'models'
EVIDENCE = TESTS / 'evidence'
