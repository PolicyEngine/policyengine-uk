"""Throwaway: how long one unchanged test file takes, test by test."""

import re
import subprocess
import sys
import time

import pytest


def test_times():
    start = time.time()
    command = [sys.executable, "-m", "pytest", "-n", "4", "--dist", "worksteal", "-v", "--durations=0",
               "policyengine_uk/tests/test_lha_bedroom_young_people_properties.py"]
    try:
        text = subprocess.run(command, capture_output=True, text=True, timeout=1080).stdout
    except subprocess.TimeoutExpired as error:
        text = "TIMEOUT\n" + (error.stdout or b"").decode()
    lines = [l for l in text.split("\n") if re.search(r"PASSED|FAILED|ERROR|TIMEOUT| call |^E  | in \d", l)]
    pytest.fail(f"{time.time() - start:.0f} s\n" + "\n".join(l.replace("policyengine_uk/tests/test_lha_bedroom_young_people_properties.py", "")[:200] for l in lines[:60]), pytrace=False)
