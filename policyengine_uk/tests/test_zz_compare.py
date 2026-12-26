from policyengine_uk.model_api import *
from policyengine_uk.utils.capital_valuation import (
    exact_amount,
    round_to_penny,
    valued_capital,
    valued_person_capital,
)


class housing_benefit_assessable_capital(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit assessable capital"
    documentation = (
        "Housing Benefit capital counted from the configured capital sources. "
        "The formula values each household source, less the ISA balances it "
        "counts in their holders' own benunits, at market value less 10% where a sale would incur "
        "expenses and less any debt secured on it (reg. 47 of SI 2006/213, "
        "reg. 45 of SI 2006/214), and values each "
        "such ISA balance as it values that household source. "
        "The "
        "formula counts person-level sources, such as a Lifetime ISA and the cash and "
        "stocks and shares ISAs, only in the holder's own benunit and only for its "
        "claimant or partner (is_claimant_or_partner), and excludes dependants' "
        "capital. It subtracts the ISA balances from the household capital before "
        "allocating the remainder. The formula allocates the unidentified household "
        "remainder by claimant and partner counts; children and young persons add no "
        "weight. For savings credit alone, it uses the Pension Credit capital "
        "assessment. For a family on Universal Credit, Income Support, income-based "
        "Jobseeker's Allowance or income-related Employment and Support Allowance "
        "(housing_benefit_on_passporting_benefit), and for a pension-age family "
        "receiving a guarantee credit (the guarantee credit passport), it returns "
        "zero."
    )
    definition_period = YEAR
    unit = GBP
    quantity_type = STOCK
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/25",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/6/paragraph/5",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/7/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/26",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/27",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/24",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/25",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        pension_age_regulations = benunit(
            "housing_benefit_pension_age_regulations_apply", period
        )
        p = parameters(period).gov.dwp.housing_benefit.means_test.capital
        household_capital = valued_capital(benunit, period, parameters, p)
        claimant_or_partner = person("is_claimant_or_partner", period)
        person_capital = valued_person_capital(
            benunit, period, parameters, p, claimant_or_partner
        )
        benunit_claimants_and_partners = add(
            benunit, period, ["is_claimant_or_partner"]
        )
        household_claimants_and_partners = benunit.max(
            person.household.sum(person("is_claimant_or_partner", period))
        )
        claimant_partner_divisor = max_(1, household_claimants_and_partners)
        household_capital_proxy = where(
            household_claimants_and_partners > 0,
            household_capital
            * benunit_claimants_and_partners
            / claimant_partner_divisor,
            0,
        )
        # SI 2006/214 reg 27(6) (NI: SR 2006/406 reg 25(6)): where the award of
        # Pension Credit is savings credit only, the Secretary of State's
        # calculation of capital is used, and the £16,000 limit applies to it.
        # The recalculation when capital rises above £16,000 during an
        # assessed income period (reg 27(7) and (8)) is not modelled. That
        # regulation is in the pension-age regulations, so it applies only
        # where they do.
        savings_credit_only = pension_age_regulations & benunit(
            "in_receipt_of_savings_credit_only", period
        )
        capital = where(
            savings_credit_only,
            exact_amount(benunit("pension_credit_assessable_capital", period)),
            household_capital_proxy + person_capital,
        )
        # Guarantee Credit passport: SI 2006/214 reg 26 (NI: SR 2006/406
        # reg 24) disregards the whole of the capital and income of a
        # claimant in receipt, or whose partner is in receipt, of a
        # guarantee credit. By reg 2(5), receipt includes awards withheld
        # solely under SPC Regs 2002 reg 13 (small amounts), which the
        # model does not withhold. Entitlement without a claim is not receipt.
        passported = pension_age_regulations & benunit(
            "in_receipt_of_guarantee_credit", period
        )
        # SI 2006/213 Sch 6 para 5 (NI: SR 2006/405 Sch 7 para 5) disregards
        # "the whole of his capital" where a claimant is on universal credit,
        # income support, an income-based jobseeker's allowance or an
        # income-related employment and support allowance (para 6: a
        # joint-claim partner on income-based JSA). With no capital the tariff
        # income is nil and the capital limit is met. See
        # housing_benefit_applicable_income for the age and benefit cap points.
        on_passporting_benefit = benunit(
            "housing_benefit_on_passporting_benefit", period
        )
        # The model rounds its own assessment to the nearest penny where HB permits it.
        # See reg. 80 and pension-age reg. 61(7) as made, renumbered to reg. 61(6)
        # when the substitution in SI 2007/2869 applies.
        return round_to_penny(
            where(passported | on_passporting_benefit, 0, max_(0, capital)),
            p.round_down,
        )
"""Throwaway comparison: main's formula against the repaired one."""
import json
import numpy as np
from policyengine_core.periods import YEAR as _Y
from policyengine_uk import Simulation

COUNTRIES = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
KINDS = {
    "single": [[40]], "couple": [[45, 43]], "pensioner": [[79]], "pension couple": [[81, 78]],
    "mixed-age couple": [[72, 55]], "couple + grown child": [[52, 50], [24]],
    "pension couple + grown child": [[80, 71], [40]], "pensioner + grown child": [[76], [47]],
    "two single sharers": [[28], [31]], "three sharers": [[28], [31], [59]],
    "two couples": [[35, 34], [68, 69]], "two pensioners": [[70], [84]],
    "lone parent + parents": [[27], [66, 68]],
}
MODES = ["none", "none", "all", "all", "first only", "second only", "zero for all", "more than the home", "below zero"]


def make(rng, year, n):
    P, B, H, meta = {}, {}, {}, []
    names = list(KINDS)
    for h in range(n):
        kind = names[(h + year) % len(names)]
        fams = KINDS[kind]
        mode = MODES[rng.integers(len(MODES))]
        if len(fams) == 1 and mode == "second only":
            mode = "all"
        savings = float(rng.choice([0, 900, 5_500, 9_999.99, 16_000, 16_000.01, 21_000, 30_000, 48_000.5]))
        split = rng.dirichlet(np.ones(len(fams)))
        everyone = []
        for f, ages in enumerate(fams):
            mem = []; held = lisa = 0
            for i, a in enumerate(ages):
                k = f"p{h}_{f}_{i}"; mem.append(k)
                age = int(a + rng.integers(-1, 3))
                d = {"age": age, "is_claimant_or_partner": True}
                if age >= 66:
                    d["state_pension"] = float(rng.choice([0, 6_000, 9_500, 12_500]))
                    d["private_pension_income"] = float(rng.choice([0, 3_000, 9_000, 14_000]))
                else:
                    d["employment_income"] = float(rng.choice([0, 0, 6_000, 14_000, 32_000]))
                    if rng.random() < 0.1:
                        d["self_employment_income"] = -4_000.0
                    d["hours_worked"] = 1_800.0 if d["employment_income"] else 0.0
                if rng.random() < 0.15:
                    d["cash_isa_balance"] = float(rng.choice([1_000, 7_000.55]))
                if rng.random() < 0.2 and age < 59:
                    d["lifetime_isa_balance"] = 12_000.0 if year >= 2018 else 0.0
                if i == 0 and f == 0 and rng.random() < 0.6:
                    d["housing_benefit_reported"] = 1_000.0
                if i == 0 and rng.random() < 0.08:
                    d.update({"esa_income_reported": 2_000.0} if rng.random() < .5 else {"aa_category": "LOWER"})
                P[k] = d
                held += d.get("cash_isa_balance", 0) + (.8 if year == 2020 else .75) * d.get("lifetime_isa_balance", 0)
                lisa += (.8 if year == 2020 else .75) * d.get("lifetime_isa_balance", 0)
            if ages[0] < 50 and rng.random() < 0.4:
                k = f"c{h}_{f}"; mem.append(k)
                P[k] = {"age": 7, "is_claimant_or_partner": False}
            b = {"members": mem, "would_claim_uc": bool(rng.random() < 0.35), "would_claim_pc": bool(rng.random() < 0.7),
                 "would_claim_housing_benefit": True}
            own = round(savings * split[f] + held, 2)
            val = {"none": None, "all": own, "first only": own if f == 0 else None, "second only": own if f == 1 else None,
                   "zero for all": 0.0, "more than the home": savings + 500, "below zero": -7.0}[mode]
            if val is not None:
                b["benunit_reported_capital"] = val
            B[f"b{h}_{f}"] = b
            everyone += mem
            meta.append(dict(home=h, kind=kind, mode=mode, fam=f, fams=len(fams), own=val, lisa=lisa, year=year))
        c = COUNTRIES[rng.integers(4)]
        meta[-1]["country"] = c
        for m in meta[-len(fams):]:
            m["country"] = c
        H[f"h{h}"] = {"members": everyone, "country": c, "savings": savings,
                      "rent": float(rng.choice([4_000, 7_200, 11_000])),
                      "tenure_type": str(rng.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_PRIVATELY", "OWNED_OUTRIGHT"], p=[.45, .2, .25, .1])),
                      "council_tax": 1_500.0}
        if rng.random() < 0.12: H[f"h{h}"]["owned_land"] = 9_000.0
        if rng.random() < 0.1: H[f"h{h}"]["other_residential_property_value"] = 30_000.0; H[f"h{h}"]["other_residential_property_secured_debt"] = 21_000.0
        if rng.random() < 0.12: H[f"h{h}"]["corporate_wealth"] = 6_000.0
    w = lambda g: {k: {a: (v if a == "members" else {year: v}) for a, v in d.items()} for k, d in g.items()}
    P = {k: {a: {year: v} for a, v in d.items()} for k, d in P.items()}
    return {"people": P, "benunits": w(B), "households": w(H)}, meta


BU = ["housing_benefit_assessable_capital", "housing_benefit_tariff_income", "housing_benefit_eligible", "housing_benefit",
      "universal_credit", "pension_credit", "uc_assessable_capital", "pension_credit_assessable_capital"]


def pair(situation, change=None):
    a, b = Simulation(situation=situation), Simulation(situation=situation)
    a.tax_benefit_system.update_variable(housing_benefit_assessable_capital)
    return a, b


def test_compare():
    rng = np.random.default_rng(3687)
    out, homes, tally, eg, bad = [], 0, {}, {}, []
    fams = 0; groups = {}
    for year in range(2015, 2031):
        s, meta = make(rng, year, 60)
        homes += 60; fams += len(meta)
        a, b = pair(s)
        va = {v: np.asarray(a.calculate(v, year), float) for v in BU}
        vb = {v: np.asarray(b.calculate(v, year), float) for v in BU}
        na, nb = (np.asarray(x.calculate("household_net_income", year), float) for x in (a, b))
        reg = np.asarray(b.calculate("housing_benefit_pension_age_regulations_apply", year))
        for i, m in enumerate(meta):
            other = sum(x["lisa"] for x in meta if x["home"] == m["home"] and x is not m and x["own"] is not None and x["own"] >= 0)
            fams_kind = ("own entry" if m["own"] is not None and m["own"] >= 0 else "no entry") + (", Lifetime ISA in another entry" if other else "")
            q = "housing_benefit_assessable_capital"; k = groups.setdefault(fams_kind, [0, 0, 0, 0, 0]); k[0] += 1
            k[1] += vb[q][i] > va[q][i] + 1e-9; k[2] += vb[q][i] < va[q][i] - 1e-9
            k[3] += vb["housing_benefit"][i] > va["housing_benefit"][i] + .005; k[4] += vb["housing_benefit"][i] < va["housing_benefit"][i] - .005
            home_none = all(x["mode"] in ("none", "below zero") for x in meta if x["home"] == m["home"])
            for v in BU:
                if abs(va[v][i] - vb[v][i]) > 1e-9:
                    if home_none: bad.append((year, m, v))
                    d = "up" if vb[v][i] > va[v][i] else "down"
                    t = tally.setdefault(f"{v} {d}", {"n": 0, "years": set(), "kinds": {}, "modes": {}, "countries": {}, "age": {}, "min": 1e9, "max": -1e9, "single_family_home": 0})
                    t["n"] += 1; t["years"].add(year); t["min"] = min(t["min"], vb[v][i] - va[v][i]); t["max"] = max(t["max"], vb[v][i] - va[v][i])
                    t["single_family_home"] += m["fams"] == 1
                    for key, val in (("kinds", m["kind"]), ("modes", m["mode"] + ("/own entry" if m["own"] is not None and m["own"] >= 0 else "/no entry")), ("countries", m["country"]), ("age", "pension rules" if reg[i] else "working-age rules")):
                        t[key][val] = t[key].get(val, 0) + 1
        for h in range(60):
            if abs(na[h] - nb[h]) > 0.005:
                k = f"household_net_income {'up' if nb[h] > na[h] else 'down'}"
                t = tally.setdefault(k, {"n": 0, "years": set(), "min": 1e9, "max": -1e9}); t["n"] += 1; t["years"].add(year)
                t["min"] = min(t["min"], nb[h] - na[h]); t["max"] = max(t["max"], nb[h] - na[h])
    print("HOMES", homes, "FAMILIES", fams, "MOVED WITH NO ENTRY IN THE HOME", len(bad), bad[:3])
    for k, t in sorted(tally.items()):
        y = sorted(t.pop("years"))
        print(k, "n", t.pop("n"), "years", f"{y[0]}-{y[-1]} ({len(y)})", "change", round(t.pop("min"), 2), "to", round(t.pop("max"), 2))
        for kk, vv in (t.items() if k.split()[0] in ('housing_benefit', 'housing_benefit_assessable_capital') else ()):
            print("   ", kk, json.dumps(vv)[:370])
    print("GROUP families, count up, count down, HB up, HB down", groups)
    import pytest; pytest.fail("printed", pytrace=False)


def test_every_result():
    """Which yearly results move at all, 2026."""
    rng = np.random.default_rng(73687)
    s, meta = make(rng, 2026, 120)
    a, b = pair(s)
    moved, errors, n = {}, 0, 0
    for name, var in sorted(b.tax_benefit_system.variables.items()):
        if var.definition_period != _Y or var.value_type not in (float, int, bool):
            continue
        try:
            x, y = np.asarray(a.calculate(name, 2026), float), np.asarray(b.calculate(name, 2026), float)
        except Exception:
            errors += 1; continue
        n += 1
        k = int((np.abs(np.nan_to_num(x) - np.nan_to_num(y)) > 0.005).sum())
        if k: moved[name] = k
    print("RESULTS READ", n, "NOT CALCULATED", errors, "MOVED", len(moved))
    line = json.dumps(moved)
    for i in range(0, len(line), 380): print(line[i:i + 380])
    import pytest; pytest.fail("printed", pytrace=False)
