"""Development tasks for the current uv dependency groups and package layout."""
import re
import shutil
import tomllib
import webbrowser
from pathlib import Path

from invoke import task

PROJECT_ROOT = Path(__file__).resolve().parent
MAIN_BRANCH = "main"
DEV_BRANCH = "dev"


def _set_project_version(path, old_version, new_version):
    """Update only project.version, preserving unrelated fields and line endings."""
    source = path.read_bytes().decode("utf-8")
    start = source.index("[project]")
    next_section = re.search(r"(?m)^\[", source[start + len("[project]"):])
    end = start + len("[project]") + next_section.start() if next_section else len(source)
    section = source[start:end]
    pattern = rf'(?m)^([ \t]*version[ \t]*=[ \t]*)(["\']){re.escape(old_version)}\2([ \t]*(?:#[^\r\n]*)?)(\r?)$'
    section, count = re.subn(pattern, lambda match: f'{match[1]}{match[2]}{new_version}{match[2]}{match[3]}{match[4]}', section)
    if count != 1:
        raise ValueError("Expected exactly one matching project.version declaration.")
    path.write_bytes((source[:start] + section + source[end:]).encode("utf-8"))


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


@task
def release(c, version):
    """Prepare a version bump and execute the release Git workflow."""
    if version not in {"minor", "major", "patch"}:
        raise ValueError("Version must be minor, major, or patch.")
    project = PROJECT_ROOT / "pyproject.toml"
    old_version = tomllib.loads(project.read_text(encoding="utf-8"))["project"]["version"]
    major, minor, patch = map(int, old_version.split("."))
    if version == "major":
        major, minor, patch = major + 1, 0, 0
    elif version == "minor":
        minor, patch = minor + 1, 0
    else:
        patch += 1
    new_version = f"{major}.{minor}.{patch}"
    branch = f"release-{new_version}"
    with c.cd(str(PROJECT_ROOT)):
        c.run(f"git checkout {DEV_BRANCH}")
        c.run(f"git checkout -b {branch} {DEV_BRANCH}")
        _set_project_version(project, old_version, new_version)
        print(f"Update HISTORY.rst for version {new_version} and run 'uv lock --upgrade'.")
        input("Press enter when ready.")
        c.run("git add -u")
        c.run(f'git commit -m "Update changelog version {new_version}"')
        c.run(f"git push --set-upstream origin {branch}")
        c.run(f"git checkout {MAIN_BRANCH}")
        c.run("git pull")
        c.run(f"git merge --no-ff {branch}")
        c.run(f'git tag -a {new_version} -m "Release {new_version}"')
        c.run("git push")
        c.run(f"git checkout {DEV_BRANCH}")
        c.run(f"git merge --no-ff {branch}")
        c.run("git push")
        c.run(f"git branch -d {branch}")
        c.run("git push origin --tags")
