"""Throwaway reading aid: hashes results of homes without a purchase entry."""

import base64
import hashlib
import json
import random
import time
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation

START = time.time()
OUT = [
    "household_net_income", "gov_balance", "gov_tax", "income_tax", "national_insurance",
    "universal_credit", "council_tax_reduction", "stamp_duty_land_tax",
    "land_and_buildings_transaction_tax", "land_transaction_tax",
    "lifetime_isa_withdrawal_charge", "hbai_household_net_income", "pension_credit",
]  # fmt: skip
REFORM = {
    "gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2024-01-01.2100-12-31": 11_000},
    "gov.hmrc.stamp_duty.residential.purchase_charged_on_whole_price": {"2020-01-01.2100-12-31": True},
}  # fmt: skip


def show(tag, data):
    blob = base64.b85encode(zlib.compress(json.dumps(data, separators=(",", ":")).encode(), 9)).decode()
    lines = [blob[i : i + 370] for i in range(0, len(blob), 370)]
    pytest.fail("\n" + "\n".join(f"ZZ {tag} {i} {len(lines)} {x}" for i, x in enumerate(lines)), pytrace=False)


def digest(sim, years):
    out = {}
    for y in years:
        h, total = hashlib.sha256(), 0.0
        for v in OUT:
            x = np.asarray(sim.calculate(v, y))
            h.update(v.encode() + x.dtype.str.encode() + x.tobytes())
            total += float(x.astype(float).sum())
        out[y] = [h.hexdigest()[:10], round(total, 2)]
    return out


def draw(rng, homes):
    people, units, houses = {}, {}, {}
    for i in range(homes):
        start = rng.randint(2015, 2027)
        members = []
        for f in range(rng.choice([1, 1, 2])):
            adults = rng.choice([1, 2])
            unit = []
            for a in range(adults + rng.choice([0, 0, 1, 2])):
                pid = f"p{i}_{f}_{a}"
                p = {"age": {start: rng.randint(18, 85) if a < adults else rng.randint(0, 15)}}
                if a < adults:
                    p["employment_income"] = {
                        rng.choice([str(start), f"year:{start}:3", str(start + 2)]): rng.choice([0, 9_000, 12_570, 31_000.55, 130_000])
                    }  # fmt: skip
                    if rng.random() < 0.3:
                        p["self_employment_income"] = {start: rng.choice([-8_000, 0, 14_000])}
                    if rng.random() < 0.3:
                        p["savings_interest_income"] = {start: rng.choice([0, 500, 9_000])}
                    if rng.random() < 0.2:
                        p["private_pension_income"] = {start: 11_000}
                    if rng.random() < 0.2:
                        p["lifetime_isa_payments"] = {start: 4_000}
                people[pid] = p
                unit.append(pid)
            units[f"b{i}_{f}"] = {"members": unit}
            members += unit
        house = {
            "members": members,
            "region": {start: rng.choice(["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_WEST"])},
            "rent": {start: rng.choice([0, 6_000, 12_000])},
            "council_tax": rng.choice([0, 1_800]),
            "savings": {start: rng.choice([0, 7_000, 20_000])},
            "main_residence_value": {start: rng.choice([0, 240_000, 600_000])},
        }  # fmt: skip
        if rng.random() < 0.3:
            # A price entered directly keeps its old behaviour.
            house["main_residential_property_purchased"] = {
                rng.choice([str(start), f"year:{start}:2", f"{start}-06"]): 260_000.01
            }
        houses[f"h{i}"] = house
    return {"people": people, "benunits": units, "households": houses}


@pytest.mark.parametrize("part", range(4))
def test_plain(part):
    out = {}
    for n in range(5):
        if time.time() - START > 840:
            break
        rng = random.Random(9000 + 10 * part + n)
        situation = draw(rng, 15)
        years = list(range(2015, 2031))
        sim = Simulation(situation=situation)
        out[f"{n} base"] = digest(sim, years if n % 2 else years[::-1])
        few = [2019, 2025, 2026, 2030]
        ref = Simulation(situation=situation, reform=REFORM)
        out[f"{n} reform"] = digest(ref, few)
        out[f"{n} baseline"] = digest(ref.baseline, few)
        count = len(situation["people"])
        for label, copy in (("branch", sim.get_branch("x")), ("clone", sim.clone()), ("self", sim)):
            copy.set_input("employment_income", 2026, np.arange(count) * 1_000.0)
            copy.set_input("main_residential_property_purchased", 2027, np.arange(15) * 50_000.0)
            out[f"{n} edit {label}"] = digest(copy, [2025, 2026, 2027, 2028])
        axis = [[dict(name="employment_income", period=2026, count=4, min=0, max=90_000, index=0)]]
        out[f"{n} axis"] = digest(Simulation(situation={**situation, "axes": axis}), [2025, 2026, 2028])
        frame = sim.to_input_dataframe()
        out[f"{n} export"] = hashlib.sha256(frame.to_csv().encode()).hexdigest()[:10]
    show(f"plain{part}", out)
