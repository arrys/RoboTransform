# RoboTransform

RoboTransform translates **RoboChart → AADL → Python rpclpy nodes**.
Generated applications use rpclpy events and knowledge storage with Redis.

## Quick start

Requires Python 3.14+ and uv 0.13.7+.

```console
uv sync --locked --no-dev
uv run --no-dev rt to-aadl models/Example.rct --output generated/aadl
uv run --no-dev rt to-python generated/aadl/model.aadl.json --output generated/python
```

Install the generated `requirements.txt`, configure Redis in `config.json`,
and run the generated `main.py`.

## Documentation

The [documentation](docs/index.rst) covers usage, the Python API, rpclpy
integration, supported behavior, and verification reports.

Build it locally with the same command used by GitLab CI:

```console
uv run --locked --no-dev --group doc sphinx-build -b html -W --keep-going docs public
```

Open `public/index.html`. GitLab CI builds the documentation for branches,
merge requests, and tags; the default branch publishes it to GitLab Pages.
The site URL is available under **Deploy → Pages** in the GitLab project.

For development setup and tests, see [Development](docs/development/setup.rst).
