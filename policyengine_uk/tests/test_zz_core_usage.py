import subprocess, tempfile, time
import pytest
V = "2c155bc7cd5d0719c2e84d206fb12b4ba633bc83"
P = {'3387': 'f59f46041765be10af9328147a5aa8d994fa3b38', '3382': '5b08ce6b82a50931c3207c8d17ddaffacce4c731', '2963': 'f8eb7954517afbe7e086d0fbc1d5455b4a2f5dba', '3927': 'd15e0bec0a5f2cf0bebbf38eb9afe8499b2dab1c', '3968': 'd69c26ba38097b7f28f0b64b92f31dc716856867'}


def run(*a, cwd=None, check=True):
    return subprocess.run(a, cwd=cwd, check=check, capture_output=True, text=True)


def retry(*a):
    for i in range(12):
        r = run(*a, check=False)
        if r.returncode == 0:
            return r
        time.sleep(5 + i)
    raise AssertionError(r.stderr[-400:])


@pytest.mark.parametrize("n", sorted(P))
def test_usage(n):
    retry("git", "fetch", "-q", "origin", V, P[n])
    for _ in range(12):
        if run("git", "rev-parse", "--is-shallow-repository").stdout.strip() == "false":
            break
        run("git", "fetch", "-q", "--unshallow", "--filter=blob:none", "origin", V, P[n], check=False)
        time.sleep(5)
    r = run("git", "merge-tree", "--write-tree", V, P[n], check=False)
    if r.returncode:
        pytest.fail(f"USAGE {n} CONFLICT", pytrace=False)
    who = ["-c", "user.name=t", "-c", "user.email=t@example.org"]
    c = run("git", *who, "commit-tree", r.stdout.split()[0], "-p", V, "-m", "x").stdout.strip()
    d = tempfile.mkdtemp() + "/w"
    retry("git", "worktree", "add", "-q", "--detach", d, c)
    bad = []
    for cmd in (["check-usage"], ["rules", "guard"], ["check-formulas"]):
        q = run("policyengine-core", *cmd, "--base-ref", V, cwd=d, check=False)
        if q.returncode:
            out = [x[:600] for x in (q.stdout + q.stderr).split("\n") if x.strip()]
            bad += [f"USAGE {n} {' '.join(cmd)} EXIT {q.returncode}"] + [f"USAGE {n} | {x}" for x in out[-400:]]
    if bad:
        pytest.fail("\n".join(bad), pytrace=False)
