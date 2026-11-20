# Historical actions comparison harness

This bundle records 21 cases from the old standalone Python backend. It
includes compiled and plain Python versions of the same actions, with cases
for assignments, events, operations, and simulated timing. The old exporter
was removed when the project moved to rpclpy.

To replay the saved bundle from the repository root with Python 3.14 or
newer, run:

```console
python -I tests/evidence/statements/actions/run_cases.py
```

Add `--plain-only` to replay just the plain Python versions. These scripts
execute the Python stored in the historical bundle. Use the [statement
tests](../../../statements/) to check the current generator.
