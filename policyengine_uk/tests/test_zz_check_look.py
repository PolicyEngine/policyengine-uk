"""Throwaway: the households named in the description and the issue, in each state of the year."""
import pytest
from policyengine_uk import Simulation

UP = "gov.dwp.universal_credit.standard_allowance.temporary_increase.months"
T = dict(age=40, hours_worked=1820)
OLD = dict(age=70)
CASES = {
    "body": ("WALES", 1400, 0, [dict(T, self_employment_income=2000)]),
    "wales2400": ("WALES", 1500, 0, [dict(T, self_employment_income=2400)]),
    "merton2400": ("MERTON", 1500, 0, [dict(T, self_employment_income=2400)]),
    "westm59cap": ("WESTMINSTER", 0, 26000, [dict(T, age=59, self_employment_income=2000)]),
    "ni53": ("NORTHERN_IRELAND", 0, 0, [dict(T, age=53, self_employment_income=5364)]),
    "wales28": ("WALES", 2848, 4888, [dict(age=28, hours_worked=24 * 52, self_employment_income=500)]),
    "scot": ("SCOTLAND", 1928, 3588, [dict(age=35, hours_worked=1820, self_employment_income=500, pip_dl_category="STANDARD"),
                                       dict(age=44, hours_worked=1820, employment_income=17701, pip_dl_category="STANDARD")]),
    "scot2": ("SCOTLAND", 1928, 3588, [dict(age=35, hours_worked=1820, employment_income=17701, pip_dl_category="STANDARD"),
                                       dict(age=44, hours_worked=1820, self_employment_income=500, pip_dl_category="STANDARD")]),
    "mixmerton": ("MERTON", 1500, 0, [dict(T, age=60, self_employment_income=2400), OLD]),
    "mixwales": ("WALES", 1500, 0, [dict(T, age=60, self_employment_income=2400), OLD]),
    "mixleeds": ("LEEDS", 1500, 0, [dict(T, age=60, self_employment_income=2400), OLD]),
    "mixscot": ("SCOTLAND", 1500, 0, [dict(T, age=60, self_employment_income=2400), OLD]),
    "mixoxford": ("OXFORD", 1500, 0, [dict(T, age=60, self_employment_income=2400), OLD]),
    "leeds": ("LEEDS", 1500, 0, [dict(T, self_employment_income=2400)]),
}
REGION = {"OXFORD": "SOUTH_EAST", "LEEDS": "YORKSHIRE"}


def build(year, case, free=False, uplift=None, family=None, person=None):
    area, bill, rent, people = CASES[case]
    nation = area in ("WALES", "SCOTLAND", "NORTHERN_IRELAND")
    P = {}
    for i, p in enumerate(people):
        P[f"p{i}"] = {k: {year: v} for k, v in {**p, **((person or {}) if i == 0 else {}), "uc_is_in_startup_period": free}.items()}
    home = {"members": list(P), "region": {year: area if nation else REGION.get(area, "LONDON")}, "council_tax": {year: bill},
            "rent": {year: rent}, "tenure_type": {year: "RENT_FROM_COUNCIL" if rent else "OWNED_OUTRIGHT"}}
    if not nation:
        home["local_authority"] = {year: area}
    b = {"members": list(P), "would_claim_uc": {year: True}, **{k: {year: v} for k, v in (family or {}).items()}}
    reform = None if uplift is None else {UP: {f"{year}-01-01.{year}-12-31": uplift}}
    return Simulation(situation={"people": P, "benunits": {"b": b}, "households": {"h": home}}, reform=reform)


def line(tag, sim, year):
    vs = ("universal_credit", "council_tax_benefit", "household_net_income", "northern_ireland_energy_payment")
    out = []
    for v in vs:
        try:
            out.append(f"{float(sim.calculate(v, year, map_to='household')[0]):.2f}")
        except Exception as e:
            out.append(type(e).__name__)
    return f"~~{tag} {year} " + " ".join(out)


def test_look():
    out = []
    CASES["w"] = ("WESTMINSTER", 0, 26000, [dict(T, age=59, self_employment_income=2000)])
    for tenure in ("RENT_PRIVATELY", "RENT_FROM_COUNCIL"):
        for hours in (1820, 1040):
            for free, uplift in ((False, None), (True, 12), (False, 12), (False, 0)):
                sim = Simulation(situation={"people": {"p": {"age": {2021: 59}, "hours_worked": {2021: hours}, "self_employment_income": {2021: 2000}, "uc_is_in_startup_period": {2021: free}}},
                    "benunits": {"b": {"members": ["p"], "would_claim_uc": {2021: True}}},
                    "households": {"h": {"members": ["p"], "region": {2021: "LONDON"}, "local_authority": {2021: "WESTMINSTER"}, "rent": {2021: 26000}, "tenure_type": {2021: tenure}}}},
                    reform=None if uplift is None else {UP: {"2021-01-01.2021-12-31": uplift}})
                out.append(line(f"{tenure}-{hours}-{free}-{uplift}", sim, 2021))
    pytest.fail("\n".join(out), pytrace=False)
