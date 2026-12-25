"""Throwaway look at a few households."""
import numpy as np
import pytest

from policyengine_uk import Simulation

OUT = []


def couple(his, hers, unit=None, year=2026, ages=(92, 73), region=None, years=None):
    years = years or (year,)
    y = lambda d: {k: (v if isinstance(v, dict) else dict.fromkeys(years, v)) for k, v in d.items()}
    home = {"members": ["h", "w"]}
    if region:
        home["region"] = dict.fromkeys(years, region)
    return {
        "people": {
            "h": y({"age": ages[0], "gender": "MALE"} | his),
            "w": y({"age": ages[1], "gender": "FEMALE"} | hers),
        },
        "benunits": {"b": {"members": ["h", "w"]} | y({"is_married": True, "claims_married_couples_allowance": True} | (unit or {}))},
        "households": {"home": home},
    }


def show(label, situation, year=2026, names=("married_couples_allowance_from_claim", "income_tax_before_winter_fuel_payment_charge"), **kw):
    try:
        s = Simulation(situation=situation, **kw)
        OUT.append(f"{label}: " + "; ".join(str(np.round(np.asarray(s.calculate(n, year), dtype=float), 3).tolist()) for n in names))
        return s
    except Exception as e:
        OUT.append(f"{label}: RAISED {type(e).__name__} {str(e)[:160]}")


NEW = {"married_couples_allowance_goes_to_husband": False}
P = "private_pension_income"


def test_look():
    gift = {P: 44_000, "charitable_investment_gifts": 6_000}
    show("P1a new", couple(gift, {P: 40_000}, NEW))
    show("P1a old", couple(gift, {P: 40_000}))
    show("P1b", couple({P: 68_999.99}, {P: 0, "employment_income": 70_000.01, "employee_pension_contributions": 1_000.02}, NEW))
    show("P3 62 no flags", couple({P: 30_000}, {P: 34_000}, ages=(92, 62)))
    f = {"is_claimant_or_partner": True}
    show("P3 62 flags", couple({P: 30_000} | f, {P: 34_000} | f, ages=(92, 62)))
    show("conversion left true", couple({P: 30_000}, {P: 34_000}))
    show("entered 0", couple({P: 30_000, "is_blind": True, "claims_blind_persons_allowance": True, "blind_persons_allowance": 0, "married_couples_allowance": 0}, {P: 34_000}))
    show("age 91, no dob", couple({P: 30_000}, {P: 34_000}, ages=(91, 88)))
    show("age 91, dob Jan 1935", couple({P: 30_000, "date_of_birth": 19350115}, {P: 34_000}, ages=(91, 88)))
    show("age 90 in 2025, no dob", couple({P: 30_000}, {P: 34_000}, ages=(90, 88), year=2025), 2025)
    show("only his net_income entered, new", couple({"net_income": 30_000}, {P: 34_000}, NEW))
    show("only his ani entered, new", couple({"adjusted_net_income": 30_000}, {P: 34_000}, NEW))
    show("covenant", couple({P: 44_000, "covenanted_payments": 6_000}, {P: 40_000}, NEW))
    for r in ("SCOTLAND", "WALES", "NORTHERN_IRELAND"):
        show(r, couple(gift, {P: 40_000}, NEW, region=r))
    show("all nil", couple({P: 0}, {P: 0}, NEW))
    show("negative gift", couple({P: 30_000, "charitable_investment_gifts": -10}, {P: 30_000}, NEW))
    show("limit exact", couple({P: 39_200}, {P: 0}))
    show("limit +2", couple({P: 39_202}, {P: 0}))
    show("floor exact 53,540", couple({P: 53_540}, {P: 0}))
    show("state pension", couple({"state_pension": 12_000.40, P: 20_000.10}, {P: 32_000.50}, NEW))
    show("state pension -1p", couple({"state_pension": 12_000.40, P: 20_000.10}, {P: 32_000.49}, NEW))
    show("sep 20000.37 v 19000.37", couple({"self_employment_income": 20_000.37}, {P: 19_000.37}, NEW))
    show("sep, losses b/f", couple({"self_employment_income": 30_000.37, "loss_relief": 9_000.11, "capital_allowances": 1_000.13}, {P: 20_000.13}, NEW))
    show("sep, losses b/f +1p", couple({"self_employment_income": 30_000.37, "loss_relief": 9_000.11, "capital_allowances": 1_000.13}, {P: 20_000.12}, NEW))
    show("property", couple({"property_income": 9_000.37, P: 20_000.10}, {P: 28_000.47}, NEW))
    show("property -1p", couple({"property_income": 9_000.37, P: 20_000.10}, {P: 28_000.46}, NEW))
    show("both sal, ras for wife 70", couple({P: 30_000}, {"employment_income": 32_000.01, "employee_pension_contributions": 2_000.01, "personal_pension_contributions": 500}, NEW, ages=(92, 70)))
    show("cap: loss 80k of 200k v 150k", couple({P: 200_000, "trading_loss": 80_000}, {P: 150_000}, NEW))
    show("cap: loss 80k of 200k v 149,999", couple({P: 200_000, "trading_loss": 80_000}, {P: 149_999}, NEW))
    for period in ("2026", "2026-01", "ETERNITY", "year:2026", "year:2026:2", "2026-04", "year:2026-04", "2026-01-01"):
        try:
            c = couple({P: 30_000}, {P: 34_000})
        except Exception:
            raise
        c["benunits"]["b"]["claims_married_couples_allowance"] = {period: True}
        show(f"period {period}", c)
    # Claims entered in 2025 for one family and 2026 for the other.
    s = show("marginal rate", couple({P: 40_000}, {P: 41_000}, NEW), names=("marginal_tax_rate", "married_couples_allowance_from_claim"))
    c = couple({P: 30_000}, {}, NEW)
    c["axes"] = [[{"name": P, "count": 5, "min": 0, "max": 60_000, "period": 2026, "index": 1}]]
    show("axes on her pension", c)
    OUT.append("end")
    pytest.fail("\n".join(OUT))


