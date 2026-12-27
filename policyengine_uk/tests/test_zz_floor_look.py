"""Throwaway: the description's household."""
import pytest
from policyengine_uk import Simulation


def test_look():
    out = []
    for year in (2020, 2021):
        for area, profit, bill in [("WALES", 2000, 1400), ("WALES", 2400, 1500), ("MERTON", 2000, 1400), ("NEWHAM", 2000, 1400), ("WESTMINSTER", 2000, 1400), ("KINGSTON_UPON_THAMES", 2000, 1400), ("OXFORD", 2000, 1400), ("SCOTLAND", 2000, 1400)]:
            home = {"members": ["w"], "council_tax": {year: bill}, "tenure_type": {year: "OWNED_OUTRIGHT"},
                    "region": {year: area if area in ("WALES", "SCOTLAND") else "LONDON" if area != "OXFORD" else "SOUTH_EAST"}}
            if area not in ("WALES", "SCOTLAND"):
                home["local_authority"] = {year: area}
            sim = Simulation(situation={
                "people": {"w": {"age": {year: 40}, "hours_worked": {year: 1820}, "self_employment_income": {year: profit}}},
                "benunits": {"f": {"members": ["w"], "would_claim_uc": {year: True}}}, "households": {"h": home}})
            out.append(f"~~{year} {area} {profit} {bill} " + " ".join(f"{v}={float(sim.calculate(v, year)[0]):.2f}" for v in ("universal_credit", "council_tax_benefit", "household_net_income")))
    pytest.fail("\n".join(out), pytrace=False)
