"""Throwaway table for a review: not for merging."""
import datetime
import hashlib
import random

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

VARIABLES = CountryTaxBenefitSystem().variables
PAY_NAME = "domestic_rates_payable" if "domestic_rates_payable" in VARIABLES else "domestic_rates"
ON = {"gov.contrib.abolish_domestic_rates": {"2000-01-01.2100-12-31": True}}


def build(year, homes, reform=None):
    """homes: dicts with region, bill, families (lists of people), and family and home inputs."""
    people, bens, hhs = {}, {}, {}
    for h, home in enumerate(homes):
        hm = []
        for f, fam in enumerate(home["families"]):
            names = [f"p{h}_{f}_{i}" for i in range(len(fam))]
            for n, p in zip(names, fam):
                people[n] = {k: {year: v} for k, v in p.items() if k in VARIABLES}
            bens[f"b{h}_{f}"] = {"members": names, **{k: {year: v} for k, v in home.get("ben", {}).get(f, {}).items() if k in VARIABLES}}
            hm += names
        hhs[f"h{h}"] = {"members": hm, "region": {year: home.get("region", "NORTHERN_IRELAND")},
                        "tenure_type": {year: home.get("tenure", "OWNED_OUTRIGHT")}, "domestic_rates": {year: float(home["bill"])},
                        **{k: {year: v} for k, v in home.get("hh", {}).items() if k in VARIABLES}}
    kw = {"reform": reform} if reform else {}
    return Simulation(situation={"people": people, "benunits": bens, "households": hhs}, **kw)


def draw(rng, year):
    home = dict(region=rng.choice(["NORTHERN_IRELAND"] * 6 + ["WALES", "LONDON", "SCOTLAND"]),
                bill=rng.choice([-80, 0, 600, 1200, 2112, 2400, 3650]), ben={}, hh={}, families=[],
                tenure=rng.choice(["OWNED_OUTRIGHT", "OWNED_WITH_MORTGAGE", "RENT_PRIVATELY"]))
    for f in range(rng.choice([1, 1, 1, 1, 2])):
        kind = rng.choice(["pensioner", "pensioner", "uc", "uc", "uc", "couple", "gapcouple", "worker"])
        ben = {}
        if kind == "pensioner":
            p = dict(age=rng.choice([68, 69, 70, 70, 71, 80]))
            if rng.random() < 0.6:
                born = datetime.date(year - 70, 4, 1) + datetime.timedelta(days=rng.choice([-400, -1, 0, 1, 5, 188, 250, 329, 364, 365, 400]))
                mid = datetime.date(year, 10, 6)
                p = dict(date_of_birth=int(born.strftime("%Y%m%d")), age=mid.year - born.year - ((mid.month, mid.day) < (born.month, born.day)))
            fam = [p]
            if rng.random() < 0.15:
                fam.append(dict(age=rng.choice([10, 17])))
        else:
            pay = float(rng.choice([0, 0, 2400, 9000, 16000, 24000, 32000, 47410, 90000]))
            fam = [dict(age=rng.choice([24, 35, 45]), employment_income=pay)]
            if kind == "couple":
                fam.append(dict(age=33, employment_income=float(rng.choice([0, 0, 12000]))))
            if kind == "gapcouple":
                fam = [dict(age=35, employment_income=pay), dict(age=rng.choice([52, 55, 57]))]
                if rng.random() < 0.4:
                    fam[1]["is_parent"] = fam[0]["is_parent"] = True
            if rng.random() < 0.5:
                fam += [dict(age=a) for a in rng.choice([[3], [10], [10, 12], [1, 5, 9]])]
            ben["would_claim_uc"] = kind != "worker"
            if rng.random() < 0.1:
                ben["would_claim_universal_credit_rate_relief"] = False
        fam[0]["council_tax_benefit_reported"] = float(rng.choice([0] * 8 + [300, -40]))
        if rng.random() < 0.08:
            fam[0].update(housing_benefit_reported=360.0, housing_benefit_report_is_rate_rebate_only=True)
        home["families"].append(fam)
        home["ben"][f] = ben
    if len(home["families"]) == 2 and rng.random() < 0.4:
        s = rng.choice([0.0, 0.25, 1.0])
        home["ben"][0]["share_of_domestic_rates"], home["ben"][1]["share_of_domestic_rates"] = s, 1 - s
        home["shares"] = [s, 1 - s]
    home["hh"]["qualifies_for_domestic_rates_disabled_persons_allowance"] = rng.random() < 0.12
    home["hh"]["would_claim_lone_pensioner_allowance"] = rng.random() < 0.88
    return home


