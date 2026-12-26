"""Throwaway."""

import pytest

from policyengine_uk import Simulation


def test_carry():
    o = []
    for weeks in ({2026: 13}, {2026: 13, 2027: -1}, {}):
        b = lambda v: {2026: v, 2027: v}
        p = dict(age=b(40), care_hours=b(35), would_claim_carers_allowance=b(True), carer_additional_people_count=b(1))
        if weeks:
            p["carer_additional_person_weeks"] = weeks
        s = Simulation(situation={"people": {"p": p}, "benunits": {"b": {"members": ["p"]}}, "households": {"h": {"members": ["p"], "country": b("SCOTLAND")}}})
        o.append(f"{weeks}: {[round(float(s.calculate('carer_additional_person_payment', y)[0]), 2) for y in (2026, 2027)]}")
    pytest.fail(" ; ".join(o), pytrace=False)
