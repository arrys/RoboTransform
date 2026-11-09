Development
===========

Use Python 3.14 or newer and uv 0.13.7 or newer. Install the project and its
declared development group::

    uv sync --locked --group dev

Run the maintained test suite::

    uv run --locked --group dev pytest tests

Build the documentation using the documentation dependency group::

    uv run --locked --no-dev --group doc sphinx-build -b html ./docs public

The generator itself needs the RoboChart frontend dependencies. Generated node
applications use rpclpy and Redis; install their emitted ``requirements.txt``
before launching ``main.py``.