def test_reforms():
    OUT.clear()
    base = couple({P: 44_200, "is_blind": True, "claims_blind_persons_allowance": True}, {P: 30_000})
    path = "gov.hmrc.income_tax.allowances.married_couples_allowance."
    names = ("married_couples_allowance_from_claim", "blind_persons_allowance_from_claim", "income_tax_before_winter_fuel_payment_charge")
    show("base", base, names=names)
    show("limit 30,000", base, names=names, reform={path + "income_limit": {"2026-01-01.2026-12-31": 30_000}})
    show("max 20,000", base, names=names, reform={path + "maximum": {"2026-01-01.2026-12-31": 20_000}})
    show("taper 1", base, names=names, reform={path + "reduction_rate": {"2026-01-01.2026-12-31": 1}})
    show("born by 1950", couple({P: 30_000}, {P: 10_000}, ages=(80, 78)), names=names, reform={path + "latest_birth_date": {"2026-01-01.2026-12-31": 19500405}})
    bi = "gov.contrib.ubi_center.basic_income."
    show("basic income taxed", couple({P: 30_000}, {P: 30_000}, NEW), names=("basic_income",) + names,
         reform={bi + "amount.by_age.senior": {"2026-01-01.2026-12-31": 50}, bi + "interactions.include_in_taxable_income": {"2026-01-01.2026-12-31": True}})
    comp = "gov.hmrc.income_tax.adjusted_net_income_components"
    show("dividends out of the list", couple({P: 30_000, "dividend_income": 9_000}, {P: 32_000}, NEW), names=("net_income",) + names,
         reform={comp: {"2026-01-01.2026-12-31": ["taxable_pension_income"]}})
    pytest.fail("\n".join(OUT))


