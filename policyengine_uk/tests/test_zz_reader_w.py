"""Throwaway table for a reading of #3291. Not for merging."""
import base64, json, lzma, random
import pytest
from policyengine_uk import Simulation

LATER = "nothing"
CONF = "uc_is_in_pregnancy_or_post_confinement_period"
FACTS = {"lifetime_isa_withdrawals": 0, "lifetime_isa_withdrawals_towards_first_home": 0, "best_start_pregnancy_weeks": 0,
         "best_start_foods_pregnancy_paid_weeks": 0, CONF: False}
OUT = ["lifetime_isa_withdrawal_charge", "best_start_pregnancy_and_baby_payment", "best_start_foods", "universal_credit",
       "scottish_child_payment", "council_tax_benefit", "housing_benefit", "household_net_income"]
REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "SCOTLAND"]
N = 30


def draw(y, later):
    r = random.Random(7700 + y)
    people, units, homes = {}, {}, {}

    def put(value, default=None):
        d = {y: value}
        if later == "nothing" and default is not None:
            d.update({y + 1: default, y + 2: default})
        return d

    for h in range(N):
        members = []
        for f in range(r.choice([1, 1, 1, 2])):
            mine = []
            entered = h % 5 != 0
            carer_ok = r.random() < 0.15
            for a in range(r.choice([1, 2, 2])):
                n = f"p{h}_{f}_{a}"
                kind = r.choice(["se", "se", "emp", "none"])
                people[n] = {
                    "age": {y: r.choice([17, 18, 19, 22, 25, 30, 39, 40, 59, 60, 67])},
                    "self_employment_income": {y: r.choice([-2000, 1, 4000, 9000, 16000, 30000]) if kind == "se" else 0},
                    "employment_income": {y: r.choice([0, 5000, 10000, 18000, 45000]) if kind == "emp" else 0},
                    "hours_worked": {y: r.choice([0, 800, 1900]) if kind != "none" else 0},
                    "savings": {y: 0} if False else {},
                }
                people[n] = {k: v for k, v in people[n].items() if v}
                w = r.choice([0, 0, 1000, 8000, 20000]) if entered else 0
                vals = {"lifetime_isa_withdrawals": w, "lifetime_isa_withdrawals_towards_first_home": r.choice([0, 0, w]),
                        "best_start_pregnancy_weeks": r.choice([0, 24, 25, 30]) if entered and a == 0 else 0,
                        "best_start_foods_pregnancy_paid_weeks": r.choice([0, 0, 16, 28]) if entered and a == 0 else 0,
                        CONF: entered and a == 0 and r.random() < 0.6}
                for k, d in FACTS.items():
                    people[n][k] = put(vals[k], d)
                people[n]["uc_is_in_startup_period"] = {y: r.random() < 0.05}
                mine.append(n)
            for c in range(r.choice([0, 0, 1, 2])):
                n = f"c{h}_{f}_{c}"
                people[n] = {"age": {y: r.choice([0, 2, 4, 8, 13, 15])}, **{k: put(d, d) for k, d in FACTS.items()}, "uc_is_in_startup_period": {y: False},
                             "self_employment_income": {y: 0}, "employment_income": {y: 0}, "hours_worked": {y: 0}}
                mine.append(n)
            units[f"b{h}_{f}"] = {"members": mine, "would_claim_uc": {y: r.random() < 0.9},
                                  "best_start_expected_babies": put(r.choice([1, 1, 2]) if entered else 1, 1)}
            members += mine
        homes[f"h{h}"] = {"members": members, "region": {y: r.choice(REGIONS)}, "council_tax": {y: r.choice([0, 1000, 1800])}, "rent": {y: r.choice([0, 6000, 9600])}}
    return {"people": people, "benunits": units, "households": homes}


def totals(sim, y, extra=()):
    rows = {}
    for year in (y, y + 1, y + 2):
        for o in [*OUT, *extra]:
            v = sim.calculate(o, year, map_to="household")
            rows[f"{year}|{o}"] = [int(round(float(x) * 100)) for x in v]
    return rows


@pytest.mark.parametrize("part", [range(2015, 2022), range(2022, 2029)], ids=["early", "late"])
def test_draw(part):
    out = {}
    for y in part:
        out[y] = totals(Simulation(situation=draw(y, LATER)), y)
        if y in (2018, 2026):
            reform = {"gov.dwp.universal_credit.means_test.reduction_rate": {f"{y}-01-01.2100-12-31": 0.4}}
            out[f"r{y}"] = totals(Simulation(situation=draw(y, LATER), reform=reform), y)
    text = base64.b85encode(lzma.compress(json.dumps(out, separators=(",", ":")).encode(), preset=9)).decode()
    tag = "early" if 2015 in part else "late"
    pytest.fail("\n".join(f"ZZ{tag}{i:03d}~{text[j:j+370]}" for i, j in enumerate(range(0, len(text), 370))), pytrace=False)
