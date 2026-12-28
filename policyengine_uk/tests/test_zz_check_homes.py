import random

FIRST, LAST = 2015, 2030
MINE = ("claims_blind_persons_allowance", "claims_married_couples_allowance", "married_couples_allowance_goes_to_husband")
LIMIT = {2015: 27700, 2016: 27700, 2017: 28000, 2018: 28900, 2019: 29600, 2020: 30200, 2021: 30400, 2022: 31400, 2023: 34600,
         2024: 37000, 2025: 37700, 2026: 39200, 2027: 40600, 2028: 42000, 2029: 42900, 2030: 43900}
MOST = {2015: 8355, 2016: 8355, 2017: 8445, 2018: 8695, 2019: 8915, 2020: 9075, 2021: 9125, 2022: 9415, 2023: 10375,
        2024: 11080, 2025: 11270, 2026: 11700, 2027: 12110, 2028: 12530, 2029: 12790, 2030: 13080}
LEAST = {2015: 3220, 2016: 3220, 2017: 3260, 2018: 3360, 2019: 3450, 2020: 3510, 2021: 3530, 2022: 3640, 2023: 4010,
         2024: 4280, 2025: 4360, 2026: 4530, 2027: 4690, 2028: 4850, 2029: 4950, 2030: 5060}


def homes(y):
    """(region, [(kind, adults, family entries)]) for each home of tax year y."""
    r = random.Random(90001 + 17 * y)
    late = y >= 2027
    CLAIM = "claims_married_couples_allowance"
    HUSBAND = "married_couples_allowance_goes_to_husband"

    def m(a, b):
        return r.randrange(a * 100, b * 100) / 100

    def sex():
        return r.choice(["MALE", "FEMALE"])

    def worker(a, b, extras=True, region=""):
        x = {"age": r.randrange(22, 64), "gender": sex()}
        x[r.choice(["employment_income"] * 3 + ["self_employment_income"])] = m(max(a, 4000), b)
        if extras and not late:
            k = r.random()
            if k < 0.3:
                x["savings_interest_income"] = m(100, 7000)
            elif k < 0.5 and y >= 2016:
                x["dividend_income"] = m(200, 9000)
            elif k < 0.7:
                x["property_rental_income"] = m(1500, 9000)
                x["property_income"] = round(x["property_rental_income"] * 0.9, 2)
        if extras and region != "SCOTLAND" and r.random() < 0.3:
            x["gift_aid"] = m(20, 800)
        return x

    def pensioner(a, b, age, gender, extras=True):
        x = {"age": age, "gender": gender, "private_pension_income": m(a, b)}
        if extras and r.random() < 0.4:
            x["state_pension"] = m(4000, 9000)
        if extras and not late and r.random() < 0.25:
            x["savings_interest_income"] = m(50, 6000)
        return x

    old = y - 1934  # the youngest whole age that is born early enough

    def old_pair(a, b, c, d, extras=True, gap=None, same_sex=False):
        first = r.choice(["MALE", "FEMALE"])
        other = first if same_sex else ("FEMALE" if first == "MALE" else "MALE")
        age = old + r.choice([0, 1, 2, 4])
        gap = r.randrange(0, 15) if gap is None else gap
        return [pensioner(a, b, age, first, extras), pensioner(c, d, age - gap, other, extras)]

    def claim(husband=True):
        return {CLAIM: True} if husband and r.random() < 0.5 else {CLAIM: True, HUSBAND: husband}

    out = []
    regions = ["LONDON", "WALES", "NORTHERN_IRELAND", "NORTH_EAST"] + ([] if late else ["SCOTLAND", "SCOTLAND"])
    for i in range(22):
        region = r.choice(regions)
        blind = {"is_blind": True, "claims_blind_persons_allowance": True}
        if i < 4:
            lo, hi = [(6000, 16000), (15000, 32000), (30000, 60000), (90000, 130000)][i]
            if late and i == 3:
                lo, hi = 45000, 60000
            f = [("blind single", [worker(lo, hi, i < 3, region) | blind], {})]
        elif i < 7:
            a = worker(4000, 15000, True, region) if i < 6 else worker(20000, 40000, True, region)
            b = worker(16000, 34000, True, region)
            (a if i == 4 else b).update(blind)
            if i == 6:
                a.update(blind)
            f = [("blind couple", [a, b], {})]
        elif i < 12:
            lv = [(9000, 16000, 14000, 24000), (18000, 30000, 5000, 11000), (24000, 48000, 24000, 48000), (13000, 22000, 13000, 22000), (30000, 80000, 3000, 30000)][i - 7]
            same_sex = i == 10 and r.random() < 0.5
            f = [("old couple", old_pair(*lv, same_sex=same_sex), claim(not same_sex and r.random() < 0.5))]
        elif i == 12:
            at = r.choice([LIMIT[y], LIMIT[y] + 2 * (MOST[y] - LEAST[y])]) + r.choice([-100, -0.01, 0, 0.01, 2, 100])
            p = old_pair(1, 2, 5000, 12000, False)
            p[0]["private_pension_income"] = round(at, 2)
            f = [("income limit", p, claim(False))]
        elif i == 13:
            p = old_pair(12600, 14500, 3000, 9000, False)
            f = [("little tax", p, claim(False))]
        elif i == 14:
            p = old_pair(18000, 28000, 16000, 26000, False)
            p[0]["age"] = old - (y % 2)
            p[1]["age"] = old - 1 - r.randrange(0, 5)
            f = [("age edge", p, claim(r.random() < 0.5))]
        elif i == 15:
            p = old_pair(18000, 28000, 16000, 26000, False)
            early = r.random() < 0.6
            p[1] |= {"age": y - 1935, "date_of_birth": 19350405 if early else 19350406}
            p[0]["age"] = y - 1935 - r.randrange(2, 9)
            f = [("birth date edge", p, claim(r.random() < 0.5))]
        elif i == 16:
            p = old_pair(16000, 40000, 1, 2, False)
            p[1]["private_pension_income"] = round(p[0]["private_pension_income"] + r.choice([0, 0, -0.01, 0.01]), 2)
            f = [("equal incomes", p, claim(False))]
        elif i == 17:
            p = old_pair(12600, 24000, 1, 2, False, gap=old - 60 if old - 60 < 20 else 0)
            x = p[1]
            x["age"] = 73
            for k in p:
                k["is_claimant_or_partner"] = True
            del x["private_pension_income"]
            pay = p[0]["private_pension_income"] + m(20, 900)
            x["employment_income"] = round(pay, 2)
            x["employee_pension_contributions"] = m(300, 1800)
            f = [("pension contributions", p, claim(r.random() < 0.3))]
        elif i == 18:
            p = old_pair(18000, 30000, 1, 2, False)
            x = p[1]
            x["age"] = 72
            for k in p:
                k["is_claimant_or_partner"] = True
            del x["private_pension_income"]
            x["employment_income"] = round(p[0]["private_pension_income"] + m(100, 900), 2)
            if y % 2:
                x["personal_pension_contributions"] = m(1000, 3000)
            else:
                x["trading_loss"] = m(1000, 3000)
            f = [("relief at source or loss", p, claim(False))]
        elif i == 19:
            f = [("old couple", old_pair(20000, 45000, 12000, 30000), claim(r.random() < 0.5)),
                 ("blind entered", [worker(18000, 40000, False) | {"is_blind": True, "blind_persons_allowance": 1000.0}], {}),
                 ("blind single", [worker(18000, 40000, False) | blind], {})]
        elif i == 20:
            young = [worker(4000, 9000, False), worker(18000, 30000, False)]
            f = [("old couple", old_pair(16000, 40000, 6000, 11000), claim(True)), ("young couple", young, {})]
        else:
            p = old_pair(24000, 34000, 14000, 20000, False)
            p[0]["married_couples_allowance"] = 5000.0
            f = [("entered amount beside a claim", p, claim(True)), ("old couple", old_pair(20000, 45000, 12000, 30000), claim(False))]
        out.append((region, f))
    return out


