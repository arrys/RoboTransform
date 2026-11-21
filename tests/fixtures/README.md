# Active input fixtures

`models/` contains RoboChart inputs grouped into parser examples, artificial
feature examples, and the navigation, screw, and TurtleBot projects. Related
``.rct`` files stay together so sibling imports work. Navigation's original
RoboTool resources and generated CSP/C++ references are under
`tests/evidence/models/navigation/`.

`statements/upstream.csv` contains the inputs replayed by
`tests/statements/test_upstream.py`.

Recorded observations and oracle results live in `tests/evidence/`. Use
`tests.paths` to locate inputs instead of deriving paths from a test module.