def days_share(born, year):
    b = datetime.date(born // 10000, born // 100 % 100, 1)
    day = datetime.date(b.year + 70, b.month, 1) + datetime.timedelta(days=born % 100 - 1)
    a, z = datetime.date(year, 4, 1), datetime.date(year + 1, 4, 1)
    return min(1, max(0, (z - day).days / (z - a).days))


def dig(x):
    return hashlib.sha256(np.round(np.asarray(x, float), 1).tobytes()).hexdigest()


UC = ["uc_earned_income_before_work_allowance", "uc_work_allowance", "uc_unearned_income", "uc_maximum_amount",
      "universal_credit_pre_benefit_cap", "uc_benefit_cap_reduction_after_floor", "is_uc_entitled", "housing_benefit", "council_tax_benefit"]
OUT = ["household_net_income", "gov_tax", "household_tax", "hbai_household_net_income", "household_benefits"]


def one(year):
    rng = random.Random(52000 + year)
    homes = [draw(rng, year) for _ in range(45)]
    # Simulate each home alone in shape: inputs of one home read as defaults in the others (#3350), so give every input to all.
    for h in homes:
        for f, fam in enumerate(h["families"]):
            for p in fam:
                p.setdefault("date_of_birth", 0)
                p.setdefault("employment_income", 0.0)
    for h in homes:
        for fam in h["families"]:
            for p in fam:
                if not p["date_of_birth"]:
                    del p["date_of_birth"]
    sim = build(year, homes)
    bill = "domestic_rates_payable" if "domestic_rates_payable" in VARIABLES else "domestic_rates"
    got = np.asarray(sim.calculate(bill, year), float)
    out = [np.asarray(sim.calculate(v, year), float) for v in OUT]
    uc = {v: np.asarray(sim.calculate(v, year), float) for v in UC}
    digests = "".join(dig([got[h]])[:3] + dig([o[h] for o in out])[:3] for h in range(len(homes)))
    amb = {}
    roles, adult, parent = (np.asarray(sim.calculate(v, year)) for v in ("is_claimant_or_partner", "is_hbai_adult", "is_parent"))
    b = i = 0
    wrong, worse, notes, moved, kept = 0, 0, [], 0, 0
    for h, home in enumerate(homes):
        gross, fams = float(home["bill"]), home["families"]
        want, ambiguous, relief_total, reported, rebate = gross, False, 0.0, 0.0, 0.0
        ni = home.get("region") == "NORTHERN_IRELAND"
        dpa = 0.25 * max(gross, 0) if home["hh"]["qualifies_for_domestic_rates_disabled_persons_allowance"] else 0
        counted, eligible = [], []
        for f, fam in enumerate(fams):
            idx = range(i, i + len(fam))
            if any(adult[j] and not roles[j] for j in idx) and not any(parent[j] for j in idx):
                ambiguous = True
            i += len(fam)
            ctb, reb = max(uc["council_tax_benefit"][b], 0), sum(p.get("housing_benefit_reported", 0) for p in fam)
            reported, rebate = reported + ctb, rebate + reb
            share = home["shares"][f] if "shares" in home else 1.0 if len(fams) == 1 else 0.0
            if year >= 2018 and uc["is_uc_entitled"][b] and not reb and uc["housing_benefit"][b] <= 0 and home["ben"][f].get("would_claim_universal_credit_rate_relief", True):
                award = uc[UC[4]][b] - uc[UC[5]][b]
                inc = max(uc[UC[0]][b] - uc[UC[1]][b] / 2, 0) + uc[UC[2]][b] + award
                relief = max((max(gross, 0) - dpa) * share - 0.15 * max(inc - uc[UC[3]][b], 0), 0)
                relief_total += max(relief - ctb, 0)
            for p in fam:
                counted.append(p["age"] >= 18)
                eligible.append(days_share(p["date_of_birth"], year) if p.get("date_of_birth") else float(p["age"] >= 70))
            b += 1
        if ni:
            top = max(gross, 0)
            left = max(top - dpa - relief_total - rebate - reported, 0)
            lpa = max([e for k, e in enumerate(eligible) if sum(counted) - counted[k] == 0] + [0]) if home["hh"]["would_claim_lone_pensioner_allowance"] else 0
            want = top - min(dpa + relief_total + rebate + 0.2 * left * lpa, max(top - reported, 0))
            if ambiguous and relief_total > 0:
                want, kept = gross, kept + 1
        moved += abs(got[h] - gross) > 0.02
        if abs(got[h] - want) > 0.06:
            wrong += 1
            w = abs(got[h] - want) > abs(gross - want) + 0.02
            worse += w
            if len(notes) < 2:
                notes.append(f"Y{year} h{h} {'WORSE ' if w else ''}want {want:.2f} got {got[h]:.2f} gross {gross} {fams} {home['ben']} {home['hh']} {home['tenure']}".replace("'", "")[:395])
    return [f"Y{year} D {digests}", f"Y{year} S homes {len(homes)} moved {moved} wrong {wrong} worse {worse} kept {kept}"], notes


@pytest.mark.parametrize("part", [0, 1, 2, 3])
def test_draw(part):
    lines, notes = [], []
    for year in list(range(2015, 2032))[part::4]:
        a, b = one(year)
        lines += a
        notes += b
    pytest.fail("\n".join(lines + notes[:4]), pytrace=False)
