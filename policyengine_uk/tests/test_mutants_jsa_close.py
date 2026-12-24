"""Throwaway: each fault in the source must fail a test."""
import pathlib, subprocess, sys, shutil, os
ROOT = pathlib.Path(__file__).parents[2]
EA, SIM = "policyengine_uk/data/economic_assumptions.py", "policyengine_uk/simulation.py"
M = [
 ("never own", EA, "            if people.any():", "            if False:"),
 ("earlier years only", EA, "            used = used | np.asarray(switches[year]).astype(bool)\n        if year in given:\n            people = used & ", "            on = np.asarray(switches[year]).astype(bool)\n        if year in given:\n            people = used & "),
 ("everyone counts", EA, "people = used & np", "people = True & np"),
 ("switch now, not ever", EA, "used = used | np.asarray(switches", "used = np.asarray(switches"),
 ("missing people count", EA, " & np.asarray(given[year], dtype=bool)", ""),
 ("own grows", EA, "grown.where(~kept, person[JSA_REPORT].astype(grown.dtype))", "grown"),
 ("everyone own", EA, "grown.where(~kept, person[JSA_REPORT].astype(grown.dtype))", "person[JSA_REPORT]"),
 ("mark copied by projection", EA, "SPLIT_INPUTS, {JSA_REPORT_KEPT}", "SPLIT_INPUTS, set()"),
 ("report years not aligned", EA, "read = kept | {JSA_REPORT} if switched else kept", "read = kept"),
 ("flat route ignores mark", EA, "if variable == JSA_REPORT and JSA_REPORT_KEPT in current_table:", "if False:"),
 ("mark forgotten on reset", EA, "person.get(JSA_REPORT_KEPT, np.ones(len(person), dtype=bool))", "np.ones(len(person), dtype=bool)"),
 ("beyond horizon dropped", SIM, "for period, own in own_reports.items():", "for period, own in ():"),
]
def test_mutants():
    lost = []
    for i, (name, file, a, b) in enumerate(M):
        tmp = pathlib.Path(f"/tmp/mut{i}"); shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(ROOT, tmp, ignore=shutil.ignore_patterns(".venv", ".git", "docs"), symlinks=True)
        s = (tmp / file).read_text()
        if s.count(a) != 1: lost.append((name, "no match", s.count(a))); continue
        (tmp / file).write_text(s.replace(a, b))
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "policyengine_uk/tests/test_year_specific_inputs_uprating.py", "-k", "own or award or core_file or reset"], cwd=tmp, env={**os.environ, "PYTHONPATH": str(tmp)}, capture_output=True, text=True)
        last = [l for l in r.stdout.splitlines() if l.startswith("FAILED") or "passed" in l]
        if r.returncode != 1: lost.append(name)
        print("MM", name, "KILLED" if r.returncode == 1 else f"SURVIVED {r.returncode}", (last or [r.stderr[-200:]])[0][:220])
        shutil.rmtree(tmp, ignore_errors=True)
    print("LOST", lost)
    assert not lost
