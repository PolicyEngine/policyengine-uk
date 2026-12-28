"""Prints the results for the made-up homes of zz_own.py, so it always fails."""

import base64
import lzma
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from zz_own import home, year_of
from policyengine_uk import Simulation
from policyengine_uk.system import system

HOMES, PARTS = 480, 8
NEW = "carer_additional_person_payment" in system.variables
MINE = ("carer_additional_people_count", "carer_additional_person_weeks")


def run(n):
    year = year_of(n)
    csp = system.parameters(max(year, 2025)).gov.social_security_scotland.carer_support_payment
    rate, limit = round(float(csp.rate), 2), round(float(csp.earnings_limit), 2)
    h = home(n, year, rate, limit)
    P, B, carers = {}, {}, []
    paid_entered = "paid" in h["enter"]
    award_entered = h["enter"].startswith("award")
    for f, fam in enumerate(h["families"]):
        ids = []
        for c, (me, facts, weeks, paid, known) in enumerate(fam["carers"]):
            pid = f"c{f}{c}"
            me = {k: v for k, v in me.items() if NEW or k not in MINE}
            if paid_entered:
                me["carer_support_payment"] = paid
            if award_entered:
                me.setdefault("carer_support_payment_pre_overlap", 0)
            me["would_claim_carers_allowance"] = True
            P[pid] = me
            ids.append(pid)
            carers.append(pid)
        if fam["partner"]:
            P[f"q{f}"] = {"age": 44}
            ids.append(f"q{f}")
        for k in range(fam["children"]):
            P[f"k{f}{k}"] = {"age": 4 + 5 * k}
            ids.append(f"k{f}{k}")
        B[f"b{f}"] = {"members": ids, "would_claim_uc": {year: fam["uc"]}, "partners_care_for_same_severely_disabled_person": {year: False}}
    for name, me in P.items():
        P[name] = {k: {year: v} for k, v in me.items()}
    H = {"h": {"members": list(P), "country": {year: h["nation"]}, "local_authority": {year: h["town"]}, "rent": {year: h["rent"]},
               "council_tax": {year: h["council_tax"]}, "savings": {year: 0}}}
    sim = Simulation(situation={"people": P, "benunits": B, "households": H})
    names = list(P)
    mine = sim.calculate("carer_additional_person_payment", year) if NEW else [0] * len(names)
    csp = sim.calculate("carer_support_payment", year)
    who = ";".join(f"{float(mine[names.index(c)]):.2f}/{float(csp[names.index(c)]):.2f}" for c in carers)
    def total(name):
        return float(sim.calculate(name, year, map_to="household")[0])

    rest = ("scottish_carer_supplement", "universal_credit", "council_tax_benefit", "income_tax", "pension_credit", "housing_benefit", "benefit_cap_reduction")
    check = sum((i + 1) * total(v) for i, v in enumerate(rest))
    return f"{n} {who} " + " ".join(f"{x:.2f}" for x in (total("household_net_income"), total("hbai_household_net_income"), total("gov_spending"), check))


@pytest.mark.parametrize("part", range(PARTS))
def test_part(part):
    rows = []
    for n in range(part, HOMES, PARTS):
        try:
            rows.append(run(n))
        except Exception as e:  # printed and counted
            rows.append(f"{n} STOP {type(e).__name__} {str(e)[:150]!r}")
    packed = base64.b85encode(lzma.compress("\n".join(rows).encode(), format=lzma.FORMAT_ALONE)).decode()
    pytest.fail("\n".join(f"@{part}@ {packed[k:k + 370]}" for k in range(0, len(packed), 370)), pytrace=False)
