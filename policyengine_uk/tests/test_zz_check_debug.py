"""Throwaway look at a few made-up homes, not for merging. Fails on purpose."""

import base64
import os
import zlib

import numpy as np

from policyengine_uk import Simulation
from policyengine_uk.utils import childcare
from policyengine_uk.system import system

NO = "foster_parent_work_agreed_for_free_hours"


def show(lines):
    import pytest

    name = os.environ["PYTEST_CURRENT_TEST"].split("::")[1].split(" ")[0]
    data = base64.b64encode(zlib.compress("\n".join(lines).encode(), 9)).decode()
    pytest.fail("\n".join(f"Z|{name}|{i:03}|{data[i * 300 : i * 300 + 300]}" for i in range(len(data) // 300 + 1)), pytrace=False)


def look(year, *people):
    names = [f"p{i}" for i in range(len(people))]
    sim = Simulation(
        situation={
            "people": {n: {k: {year: v} for k, v in p.items()} for n, p in zip(names, people)},
            "benunits": {"b": {"members": names}},
            "households": {"h": {"members": names, "region": {year: "LONDON"}}},
        }
    )
    pop = sim.persons
    from policyengine_core.periods import period as P

    low, high = childcare.foster_income_pence(pop, P(year), system.parameters)
    out = {
        "award": sim.calculate("extended_childcare_entitlement_per_child", year).tolist(),
        "ani": sim.calculate("adjusted_net_income", year).tolist(),
        "net": sim.calculate("net_income", year).tolist(),
        "couple": sim.calculate("is_claimant_or_partner", year).tolist(),
        "low": low.tolist(),
        "high": high.tolist(),
    }
    amounts = childcare._FosterIncome(pop, system.parameters)
    for n in ("net_income", "net_income_before_trade_loss_relief", "trade_loss_relief_against_general_income", "taxable_employment_income", "employment_income", "taxable_self_employment_income", "taxable_dividend_income", "gift_aid_grossed_up", "pension_contributions_relief"):
        out["p " + n] = np.asarray(amounts.pence(n, P(year))).tolist()
    return out


def adult(pay=0, **more):
    return {"age": 41, "is_parent": True, "employment_income": pay, **more}


LEAVE = {"tax_free_childcare_qualifying_temporary_absence": True}
UNABLE = {"uc_limited_capability_for_WRA": True}
F = {"is_foster_parent": True}


def foster(year, back=3, md=115):
    return {"age": back, "date_of_birth": (year - back) * 10_000 + md, "is_looked_after_by_local_authority": True, "foster_child_work_agreed_for_free_hours": True}


def test_look():
    lines = []

    def put(label, *a):
        lines.append(label)
        lines.extend(f"    {k}: {v}" for k, v in look(*a).items())

    first = adult(99_000, self_employment_income=500, uses_trading_allowance=False, dividend_income=900, hours_worked=1_700, **LEAVE, **F)
    full = adult(285_888.61, savings_interest_income=16_507.09, dividend_income=1_242.11, statutory_sick_pay=2_098.80, personal_pension_contributions=35_736.62, gift_aid=136_000, adjusted_net_income=99_999.99, hours_worked=200, **UNABLE, **F, **{NO: False})
    put("the draw's home", 2019, first, full, foster(2019))
    put("without the total", 2019, first, {k: v for k, v in full.items() if k != "adjusted_net_income"}, foster(2019))
    put("alone", 2019, first, foster(2019))
    plain = adult(20_000, adjusted_net_income=20_000, **UNABLE, **F, **{NO: False})
    put("a plain partner with a total", 2019, first, plain, foster(2019))
    put("the same 2026", 2026, first, plain, foster(2026))
    put("pay alone 100,400, partner with a total 2026", 2026, adult(100_400, **F), adult(20_000, adjusted_net_income=20_000), foster(2026))
    put("pay alone 100,400, no total 2026", 2026, adult(100_400, **F), adult(20_000), foster(2026))
    put("dividends 2026, partner with a total", 2026, adult(99_000, dividend_income=1_400, **F), adult(20_000, adjusted_net_income=20_000), foster(2026))
    put("profit 2026, partner with a total", 2026, adult(99_000, self_employment_income=1_400, uses_trading_allowance=False, **F), adult(20_000, adjusted_net_income=20_000), foster(2026))
    for said in (True, False):
        put(f"partner new low work, says {said}", 2026, adult(30_000, **F), adult(15_000, self_employment_income=2_000, uses_trading_allowance=False, **{NO: said}), foster(2026))
    show(lines)
