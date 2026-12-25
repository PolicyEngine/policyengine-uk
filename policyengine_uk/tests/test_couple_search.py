"""Throwaway: runs couple_search_tool.py four times at once and shows what it found."""

import subprocess
import sys

TOOL = "policyengine_uk.tests.couple_search_tool"
MODE = "inferred"


def test_search(tmp_path):
    runs = [
        subprocess.Popen(
            [sys.executable, "-W", "ignore", "-m", TOOL, MODE, str(i), str(tmp_path)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        for i in range(4)
    ]
    lines, full = [], []
    for i, run in enumerate(runs):
        text, _ = run.communicate()
        full += [x for x in text.split("\n") if x.startswith("@@")]
        kept = [x[y : y + 380] for x in text.split("\n") if x.startswith("@@") for y in range(0, len(x), 380)]
        if run.returncode:
            kept += [f"shard {i} failed"] + [x[:300] for x in text.split("\n")[-14:]]
        lines += [f"{i} {x}" for x in kept]
    raise AssertionError("\n" + "\n".join(lines))