def drawn(rng, year, n, how):
    people, benunits, households = {}, {}, {}
    keep = []
    for i in range(n):
        ages = (int(rng.integers(year - 1933, year - 1925)), int(rng.integers(60, 95)))
        region = str(rng.choice(["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]))
        incomes = []
        for age in ages:
            e = {P: float(rng.integers(0, 60_000)) * int(rng.integers(0, 2)), "state_pension": float(rng.integers(0, 12_000)),
                 "savings_interest_income": float(rng.integers(0, 6_000)) * int(rng.integers(0, 2)),
                 "dividend_income": float(rng.integers(0, 6_000)) * int(rng.integers(0, 2)),
                 "gift_aid": float(rng.integers(0, 2_000)) * int(rng.integers(0, 2)),
                 "charitable_investment_gifts": float(rng.integers(0, 9_000)) * int(rng.integers(0, 2)),
                 "is_blind": bool(rng.integers(0, 2)), "is_claimant_or_partner": True}
            if age < 80:
                e["employment_income"] = float(rng.integers(0, 40_000)) * int(rng.integers(0, 2))
                e["self_employment_income"] = float(rng.integers(0, 30_000)) * int(rng.integers(0, 2))
                e["esa_income_reported"] = float(rng.integers(0, 2)) * 3_000
            incomes.append(e)
        old = bool(rng.integers(0, 2))
        m = [f"h{i}", f"w{i}"]
        bpa, mca = how[0][2 * i : 2 * i + 2] if how else None, how[1][2 * i : 2 * i + 2] if how else None
        for j, (name, e) in enumerate(zip(m, incomes)):
            e |= {"age": ages[j], "gender": ("MALE", "FEMALE")[j]}
            if how:
                e |= {"blind_persons_allowance": float(bpa[j]), "married_couples_allowance": float(mca[j])}
            else:
                e["claims_blind_persons_allowance"] = True
            people[name] = {k: {year: v} for k, v in e.items()}
        unit = {"is_married": True}
        if not how:
            unit |= {"claims_married_couples_allowance": True, "married_couples_allowance_goes_to_husband": old}
        benunits[f"b{i}"] = {"members": m} | {k: {year: v} for k, v in unit.items()}
        households[f"home{i}"] = {"members": m, "region": {year: region}, "council_tax": {year: 1_500}, "rent": {year: float(rng.integers(0, 2)) * 6_000}}
    return Simulation(situation={"people": people, "benunits": benunits, "households": households})


@pytest.mark.parametrize("year", [2015, 2017, 2020, 2024, 2026, 2030])
def test_claim_is_the_same_as_entering_the_amount(year):
    """Nothing but the two new variables tells a claim from the amount by hand."""
    a = drawn(np.random.default_rng(year), year, 150, None)
    bpa = a.calculate("blind_persons_allowance_from_claim", year)
    mca = a.calculate("married_couples_allowance_from_claim", year)
    b = drawn(np.random.default_rng(year), year, 150, (bpa, mca))
    got = mca.reshape(-1, 2).any(axis=1)
    lines = [f"{year}: MCA to {int((mca > 0).sum())} of 300, BPA {int((bpa > 0).sum())}, no award {int((~got).sum())}"]
    for name in ("income_tax", "marriage_allowance", "net_income", "pension_credit", "esa_income", "council_tax_benefit", "housing_benefit", "winter_fuel_allowance", "household_net_income", "marginal_tax_rate"):
        x, y = np.asarray(a.calculate(name, year), float), np.asarray(b.calculate(name, year), float)
        n = len(x) // len(got)
        d = (np.abs(x - y) > (0.02 if name != "marginal_tax_rate" else 1e-3)).reshape(-1, n).any(axis=1)
        if (d & got).any():
            i = np.flatnonzero(d & got)[:3]
            lines.append(f"{name} differs {int((d & got).sum())}: {[(int(k), x.reshape(-1, n)[k].tolist(), y.reshape(-1, n)[k].tolist()) for k in i]}")
    pytest.fail("\n".join(lines))
