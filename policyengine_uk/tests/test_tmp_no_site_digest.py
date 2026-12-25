"""Throwaway: a fingerprint of results in homes without a site payment."""

import hashlib
import random

import pytest

from policyengine_uk import Simulation

PLACES = [
    ("ENGLAND", "LONDON", "INNER_SOUTH_EAST_LONDON"),
    ("SCOTLAND", "SCOTLAND", "GREATER_GLASGOW"),
    ("WALES", "WALES", "CARDIFF"),
    ("NORTHERN_IRELAND", "NORTHERN_IRELAND", "BELFAST"),
]
VARIABLES = """share_of_household_rent personal_rent benunit_rent uc_eligible_rent
uc_non_dependants_counted uc_non_dep_deductions uc_housing_costs_element universal_credit
housing_benefit_eligible_rent housing_benefit_non_dep_deductions housing_benefit
is_non_dependant_of_household_head pays_rent_to_householder LHA_allowed_bedrooms
housing_benefit_LHA_allowed_bedrooms housing_benefit_shares_accommodation
council_tax_reduction pension_credit is_benefit_unit_non_dependant_for_legacy_benefits
household_net_income""".split()


def test_digest():
    draw = random.Random(1)
    out = []
    for supplied in range(32):
        people, benunits, households = {}, {}, {}
        for h in range(80):
            size = draw.choice([1, 2, 2, 3])
            head = draw.randrange(size)
            rent = draw.choice([0, 5200.39, 7800, 12000.01])
            members = []
            country, region, brma = PLACES[h % 4]
            for f in range(size):
                ages = draw.choice([[42], [72], [42, 40], [72, 71], [45, 20], [42, 8]])
                names = [f"p{h}_{f}_{m}" for m in range(len(ages))]
                for m, (name, age) in enumerate(zip(names, ages)):
                    p = {"age": age, "is_household_head": f == head and m == 0}
                    if supplied & 1:
                        p["is_liable_for_household_rent"] = draw.random() < 0.5
                    if f != head and m == 0 and draw.random() < 0.3:
                        p["rent_paid_as_lodger"] = 3000.57
                        if supplied & 8:
                            p["householder_rent_agreement_type"] = "COMMERCIAL"
                    if age > 16 and draw.random() < 0.3:
                        p["employment_income"] = 9000
                    people[name] = {k: {2026: v} for k, v in p.items()}
                b = {"would_claim_uc": ages[0] < 70, "would_claim_housing_benefit": ages[0] >= 70}
                if supplied & 2:
                    b["benunit_rent"] = draw.choice([0, 2600.13, 5200.39])
                if supplied & 4:
                    b["benunit_is_rent_liable"] = draw.random() < 0.6
                if supplied & 16:
                    b["liable_for_share_of_household_rent"] = draw.random() < 0.5
                benunits[f"b{h}_{f}"] = {"members": names, **{k: {2026: v} for k, v in b.items()}}
                members += names
            tenure = draw.choice(["RENT_PRIVATELY", "RENT_FROM_COUNCIL", "OWNED_OUTRIGHT"])
            facts = dict(country=country, region=region, brma=brma, tenure_type=tenure, rent=rent)
            households[f"h{h}"] = {"members": members, **{k: {2026: v} for k, v in facts.items()}}
        sim = Simulation(situation=dict(people=people, benunits=benunits, households=households))
        digest = hashlib.sha256()
        for v in VARIABLES:
            digest.update(sim.calculate(v, 2026).tobytes())
        out.append(digest.hexdigest()[:4])
    pytest.fail("DIGEST " + "".join(out))
