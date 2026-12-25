"""Throwaway table for a review: this commit against main. Not for merging."""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

MAIN = "df7b86a87aa5a6c5848e5464753f21a9076cd83e"
ROOT = Path(__file__).resolve().parents[2]


def results(tmp):
    base = tmp / "main"
    if subprocess.run(["git", "cat-file", "-e", MAIN], cwd=ROOT).returncode:
        subprocess.run(["git", "fetch", "--quiet", "--depth", "1", "https://github.com/PolicyEngine/policyengine-uk.git", MAIN], cwd=ROOT, check=True)
    subprocess.run(["git", "worktree", "add", "--quiet", "--detach", str(base), MAIN], cwd=ROOT, check=True)
    worker = tmp / "worker.py"
    worker.write_text((ROOT / "policyengine_uk/tests/zz_q1_worker.py").read_text())
    jobs = []
    for name, tree in (("head", ROOT), ("main", base)):
        env = dict(os.environ, PYTHONPATH=str(tree))
        where = subprocess.run([sys.executable, "-c", "import policyengine_uk;print(policyengine_uk.__file__)"], cwd=tree, env=env, capture_output=True, text=True).stdout.strip()
        assert where.startswith(str(tree)), where
        jobs.append((name, subprocess.Popen([sys.executable, str(worker), str(tmp / name)], cwd=tree, env=env, stderr=subprocess.PIPE, text=True)))
    for name, job in jobs:
        err = job.communicate()[1]
        assert job.returncode == 0, name + err[-1500:]
    return [np.load(tmp / f"{n}.npz") for n in ("head", "main")] + [json.load(open(tmp / "head.json"))]



EXPECTED = {"housing_benefit_applicable_income", "housing_benefit_applicable_income_disregard", "housing_benefit_net_earnings", "housing_benefit_pre_benefit_cap", "housing_benefit",
            "council_tax_reduction_applicable_income", "council_tax_reduction_net_earnings", "council_tax_reduction_tax_deduction", "council_tax_benefit"}


def test_table(tmp_path):
    head, main, notes = results(tmp_path)
    L = []
    dev = "council_tax_reduction_devolved_working_age"
    for key, (names, texts) in notes.items():
        counted, taxed = [x == "1" for x in key.split("|")[1:]]
        vs = [k.split("|", 3)[3] for k in head.files if k.startswith(key + "|")]
        with_ = np.array(["w1" in n for n in names])
        twin = np.array([names.index(n.replace("w1", "w0")) for n in names])
        d1 = head[f"{key}|{dev}"] > 0
        out = []
        for v in vs:
            m = abs(head[f"{key}|{v}"] - main[f"{key}|{v}"]) > 0.005
            if (m & ~with_).any():
                out.append(f"NOBI {v}")
            if v not in EXPECTED and m.any():
                out.append(f"{v} all {m.sum()} devolved {(m & d1).sum()}")
            if v == "council_tax_benefit":
                out.append(f"ctb moved devolved {(m & d1).sum()} other {(m & ~d1).sum()}")
        if not counted:
            v = "council_tax_benefit"
            for nm, d in (("head", head), ("main", main)):
                x = d[f"{key}|{v}"] - d[f"{key}|{v}"][twin]
                out.append(f"{nm} ctb differs from twin: devolved {(abs(x[d1]) > 0.02).sum()}/{(d1 & with_).sum()} other {(abs(x[~d1]) > 0.02).sum()}/{(~d1 & with_).sum()}")
                h = "housing_benefit_pre_benefit_cap"
                x = d[f"{key}|{h}"] - d[f"{key}|{h}"][twin]
                out.append(f"hb {(abs(x) > 0.02).sum()} of which guarantee-credit {((abs(x) > 0.02) & (d[f'{key}|pension_credit'] != d[f'{key}|pension_credit'][twin])).sum()}")
        L.append(f"## {key}: " + "; ".join(out))
    pytest.fail("\n".join(x[:395] for x in L))


SW = "gov.contrib.ubi_center.basic_income.interactions."
SHOW = {"hb": "housing_benefit_applicable_income", "hbdis": "housing_benefit_applicable_income_disregard", "hbnet": "housing_benefit_net_earnings", "ctr": "council_tax_reduction_applicable_income",
        "ctrtax": "council_tax_reduction_tax_deduction", "ctrnet": "council_tax_reduction_net_earnings", "wadis": "council_tax_reduction_working_age_earnings_disregard", "wainc": "council_tax_reduction_working_age_applicable_income", "pc": "pension_credit"}


