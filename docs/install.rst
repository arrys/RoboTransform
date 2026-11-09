Development
===========

Use Python 3.14 or newer and uv 0.13.7 or newer. Install the project and its
declared development group::

    uv sync --locked --group dev

Run the maintained test suite::

    uv run --locked --group dev pytest tests

Check expression parser coverage, including the grammar audit::

    uv run --locked --group dev coverage run --rcfile=tests/expressions/coverage.ini -m pytest tests/expressions
    uv run --locked --group dev coverage report --rcfile=tests/expressions/coverage.ini

Build the documentation using the documentation dependency group::

    uv run --locked --no-dev --group doc sphinx-build -b html -W --keep-going docs public

The generator itself needs the RoboChart frontend dependencies. Generated node
applications use rpclpy and Redis; install their emitted ``requirements.txt``
before launching ``main.py``.

Open ``public/index.html`` to browse the generated site. Sphinx includes both
reStructuredText and Markdown pages from ``docs/``.

GitLab CI runs ``build-docs`` automatically for branches, merge requests, and
tags. The HTML output is available as the job's ``public`` artifact. The
``pages`` job publishes that artifact on the default branch; find its URL under
Deploy -> Pages in GitLab.
