"""Run the full suite and report any skips as failures."""
import sys

import pytest


class FailOnSkips:
    skipped = 0

    def pytest_runtest_logreport(self, report):
        self.skipped += report.skipped

    def pytest_collectreport(self, report):
        self.skipped += report.skipped

    def pytest_sessionfinish(self, session, exitstatus):
        if self.skipped and exitstatus == pytest.ExitCode.OK:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED

    def pytest_terminal_summary(self, terminalreporter):
        terminalreporter.write_line(f"Skip check: {self.skipped} skipped reports (zero required)")


if __name__ == "__main__":
    raise SystemExit(pytest.main(
        ["tests", "-m", "long or not long", "-q", "-rs", *sys.argv[1:]], plugins=[FailOnSkips()],
    ))
