import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

V = "27a6b0f8ffd5ffb303eaf8357c525e35ccaa5865"
HERE = Path(__file__).parent


def test_draw(tmp_path):
    sys.path.insert(0, str(HERE))
    import zz_draw as z

    old = tmp_path / "old"
    old.mkdir()
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", V], check=True)
    subprocess.run(f"git archive {V} policyengine_uk pyproject.toml | tar -x -C {old}", shell=True, check=True)
    script = tmp_path / "zz_draw.py"
    script.write_text((HERE / "zz_draw.py").read_text())
    jobs = []
    for mode, tree in (("base", old), ("off", HERE.parents[1]), ("on", HERE.parents[1]), ("rep", old)):
        out = tmp_path / f"{mode}.json"
        jobs.append(subprocess.Popen([sys.executable, str(script), mode, str(out)], env={**os.environ, "PYTHONPATH": str(tree)}, cwd=tmp_path, stderr=subprocess.PIPE, text=True))
    for j in jobs:
        err = j.communicate()[1]
        assert j.returncode == 0, err[-1500:]
    base, off, on, rep = (json.load(open(tmp_path / f"{m}.json")) for m in ("base", "off", "on", "rep"))
    L = [f"base {base.pop('_file')[-36:]} on {on.pop('_file')[-36:]}"]
    off.pop("_file"), rep.pop("_file")
    hs = z.homes()
    L.append(f"{len(hs)} homes; switch off: {sum(off[n] != base[n] for n in base)} differ from base (exact)")
    plain = [n for n in base if hs[int(n)]["kind"] == "N"]
    L.append(f"switch on, no facts: {sum(on[n] != base[n] for n in plain)} of {len(plain)} differ (exact)")
    kin = [n for n in base if n not in plain]
    laws = {n: z.law(hs[int(n)]) for n in kin}
    parts = "esa_contrib universal_credit council_tax_reduction child_benefit working_tax_credit child_tax_credit housing_benefit income_support carers_allowance pension_credit winter_heating_payment".split()
    gap = {n: (on[n]["household_benefits"] - base[n]["household_benefits"]) - sum(on[n][v] - base[n][v] for v in parts) for n in kin}
    odd = [n for n in kin if abs(gap[n]) > 0.02]
    L.append(f"change in all benefits less the sum of the parts: {len(odd)} of {len(kin)} differ: " + ", ".join(f"{n}{hs[int(n)]['kind']}{hs[int(n)]['year']} {gap[n]:.2f}" for n in odd[:14]))
    gap = {n: (on[n]["household_net_income"] - base[n]["household_net_income"]) - (on[n]["household_benefits"] - base[n]["household_benefits"]) + (on[n]["household_tax"] - base[n]["household_tax"]) for n in kin}
    L.append(f"change in net income less benefits plus tax: {sum(abs(x) > 0.02 for x in gap.values())} differ")
    for name, wanted in (("Scottish work-related", lambda h: h["nation"] == "SCOTLAND" and any(a.get("_weeks", (0, 0))[1] for a in h["adults"])), ("13 weeks first, or assessment all year", lambda h: any(a.get("_weeks", (0, 0, 0))[2] for a in h["adults"]))):
        L.append(name + ": " + ", ".join(n for n in kin if hs[int(n)]["kind"] in "ABCD" and wanted(hs[int(n)]))[:330])
    show = []
    for v in z.OUT:
        for k in "ABCDEFG":
            ns = [n for n in kin if hs[int(n)]["kind"] == k]
            m = [n for n in ns if abs(on[n][v] - base[n][v]) > 0.01]
            has = [n for n in ns if v in laws[n]]
            if not m and not has:
                continue
            e1 = {n: abs(base[n][v] - laws[n][v]) for n in has}
            e2 = {n: abs(on[n][v] - laws[n][v]) for n in has}
            near = sum(e2[n] < e1[n] - 0.02 for n in has)
            far = [n for n in has if e2[n] > e1[n] + 0.02]
            eq = sum(e2[n] <= 0.06 for n in has)
            d = [on[n][v] - base[n][v] for n in m] + [0]
            L.append(f"{k} {v}: {len(m)}/{len(ns)} move {min(d):.2f}..{max(d):.2f}" + (f"; law: {near} nearer {len(far)} further {eq}/{len(has)} equal; base equal {sum(e1[n] <= 0.06 for n in has)}; max gain {max([e1[n]-e2[n] for n in has]+[0]):.2f} max loss {max([e2[n]-e1[n] for n in has]+[0]):.2f}" if has else ""))
            show += [("FAR", v, n, e2[n] - e1[n]) for n in far]
            if v in ("council_tax_reduction", "universal_credit", "income_tax", "esa_contrib", "student_loan_repayment", "child_benefit"):
                show += [("OFF", v, n, e2[n]) for n in has if e2[n] > 0.06 and n not in far]
    show.sort(key=lambda x: (x[0] != "FAR", x[1], -x[3]))
    L.append(f"{len(show)} listed")
    for t, v, n, e in show[: 82 - len(L)]:
        h = hs[int(n)]
        who = " | ".join(f"{a['age']}{'D' if a.get('is_disabled_for_benefits') else ''}{'P' if 'pip_dl_category' in a else ''}{'*' if a.get('is_council_tax_reduction_applicant') else ''} {a.get('_weeks','')} pen{a.get('_pension','')} pay{a.get('employment_income',0)}" for a in h["adults"] + h["kids"])
        L.append(f"{t} {v[:14]} {n}{h['kind']} {h['year']} {h.get('area', h['nation'])[:8]} r{h['rent']} b{base[n][v]:.2f} on{on[n][v]:.2f} law{laws[n][v]:.2f} rep{rep[n][v]:.2f} amt{on[n]['council_tax_reduction_working_age_applicable_amount']:.0f}/{laws[n].get('_amount', 0):.0f} {who}")
    pytest.fail("\n".join(L), pytrace=False)
