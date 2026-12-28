import subprocess
from pathlib import Path

import pytest

CHAIN = "b49a44cd079000f66010beeeac4ea002acbd5a3c"
MAIN = "753f659b9751dbd38ac4424806da0ba2be62cc20"


def sh(*c, check=True):
    return subprocess.run(c, check=check, capture_output=True, text=True).stdout.strip()


def test_rules():
    who = ["-c", "user.name=t", "-c", "user.email=t@example.org"]
    lines = []
    registry = Path("rules/registry.toml")
    ours = registry.read_text()
    for base in (CHAIN, MAIN):
        sh("git", "fetch", "-q", "--depth", "1", "origin", base)
    for base, rows in ((CHAIN, True), (MAIN, True), (CHAIN, False)):
        registry.write_text(ours if rows else sh("git", "show", f"{CHAIN}:rules/registry.toml") + "\n")
        sh("git", "add", "-A")
        c = sh("git", *who, "commit-tree", sh("git", "write-tree"), "-p", base, "-m", "x")
        sh("git", "checkout", "-q", "--detach", "-f", c)
        for cmd in (["rules", "guard"], ["check-formulas"]):
            r = subprocess.run(["policyengine-core", *cmd, "--base-ref", base], capture_output=True, text=True)
            out = [x[:520] for x in (r.stdout + r.stderr).split("\n") if x.strip()]
            lines += [f"base {base[:8]} rows {rows} {cmd} EXIT {r.returncode}"] + out[-12:]
    registry.write_text(ours)
    print("RULES\n" + "\n".join(lines))
    pytest.fail("see the captured output", pytrace=False)
