# RoboTransform

RoboTransform turns a robot design into Python code. You describe what the robot
should do in a RoboChart model. RoboTransform makes a plan of the robot's parts
and how they connect, then uses that plan to write Python code.

[Start with the guide](docs/guides/quickstart.rst) to turn a small robot model
into code. The [documentation](docs/index.rst) explains what the tool can do
and where it needs your help.

To build the website locally, use Python 3.14 or newer and uv 0.13.7 or newer.
Run this from the repository root:

```console
uv run --locked --no-dev --group doc sphinx-build -b html -W --keep-going docs public
```

Open `public/index.html` to read it. GitLab publishes the website from the
default branch. Find the address under **Deploy → Pages** in GitLab.