def one(year, council, region, people, bi, counted, taxed, reform_flat=None):
    from policyengine_uk import Simulation
    y = str(year)
    span = "2015-01-01.2031-12-31"
    P = {f"p{i}": {**{k: {y: v} for k, v in p.items()}, "state_pension": {y: 0}} for i, p in enumerate(people)}
    if bi is not None:
        for i, b in enumerate(bi):
            P[f"p{i}"]["basic_income"] = {y: b}
    r = {SW + "include_in_means_tests": {span: counted}, SW + "include_in_taxable_income": {span: taxed}}
    if reform_flat:
        r["gov.contrib.ubi_center.basic_income.amount.flat"] = {span: reform_flat}
    s = Simulation(situation=dict(people=P, benunits={"b": {"members": list(P), "would_claim_uc": {y: False}, "would_claim_pc": {y: False}, "housing_benefit_eligible": {y: True}, "would_claim_housing_benefit": {y: True}, "housing_benefit_eligible_rent": {y: 13000}}},
        households={"h": {"members": list(P), "region": {y: region}, "local_authority": {y: council}}}), reform=r)
    a = {k: float(s.calculate(v, year)[0]) for k, v in SHOW.items()}
    a["tax"] = float(s.calculate("income_tax_before_winter_fuel_payment_charge", year).sum())
    a["bi"] = float(s.calculate("basic_income", year).sum())
    return a


def test_cases():
    L = []
    cases = {
        "Newham 41 w17570 se8000 pp5000 prop40000": (2019, "NEWHAM", "LONDON", [dict(age=41, employment_income=17570, self_employment_income=8000, private_pension_income=5000, property_income=40000)], [20000]),
        "same at 70": (2019, "NEWHAM", "LONDON", [dict(age=70, employment_income=17570, self_employment_income=8000, private_pension_income=5000, property_income=40000)], [20000]),
        "Merton 49 w520 pp13570 prop40000": (2019, "MERTON", "LONDON", [dict(age=49, employment_income=520, private_pension_income=13570, property_income=40000)], [20000]),
        "Merton 49 w520 pp13570": (2026, "MERTON", "LONDON", [dict(age=49, employment_income=520, private_pension_income=13570)], [20000]),
        "Manchester 49 w520 pp13570": (2026, "MANCHESTER", "NORTH_WEST", [dict(age=49, employment_income=520, private_pension_income=13570)], [20000]),
        "Cardiff 38 pp5000 w5200": (2026, "CARDIFF", "WALES", [dict(age=38, employment_income=5200, private_pension_income=5000)], [14000]),
        "Glasgow 38 pp5000 w5200": (2026, "GLASGOW_CITY", "SCOTLAND", [dict(age=38, employment_income=5200, private_pension_income=5000)], [14000]),
        "Belfast 40 w17570": (2026, "BELFAST", "NORTHERN_IRELAND", [dict(age=40, employment_income=17570)], [5200]),
        "couple 60 one earns 17570": (2026, "MERTON", "LONDON", [dict(age=60, employment_income=17570), dict(age=59)], [5200, 5200]),
        "PAYE report 800, w17570": (2026, "MERTON", "LONDON", [dict(age=60, employment_income=17570, employment_income_tax_paid=800)], [5200]),
    }
    for name, (year, council, region, people, bi) in cases.items():
        for counted, taxed in ((True, True), (False, True)):
            b = one(year, council, region, people, [0] * len(people), counted, taxed)
            a = one(year, council, region, people, bi, counted, taxed)
            L.append(f"{name} {year} counted{int(counted)}: " + " ".join(f"{k} {b[k]:.2f}>{a[k]:.2f}" for k in a if abs(a[k] - b[k]) > 0.004))
    for counted in (True, False):
        for people in ([dict(age=60, employment_income=17570)], [dict(age=70, private_pension_income=13570), dict(age=69)], [dict(age=40, employment_income=5200), dict(age=5)]):
            f = one(2027, "MERTON", "LONDON", people, None, counted, True, 100)
            g = one(2027, "MERTON", "LONDON", people, [f["bi"] / len(people)] * len(people), counted, True)
            L.append(f"flat reform 2027 counted{int(counted)} bi {f['bi']:.0f}: largest gap to the same amount supplied {max(abs(f[k] - g[k]) for k in f):.3f} hb {f['hb']:.2f}")
    pytest.fail("\n".join(x[:395] for x in L))
