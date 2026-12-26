"""Throwaway: drawn homes. test_draw compares with a separate sum (branch only);
test_existing prints sums of existing outputs to compare two commits."""
import importlib.util, random, zlib
from fractions import Fraction as F
from pathlib import Path
import numpy as np
import pytest
spec = importlib.util.spec_from_file_location("zz_base", Path(__file__).with_name("zz_base_q3.py"))
z = importlib.util.module_from_spec(spec); spec.loader.exec_module(z)
S, fam, LAW, build, HOUSE = z.S, z.fam, z.LAW, z.build, z.HOUSE
REGIONS = ["SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "LONDON"]


def draw(rng):
    kinds = [rng.choice(["UC", "UC", "PC", "PC", "PC", "IS", "NONE"]) for _ in range(rng.choice([1, 1, 2, 3]))]
    fams = []
    for i, k in enumerate(kinds):
        debt = rng.choice([rng.randrange(1, 260_000), 100_000, 200_000, 99_999.99, 100_000.01, 50_000])
        unit = {S + "loan_capital": debt, S + "months_on_benefit": rng.choice([12, 0, 1, 2, 3, 5, 8, 9, 12, 12]),
                S + "insurance_payments": rng.choice([0, 0, 0, 250, 1000.55, 9000]),
                S + "higher_limit_override": rng.choice([-1, -1, -1, 0, 1]),
                "share_of_household_rent": rng.choice([0., 0., 0., .3])}
        couple = rng.random() < .35
        if k == "PC":
            ppl = [dict(age=rng.randrange(68, 90), private_pension_income=rng.choice([0, 3000, 9000, 12000, 14000, 15000, 17000, 22000]), is_blind=rng.random() < .1)]
            if couple: ppl.append(dict(age=rng.randrange(68, 90), private_pension_income=rng.choice([0, 4000, 8000])))
            unit["would_claim_pc"] = True
        elif k == "UC":
            ppl = [dict(age=rng.randrange(26, 60), employment_income=rng.choice([0, 0, 0, 5000, 9000, 20000]), self_employment_income=rng.choice([0, 0, -2500]), private_pension_income=rng.choice([0, 0, 2000, 12000]))]
            ppl[0]["weekly_hours"] = 16 if ppl[0]["employment_income"] else 0
            if couple: ppl.append(dict(age=ppl[0]["age"], employment_income=rng.choice([0, 0, 4000]), weekly_hours=0))
            unit["would_claim_uc"] = True
        else:
            ppl = [dict(age=rng.randrange(26, 60))]
            if k == "IS": unit["income_support"] = 3000
        fm = fam(ppl, **unit)
        fm.update(kind=k, extra=None)
        fams.append(fm)
    for _ in range(rng.choice([0, 1, 1, 2, 3])):
        t = rng.choice(["work", "work", "couple", "idle", "student", "pc", "lodger", "uc", "ops", "esa"])
        pay = rng.choice([5000, 9983, 9984, 14507, 14508, 18980, 25219, 25220, 31459, 31460, 60000])
        w = dict(age=rng.randrange(27, 60), employment_income=pay, weekly_hours=rng.choice([15, 16, 38]))
        unit = {"share_of_household_rent": rng.choice([0., 0., 0., .4])}
        if t in ("work", "ops", "lodger"): ppl = [w]
        if t == "ops": w["is_away_on_armed_forces_operations"] = True
        if t == "lodger": w["rent_paid_as_lodger"] = 3000
        if t == "couple": ppl = [w, dict(age=w["age"], employment_income=4000, weekly_hours=16)]
        if t == "idle": ppl = [dict(age=rng.choice([17, 18, 30]))]
        if t == "student": ppl = [dict(age=20, current_education="TERTIARY")]
        if t == "pc": ppl, unit["would_claim_pc"] = [dict(age=rng.randrange(68, 90), private_pension_income=rng.choice([0, 30000]))], True
        if t == "uc": ppl, unit["would_claim_uc"] = [dict(age=rng.choice([22, 24, 25, 40]))], True
        if t == "esa":
            ppl = [dict(age=rng.choice([22, 24, 25, 40]), esa_income_reported=3500, esa_includes_support_component=rng.random() < .5)]
            unit.update(claimant_or_partner_esa_income=3500, esa_income=3500)
        fm = fam(ppl, **unit); fm.update(kind=t, extra=t)
        fams.append(fm)
    order = list(range(len(fams))); rng.shuffle(order)
    fams = [fams[i] for i in order]
    fams[0]["people"][0]["is_household_head"] = True
    return dict(families=fams, house={**HOUSE, "region": rng.choice(REGIONS)})


def weekly_for(fm, owner_kind, year, on_pc, on_uc):
    t, ppl = fm["extra"], fm["people"]
    if t in ("lodger", "student"): return 0
    if ppl[0]["age"] < 18: return 0
    if t == "esa": return 0 if ppl[0]["age"] < 25 and not ppl[0]["esa_includes_support_component"] else LAW[year][1][0]
    if on_pc: return 0
    if t == "uc" and ppl[0]["age"] < 25 and on_uc: return 0
    joint = sum(p["employment_income"] for p in ppl)
    return max(z.weekly(year, joint) if p["weekly_hours"] >= 16 else LAW[year][1][0] for p in ppl)


@pytest.mark.parametrize("year", [2018, 2021, 2022, 2023, 2024, 2025, 2026])
def test_draw(year):
    rng = random.Random(90_000 + year)
    homes = [draw(rng) for _ in range(400)]
    sim = build(homes, year)
    get = lambda n: np.asarray(sim.calculate(n, year), float)
    loan, unc, pcinc, guar, pc, earned = map(get, [S + "loan", "universal_credit_pre_benefit_cap", "pension_credit_income", "minimum_guarantee", "pension_credit", "uc_earned_income_before_work_allowance"])
    rows, at, n, npos, agree = [], 0, 0, 0, 0
    kinds = {}
    for home in homes:
        fs = home["families"]
        ix = list(range(at, at + len(fs))); at += len(fs)
        owners = [i for i, f in zip(ix, fs) if f["extra"] is None]
        fmap = dict(zip(ix, fs))
        renters = {i for i in ix if fmap[i]["unit"]["share_of_household_rent"] > 0}
        pence = {i: F(str(fmap[i]["unit"][S + "loan_capital"])) * 100 for i in owners}
        for i in ix:
            f = fmap[i]
            law, legacy_quirk = F(0), False
            if i in owners:
                k, u = f["kind"], f["unit"]
                limit = F(200_000_00) if k != "PC" else F(100_000_00)
                if u[S + "higher_limit_override"] != -1: limit = F([100_000_00, 200_000_00][u[S + "higher_limit_override"]])
                off = F(0); entitled = False; wait = 0
                if k == "UC":
                    entitled = unc[i] > 0 and (year >= 2023 or earned[i] == 0)
                    wait = max(0, (3 if year >= 2023 else 9) - u[S + "months_on_benefit"])
                if k == "IS": entitled, wait = True, max(0, 9 - u[S + "months_on_benefit"])
                if k == "PC":
                    entitled = True
                    off += max(F(0), F(round(pcinc[i] * 100)) - F(round(guar[i] * 100)))
                if k in ("IS", "PC") and not any(p["is_blind"] for p in f["people"]):
                    for j in ix:
                        if j in owners: continue
                        if j in renters and i in renters: continue
                        if fmap[j]["extra"] == "ops" and k == "IS": legacy_quirk = True
                        if fmap[j]["extra"] == "esa" and k == "IS" and fmap[j]["people"][0]["age"] < 25 and not fmap[j]["people"][0]["esa_includes_support_component"]: legacy_quirk = True
                        hosts = [o for o in owners if not (j in renters and o in renters)]
                        week = weekly_for(fmap[j], k, year, pc[j] > 0, unc[j] > 0)
                        off += 52 * int(F(week) * pence[i] / sum(pence[o] for o in hosts) + F(1, 2))
                if entitled:
                    law = z.loan_for(year, min(pence[i], limit), off, wait)
                    law = F(int(law + F(1, 2)))
                    if k != "PC": law = max(F(0), law - round(F(str(u[S + "insurance_payments"])) * 100))
            n += 1; npos += law > 0
            ok = abs(float(law) / 100 - loan[i]) <= 0.02
            agree += ok
            key = (f["kind"] if i in owners else "not an owner", "with ops/under-25 ESA" if legacy_quirk else "", "ok" if ok else "DIFFERS")
            kinds[key] = kinds.get(key, 0) + 1
            if not ok and (not legacy_quirk) and len(rows) < 12:
                rows.append(f"{f['kind']} law {float(law)/100:.2f} model {loan[i]:.2f} {[(g['kind'], [ (p['age'],p['employment_income'],p['weekly_hours']) for p in g['people']], g['unit'][S+'loan_capital'], g['unit']['share_of_household_rent']) for g in fs]} own {f['unit'][S+'months_on_benefit']} {f['unit'][S+'insurance_payments']} {f['unit'][S+'higher_limit_override']}")
    pytest.fail(f"{year}: families {n}, with a loan by law {npos}, agree {agree}\n" + "\n".join(f"  {k}: {v}" for k, v in sorted(kinds.items())) + "\n" + "\n".join(rows))


OUT = ["universal_credit", "pension_credit", "housing_benefit", "income_support", "council_tax_reduction", "household_benefits_individual_non_dep_deduction", "housing_benefit_non_dep_deductions", "uc_non_dep_deductions", "household_net_income", "hbai_household_net_income", "household_benefits", "gov_spending", "gov_balance", "warm_home_discount" ]


@pytest.mark.parametrize("half", [0, 1])
def test_existing(half):
    rows = []
    for year in range(2015 + half, 2031, 2):
        rng = random.Random(77_000 + year)
        homes = [draw(rng) for _ in range(300)]
        from policyengine_uk import CountryTaxBenefitSystem
        known = Simulation_vars()
        for home in homes:
            renting = rng.random() < .5
            home["house"].update(rent=rng.choice([4000, 9000]) if renting else 0, tenure_type="RENT_PRIVATELY" if renting else "OWNED_WITH_MORTGAGE")
            for f in home["families"]:
                f["unit"] = {k: v for k, v in f["unit"].items() if k in known}
                f["unit"]["would_claim_housing_benefit"] = True
        sim = build(homes, year)
        out = []
        for name in OUT:
            if name not in known: out.append(f"{name}=none"); continue
            a = np.asarray(sim.calculate(name, year), float)
            out.append(f"{name}={a.sum():.2f}/{(a!=0).sum()}/{zlib.crc32(np.round(a,2).tobytes()):08x}")
        rows.append(f"{year} " + " ".join(out))
    pytest.fail("\n".join(rows))


def Simulation_vars():
    from policyengine_uk.system import system
    return set(system.variables)


def test_esa_2026():
    rows = []
    for age in (24, 26):
        for sup in (False, True):
            o = fam([dict(age=75, is_household_head=True)], would_claim_pc=True, **{S + "loan_capital": 100_000})
            k = fam([dict(age=age, esa_income_reported=3500, esa_includes_support_component=sup)], claimant_or_partner_esa_income=3500, esa_income=3500)
            for y in (2025, 2026):
                sim = build([dict(families=[o, k], house=HOUSE)], y)
                rows.append(f"{y} {age} support {sup} loan {sim.calculate(S+'loan', y)[0]:.2f} uc {sim.calculate('universal_credit_pre_benefit_cap', y).tolist()} onesa {sim.calculate('is_on_income_related_esa', y).tolist()} closure {sim.calculate('claims_uc_at_legacy_closure', y).tolist()}")
    pytest.fail("\n".join(rows))
