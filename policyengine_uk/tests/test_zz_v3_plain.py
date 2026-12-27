"""Throwaway: nothing entered."""

import hashlib
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from zz_v3_draw import elections, flat, wide
from zz_v3_sums import PAY, build, facts, law, least, rules

YEARS = range(2024, 2031)


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("draw", [wide, elections])
def test_plain(draw, seed):
    lines, people_, far_, over_, low_, paid_, couples = [], 0, 0, 0, 0, 0, 0
    kinds, nets = dict.fromkeys(("far, MCA or CITR", "far, other", "over, other"), 0), []
    mark = hashlib.sha256()
    for year in YEARS:
        homes = draw(year, 1_100 if draw is wide else 500, seed)
        sim = build(year, homes)
        pay = np.asarray(sim.calculate(PAY, year), dtype=np.float32)
        net = np.asarray(sim.calculate("household_net_income", year), dtype=np.float32)
        mark.update(pay.tobytes())
        mark.update(net.tobytes())
        want, parts, f = law(sim, year, homes)
        got = pay.astype(float)
        tax = sum(k * np.asarray(sim.calculate(n, year), dtype=float) for n, k in (("income_tax", 1), ("CB_HITC", -1), ("winter_fuel_payment_charge", -1)))
        over = got - want
        far = over > want + 0.05
        people_ += len(got)
        far_ += far.sum()
        over_ += (over > 0.05).sum()
        low_ += (over < -0.05).sum()
        paid_ += (got > 0).sum()
        who = flat(homes)
        couples += sum(2 for _, fs in homes for fam in fs if len(fam) > 1 and fam[1].get("age", 45) >= 16)
        hidden = (f["citr"] > 0) | (f["mca"] > 0)
        nets.append(hidden)
        kinds["far, MCA or CITR"] += int((far & hidden).sum())
        kinds["far, other"] += int((far & ~hidden).sum())
        kinds["over, other"] += int(((over > 0.05) & ~hidden).sum())
        show = [i for i in np.argsort(-over) if over[i] > 0.05 and not hidden[i]]
        for i in show:
            trace(year, homes, f, i, lines)
            mates = [who[j] for j in np.flatnonzero(f["bu"] == f["bu"][i]) if j != i]
            lines.append(f"{'FAR' if far[i] else 'over' if over[i] > 0 else 'low'} {year}{f['nation'][i]} got {got[i]:.2f} law {want[i]:.2f} {parts.get(i)} tax {tax[i]:.2f} {short(who[i])} | {[short(x) for x in mates]}")
    head = f"PL {draw.__name__} {seed} people {people_} in couples {couples} paid {paid_} FURTHER {far_} over {over_} under {low_} mark {mark.hexdigest()[:16]} {kinds}"
    pytest.fail("\n".join(x[:395] for x in [head] + lines), pytrace=False)


def short(p):
    names = dict(employment_income="pay", employee_pension_contributions="N", personal_pension_contributions="R", savings_interest_income="int", dividend_income="div", property_income="prop", property_finance_costs="fin", self_employment_income="se", gift_aid="gift", other_tax_credits="cred", community_investment_tax_relief="citr", married_couples_allowance="mca", blind_persons_allowance="blind", unused_pension_annual_allowance="aa", state_pension="sp", age="age")
    return " ".join(f"{names[k]}{v:g}" if abs(v) < 1e5 and round(v, 0) == v else f"{names[k]}{v:.2f}" for k, v in p.items())


def trace(year, homes, f, i, lines):
    """What the model measures for the person's own family."""
    from policyengine_uk.variables.gov.hmrc.pensions import low_earners_pension_payment as module

    k = 0
    for nation, fams in homes:
        for fam in fams:
            if k <= i < k + len(fam):
                home, j = (nation, [fam]), i - k
            k += len(fam)
    seen = []
    real = module.person_variable_with_inputs

    def record(*args, **kw):
        values = real(*args, **kw)
        seen.append((getattr(args[3], "__name__", "?"), [round(float(np.asarray(x, dtype=float)[j]), 2) for x in values]))
        return values

    module.person_variable_with_inputs = record
    try:
        got = build(year, [home]).calculate(PAY, year)[j]
    finally:
        module.person_variable_with_inputs = real
    lines.append(f"    alone {got:.2f} " + " ".join(f"{n[:9]}{v}" for n, v in seen))
