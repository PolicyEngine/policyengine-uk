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
    for case in CASES:
        for year in (2020, 2021):
            out.append(line(case, build(year, case), year))
            out.append(line(case + ":free", build(year, case, True, None if year == 2020 else 12), year))
        out.append(line(case + ":floor+up", build(2021, case, False, 12), 2021))
        out.append(line(case + ":floor", build(2021, case, False, 0), 2021))
    out.append(line("entered6000", build(2020, "body", person={"uc_individual_earned_income": 6000}), 2020))
    out.append(line("uc_award1000wales", build(2021, "wales2400", family={"universal_credit": 1000}), 2021))
    out.append(line("uc_award0wales", build(2021, "wales2400", family={"universal_credit": 0}), 2021))
    out.append(line("uc_award1000wales20", build(2020, "wales2400", family={"universal_credit": 1000}), 2020))
    out.append(line("noclaimuc", build(2021, "wales2400", family={"would_claim_uc": False}), 2021))
    out.append(line("noclaimctr", build(2021, "wales2400", family={"would_claim_council_tax_reduction": False}), 2021))
    out.append(line("deductions", build(2021, "wales2400", family={"uc_deductions": 300}), 2021))
    out.append(line("deductions", build(2020, "wales2400", family={"uc_deductions": 300}), 2020))
    pytest.fail("\n".join(out), pytrace=False)
