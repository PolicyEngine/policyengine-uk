import base64, json, os, shutil, subprocess, sys, zlib
from pathlib import Path
import numpy as np, pytest
HERE = Path(__file__).parent; ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))

def run(root, out, flag):
    r = subprocess.run([sys.executable, str(HERE / "zz_q1_worker.py"), str(out), flag], cwd=root, env={**os.environ, "PYTHONPATH": str(root)}, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-3000:]
    d = json.load(open(out)); assert d.pop("where").startswith(str(root)); return d

def pack(o):
    s = base64.b85encode(zlib.compress(json.dumps(o, separators=(",", ":")).encode(), 9)).decode()
    return "\n".join("#" + s[i:i + 380] for i in range(0, len(s), 380))

def test_join(tmp_path):
    joined = "estimate_beside_a_report" in (ROOT / "policyengine_uk/variables/gov/dwp/housing_benefit/applicable_income/_net_earnings.py").read_text()
    here = run(ROOT, tmp_path / "a.json", "1"); lines = []
    if joined:
        t = tmp_path / "main"; shutil.copytree(ROOT / "policyengine_uk", t / "policyengine_uk", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        for p, c in json.load(open(HERE / "zz_q1_overlay.json")).items():
            (t / p).unlink() if c is None else (t / p).write_text(c)
        m = run(t, tmp_path / "b.json", "0")
        for k, v in m.items():
            j = here[k + "|0"] if k.startswith("2015") else here[k]
            lines.append(f"main v join without the new amount {k}: homes that differ {sum(any(abs(v[q][i]-j[q][i]) > .005 for q in v) for i in range(len(v['income_tax'])))} of {len(v['income_tax'])}")
    eff = {}
    for s in "123":
        a, b = here[f"2015|{s}"], here[f"2015|{s}|0"]
        eff[s] = {q: {i: round(x - z, 2) for i, (x, z) in enumerate(zip(a[q], b[q])) if abs(x - z) > .005} for q in a}
    pytest.fail(f"JOINED={joined}\n" + "\n".join(lines) + "\n" + pack(eff))

def test_hand():
    """A tenant of 81 with pay, a payroll report and a pension: my own sums for 2015-16."""
    from policyengine_uk import Simulation
    def A(i): return max(10600, 10660 - .5 * max(0, i - 27700))
    def T(i): x = max(0, i - A(i)); return .2 * x + .2 * max(0, x - 31785)
    homes = [(pay, pen, rep, c) for pay in (5000, 10630, 14000, 20000, 27760, 40000) for pen in (0, 3000, 10630, 13760, 27750) for rep in (0, 12, 680, 1868, 5000) for c in ("ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND") if pay + pen >= 13000]
    sit = {"people": {}, "benunits": {}, "households": {}}
    for i, (pay, pen, rep, c) in enumerate(homes):
        sit["people"][f"p{i}"] = {"age": {2015: 81}, "employment_income": {2015: pay}, "private_pension_income": {2015: pen}, "employment_income_tax_paid": {2015: rep}, "weekly_hours": {2015: 10}}
        sit["benunits"][f"b{i}"] = {"members": [f"p{i}"], "would_claim_pc": {2015: False}}
        sit["households"][f"h{i}"] = {"members": [f"p{i}"], "country": {2015: c}}
    got = Simulation(situation=sit).calculate("housing_benefit_applicable_income", 2015); bad = []; n = 0
    for (pay, pen, rep, c), g in zip(homes, got):
        if c == "NORTHERN_IRELAND": d = T(pay + pen)
        else:
            hi = T(pay + pen) - T(pay); lo = min(hi, T(pen)); d = min(rep, pay) + max(lo, min(hi, T(pay + pen) - rep))
        want = pay + pen - d - 260
        n += 1
        if abs(want - g) > .02: bad.append((pay, pen, rep, c, round(want, 2), round(float(g), 2), round(float(g) - want, 2)))
    pytest.fail(f"HAND {n} homes, {len(bad)} differ\n" + "\n".join(map(str, bad[:40])))

def test_edge():
    """A reform puts the basic rate limit inside the s. 37 taper: 27,740 less 10,640 is 17,100."""
    from policyengine_uk import Simulation
    out = []
    for x in (27739.98, 27739.99, 27740, 27740.01, 27740.02, 27740.03, 27739.37):
        sit = {"people": {"a": {"age": {2015: 81}, "private_pension_income": {2015: x}, "would_claim_marriage_allowance": {2015: True}}, "b": {"age": {2015: 81}, "private_pension_income": {2015: 1000}, "would_claim_marriage_allowance": {2015: True}}},
               "benunits": {"u": {"members": ["a", "b"], "is_married": {2015: True}}}, "households": {"h": {"members": ["a", "b"], "country": {2015: "ENGLAND"}}}}
        s = Simulation(situation=sit, reform={"gov.hmrc.income_tax.rates.uk[1].threshold": {"2015": 17100}})
        out.append((x, s.calculate("personal_allowance", 2015).tolist(), s.calculate("makes_marriage_allowance_election", 2015).tolist(), s.calculate("income_tax", 2015).round(2).tolist()))
    pytest.fail("EDGE\n" + "\n".join(map(str, out)))
