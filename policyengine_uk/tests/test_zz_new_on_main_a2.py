"""Throwaway reading aid: how many of the change's own cases fail here."""

import re
import subprocess
import sys
from collections import Counter

import pytest


def test_count():
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-rA", "-n", "4", "policyengine_uk/tests/test_property_purchase_taxed_once.py"],
        capture_output=True, text=True,
    )  # fmt: skip
    seen = Counter()
    for line in r.stdout.splitlines():
        m = re.match(r"(PASSED|FAILED|ERROR) \S+::(\w+)", line)
        if m:
            seen[(m[2], m[1])] += 1
    lines = [f"ZN {k[0]} {k[1]} {v}" for k, v in sorted(seen.items())]
    pytest.fail("\n" + "\n".join(lines + ["ZN " + r.stdout.strip().splitlines()[-1]]), pytrace=False)
