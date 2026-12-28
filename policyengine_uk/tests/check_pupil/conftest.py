"""Prints the results that the tests in this folder wrote."""

import glob
import os

OUT = "/tmp/check_pupil"
os.makedirs(OUT, exist_ok=True)


def pytest_terminal_summary(terminalreporter):
    for name in sorted(glob.glob(f"{OUT}/*.txt")):
        terminalreporter.write_line(open(name).read().rstrip())
