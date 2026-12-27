import copy
import os
from pathlib import Path

import yaml

from policyengine_uk import Simulation

HERE = Path(__file__).parent
CASES = HERE / "policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_disregarded_non_dependants.yaml"
CDP = {"cdp_care": 4_000}
ADP = {"adp_daily_living": 4_000}
STU = {"council_tax_liability_disregard_category": "STUDENTS_ETC"}


def home(country, region, area, parent, son, partner=None):
    people = {"parent": {"is_claimant_or_partner": True, **parent}}
    if partner:
        people["partner"] = {"is_claimant_or_partner": True, **partner}
    mine = list(people)
    people["son"] = {"age": 30, **son}
    return dict(people=people, benunits={"a": dict(members=mine, would_claim_uc=False), "b": dict(members=["son"], would_claim_uc=False)},
                households={"h": dict(members=list(people), country=country, region=region, local_authority=area, council_tax=2_000)})


L = ("ENGLAND", "YORKSHIRE", "LEEDS")
EXTRA = {
    "Leeds couple 70 and 18, CDP 1575.60, son 20000": home(*L, {"age": 70}, {"age": 40, "employment_income": 20_000, "weekly_hours": 20}, {"age": 18, "cdp_care": 1_575.60}),
    "Wales couple 70 and 18, CDP 1575.60, son 20000": home("WALES", "WALES", "CARDIFF", {"age": 70}, {"age": 40, "employment_income": 20_000, "weekly_hours": 20}, {"age": 18, "cdp_care": 1_575.60}),
    "Leeds 70 CDP, apprentice entered STUDENTS_ETC": home(*L, {"age": 70, **CDP}, STU),
    "Wales 40 ADP, disregarded son not entered": home("WALES", "WALES", "CARDIFF", {"age": 40, **ADP}, {}),
    "Oxford 40 CDP, language assistant STUDENTS_ETC": home("ENGLAND", "SOUTH_EAST", "OXFORD", {"age": 40, **CDP}, STU),
    "Westminster 40 CDP, son SMI": home("ENGLAND", "LONDON", "WESTMINSTER", {"age": 40, **CDP}, {"council_tax_liability_disregard_category": "SEVERELY_MENTALLY_IMPAIRED"}),
    "Wales 40, ADP stopped in hospital": home("WALES", "WALES", "CARDIFF", {"age": 40, "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay": True}, {}),
    "Leeds 70 no payment, son SMI": home(*L, {"age": 70}, {"council_tax_liability_disregard_category": "SEVERELY_MENTALLY_IMPAIRED"}),
    "Leeds 70 no payment, working carer 45000": home(*L, {"age": 70}, {"has_other_council_tax_discount_disregard": True, "employment_income": 45_000, "weekly_hours": 35}),
}


def test_amounts(capfd):
    rows = [(c["name"], c["period"], c["input"]) for c in yaml.safe_load(CASES.read_text())]
    rows += [(k, 2026, v) for k, v in EXTRA.items()]
    lines = []
    for name, year, situation in rows:
        s = copy.deepcopy(situation)
        for groups in s.values():
            for g in groups.values():
                for k in list(g):
                    if k != "members":
                        v = g[k]
                        g[k] = {year: float(v.replace("_", "")) if isinstance(v, str) and v.replace("_", "").isdigit() else v}
        sim = Simulation(situation=s)
        lines.append(f"@A {float(sim.calculate('council_tax_reduction', year, map_to='household')[0]):9.2f} {year} {name}\n")
    with capfd.disabled():
        os.write(2, ("\n" + "".join(lines)).encode())
