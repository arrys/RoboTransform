Development setup
=================

Use Python 3.14 or newer and uv 0.13.7 or newer. Run these commands from the repository
root.

Install the tools
-----------------

.. code-block:: console

   uv sync --locked --group dev

This installs the generator, test tools, and documentation dependencies from
``uv.lock``. Generated applications have their own requirements and need rpclpy and
Redis.

Run the tests
-------------

.. code-block:: console

   uv run --locked --group dev pytest tests

The default run leaves out tests marked ``long`` and skips the live rpclpy
checks unless you configure the client. See the :download:`test guide
<../../tests/README.md>` for the full command and Redis setup.

The tests are grouped into RoboChart, expressions, statements, codegen, and project
checks. Run a group by giving its directory to pytest:

.. code-block:: console

   uv run --locked --group dev pytest tests/robochart
   uv run --locked --group dev pytest tests/codegen

Check expression parser coverage with:

.. code-block:: console

   uv run --locked --group dev coverage run --rcfile=tests/expressions/coverage.ini -m pytest tests/expressions
   uv run --locked --group dev coverage report --rcfile=tests/expressions/coverage.ini

Build the documentation
-----------------------

.. code-block:: console

   uv run --locked --no-dev --group doc sphinx-build -b html -W --keep-going docs public

Open ``public/index.html``. Warnings fail the build, so broken references and invalid
markup are visible before publication. See :doc:`/development/writing` for the shared
writing and formatting rules.

GitLab CI
---------

``build-docs`` runs for branches, merge requests, and tags. It uses the same locked uv
environment and Sphinx command. Download its ``public`` artifact to inspect the HTML.

On the default branch, ``deploy-docs`` publishes that artifact to GitLab Pages. Find the site
URL under Deploy -> Pages in GitLab.

Project tasks are tracked in
`GitLab issues <https://git.rys.app/phd/robosapiens/robotransform/-/issues>`_.