def situation(y, entries, known, only=None):
    people, benunits, households = {}, {}, {}
    for i, (region, families) in enumerate(homes(y)):
        if only is not None and i != only:
            continue
        everyone = []
        for f, (_, adults, family) in enumerate(families):
            names = []
            for j, a in enumerate(adults):
                n = f"p{i}_{f}_{j}"
                people[n] = {k: {y: v} for k, v in a.items() if k in known and (entries or k not in MINE)}
                people[n]["would_claim_marriage_allowance"] = {y: True}
                people[n]["is_claimant_or_partner"] = {y: True}
                names.append(n)
            benunits[f"b{i}_{f}"] = {"members": names, "is_married": {y: len(names) == 2}, "would_claim_pc": {y: True}} | {
                k: {y: v} for k, v in family.items() if k in known and entries}
            everyone += names
        households[f"h{i}"] = {"members": everyone, "region": {y: region}, "council_tax": {y: 1400}, "tenure_type": {y: "OWNED_OUTRIGHT"}}
    return {"people": people, "benunits": benunits, "households": households}


PERSON = ("income_tax_before_winter_fuel_payment_charge", "low_earners_pension_payment", "marriage_allowance_tax_reduction",
          "blind_persons_allowance_from_claim", "married_couples_allowance_from_claim", "winter_fuel_payment_charge", "state_pension")
HOME = ("household_net_income", "pension_credit", "council_tax_reduction", "national_insurance", "universal_credit")


import base64
import hashlib
import json
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system


def results(y, entries, only=None):
    s = Simulation(situation=situation(y, entries, system.variables, only))
    found = {n: np.asarray(s.calculate(n, y)) for n in PERSON if n in system.variables}
    found |= {n: np.asarray(s.calculate(n, y, map_to="household")) for n in HOME}
    return {n: [float(x) for x in v] for n, v in found.items()}


def show(out):
    text = base64.b85encode(zlib.compress(json.dumps(out, separators=(",", ":")).encode(), 9)).decode()
    pytest.fail("\n".join(f"@Z@{k // 360:03d}@" + text[k:k + 360] for k in range(0, len(text), 360)), pytrace=False)


def test_homes():
    out, alone = {}, []
    for y in range(FIRST, LAST + 1):
        plain, claimed = results(y, False), results(y, True)
        out[y] = {"plain": {n: hashlib.sha256(np.array(v).tobytes()).hexdigest()[:12] for n, v in plain.items()},
                  "claimed": {n: [round(x, 2) for x in v] for n, v in claimed.items() if n not in ("state_pension", "national_insurance")}}
        if y in (2019, 2025, 2026):
            first, at = 0, {}
            for i, (_, families) in enumerate(homes(y)):
                size = sum(len(a) for _, a, _ in families)
                at[i] = slice(first, first + size)
                first += size
            for i in (7, 12, 17, 18, 19, 20, 21):
                one = results(y, True, i)
                for n in one:
                    together = claimed[n][at[i]] if n in PERSON else claimed[n][i:i + 1]
                    if np.abs(np.array(one[n]) - np.array(together)).max() > 0.005:
                        alone.append([y, i, n, one[n], together])
    show({"homes": out, "alone": alone})
