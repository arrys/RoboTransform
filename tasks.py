"""Development tasks for the current uv dependency groups and package layout."""
import shutil
import webbrowser
from pathlib import Path

from invoke import task

PROJECT_ROOT = Path(__file__).resolve().parent


@task(name="preview", aliases=("docs",))
def preview(c):
    """Build and open the maintained Sphinx documentation."""
    with c.cd(str(PROJECT_ROOT)):
        c.run("uv run --no-dev --group doc sphinx-build -b html docs docs/_build/html")
    webbrowser.open((PROJECT_ROOT / "docs/_build/html/index.html").as_uri())


@task
def clean(_c):
    """Remove build directories belonging to this checkout."""
    for relative in ("build", "dist", "docs/build", "docs/_build"):
        target = (PROJECT_ROOT / relative).resolve()
        if target != PROJECT_ROOT / relative or not target.is_relative_to(PROJECT_ROOT):
            raise ValueError(f"Build directory escapes the checkout: {relative}")
        if target.exists():
            shutil.rmtree(target)


@task
def minimum(c):
    """Check maintained Python sources without scanning reference checkouts."""
    with c.cd(str(PROJECT_ROOT)):
        c.run("uvx vermin --no-parse-comments src tasks.py docs/development/benchmark.py docs/conf.py")


@task
def test(c):
    """Install the declared development group and run the maintained tests."""
    with c.cd(str(PROJECT_ROOT)):
        c.run("uv run --group dev pytest tests")
