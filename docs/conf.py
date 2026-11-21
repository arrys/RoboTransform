"""Sphinx configuration shared by local builds and GitLab CI."""
import os
import sys
import tomllib
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

project = "RoboTransform"
author = "Arkadiusz Ryś"
copyright = f"{datetime.now().year}, {author}"
release = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]

extensions = ["notfound.extension", "sphinx_rtd_theme"]
source_suffix = {".rst": "restructuredtext"}
source_encoding = "utf-8"
root_doc = "index"
exclude_patterns = ["_build", "build", "archive/**", "ignore/**", "paper/**", "rpio/**", "dti/**"]

html_theme = "sphinx_rtd_theme"
html_theme_options = {"logo_only": False, "collapse_navigation": False}
html_title = project
html_logo = "_static/images/docs-logo.svg"
html_favicon = html_logo
html_static_path = ["_static"]
html_extra_path = ["robots.txt"]
html_css_files = ["css/custom.css"]
html_baseurl = os.environ.get("CI_PAGES_URL", "")

notfound_urls_prefix = urlsplit(html_baseurl or "/").path.rstrip("/") + "/"
notfound_context = {
    "title": "Page not found",
    "body": (
        "<h1>Page not found</h1>"
        "<p>This page may have moved. "
        f'<a href="{notfound_urls_prefix}index.html">Return to the documentation</a> '
        "or use the search box.</p>"
    ),
}
