"""Throwaway reader table: not for merging. Made-up people only."""
import base64
import random
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_zz_join_hand import D, DAY, LAW, age, birthdays, calc

NAMES = ["ni_class_1_employee", "ni_class_2", "ni_class_4", "carers_allowance_earnings", "esa_exempt_work_earnings", "pension_credit_self_employment_deductions", "council_tax_reduction_scotland_self_employment_deductions", "council_tax_reduction_working_age_person_earned_income", "uc_minimum_income_floor_national_insurance", "uc_individual_earned_income"]
PLACE = [("NORTH_WEST", "ENGLAND"), ("SCOTLAND", "SCOTLAND"), ("WALES", "WALES"), ("NORTHERN_IRELAND", "NORTHERN_IRELAND")]


def test_table():
    blob = []
    for y in LAW:
        r = random.Random(99 * y)
        pool = birthdays(y)
        s = {"people": {}, "benunits": {}, "households": {}}
        for i in range(36):
            home = []
            for j in range(1 + (i % 3 == 0)):
                p = {"employment_income": {y: r.choice([0, 0, 9000, 14000, 30000, 60000])}, "self_employment_income": {y: r.choice([-2000, 0, 6800, 13000, 20000, 60000])}}
                if j == 0 and i % 6:
                    b, male = r.choice(pool)
                    p.update(age={y: age(b, D(y, 10, 6))}, date_of_birth={y: int(b.strftime("%Y%m%d"))}, is_male={y: male})
                else:
                    p["age"] = {y: r.choice([30, 45, 60, 75])}
                if i % 6 == 5:
                    p["is_SP_age"] = {y: r.random() < 0.5}
                s["people"][f"p{i}{j}"] = p
                home.append(f"p{i}{j}")
            s["benunits"][f"b{i}"] = {"members": home, "would_claim_uc": {y: i % 2 == 0}, "would_claim_pc": {y: True}}
            s["households"][f"h{i}"] = {"members": home, "region": {y: PLACE[i % 4][0]}, "country": {y: PLACE[i % 4][1]}, "rent": {y: 6000}, "council_tax": {y: 1500}}
        sim = Simulation(situation=s)
        for v in NAMES:
            blob.append(np.round(calc(sim, v, y) * 100).astype("<i4"))
        blob.append(np.round(calc(sim, "household_net_income", y) * 100).astype("<i4"))
    raw = np.concatenate(blob).astype("<i4")
    planes = raw.view("u1").reshape(-1, 4).T.tobytes()
    t = base64.b64encode(zlib.compress(planes, 9)).decode()
    pytest.fail("TABLE\n" + "\n".join("B64 " + t[i : i + 370] for i in range(0, len(t), 370)))
