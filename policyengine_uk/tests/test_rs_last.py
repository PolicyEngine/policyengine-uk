"""Throwaway: the last homes of a second reading."""
import numpy as np
from policyengine_uk.tests.rs_oracle_tool import *
from policyengine_uk.tests.test_rs_whole import A, AA, B, BODY, build

PIP = {"pip_dl_category": "STANDARD", "age": 40}
CA, CSP, UC = ({k: True} for k in ("receives_carers_allowance", "receives_carer_support_payment", "has_uc_award_with_carer_element"))
P = {**A, CS: True}
O = "OWNED_OUTRIGHT"


def both(homes, year):
    r = []
    for old in (True, False):
        sim = build(homes, year)
        if old:
            sim.set_input(PREM, year, np.asarray(sim.calculate(OLD, year)))
        r.append([[round(float(x), 2) for x in np.asarray(sim.calculate(v, year))] for v in (PREM, "council_tax_reduction")])
    return r + [np.asarray(sim.calculate(CF, year)).astype(int).tolist(), np.asarray(sim.calculate("is_couple", year)).astype(int).tolist()]


def test_last():
    young = {"age": 62, "state_pension": 0}
    rows = [
        ("two residents CA+CSP", "WALES", 2026, [[P, B], [{**PIP, **CA}], [{**PIP, **CSP}]]),
        ("two residents CSP+CSP", "WALES", 2026, [[P, B], [{**PIP, **CSP}], [{**PIP, **CSP}]]),
        ("two residents CA+CA", "WALES", 2026, [[P, B], [{**PIP, **CA}], [{**PIP, **CA}]]),
        ("two residents CSP+UC same", "ENGLAND", 2023, [[P, B], [{**PIP, **CSP}], [{**PIP, **UC}]]),
        ("mixed age, young patient", "ENGLAND", 2026, [[{**AA, "age": 70}, {**young, PS: True}]]),
        ("mixed age, old patient", "ENGLAND", 2026, [[{"age": 70, AS: True}, {**young, "pip_dl_category": "STANDARD"}]]),
        ("mixed age, both paid", "WALES", 2026, [[{**AA, "age": 70, CS: True}, {**young, "pip_dl_category": "STANDARD"}]]),
        ("25 in family, ADP", "WALES", 2026, [[*BODY, {"age": 25, "adp_daily_living": 4000}]]),
        ("25 in family, ADP", "ENGLAND", 2026, [[*BODY, {"age": 25, "adp_daily_living": 4000}]]),
        ("25 in family, nothing", "ENGLAND", 2026, [[*BODY, {"age": 25}]]),
        ("16 in family, CDP", "ENGLAND", 2026, [[*BODY, {"age": 16, "has_middle_or_higher_cdp_care_award": True}]]),
        ("16 in family, nothing", "SCOTLAND", 2026, [[*BODY, {"age": 16}]]),
        ("blind patient", "ENGLAND", 2026, [[A, {"age": 78, "is_blind": True, AS: True}]]),
        ("blind patient, both carers", "ENGLAND", 2026, [[{**A, CF: False}, {"age": 78, "is_blind": True, AS: True, CS: True, CF: False}]]),
        ("resident of 88", "SCOTLAND", 2026, [[{**A, "adp_daily_living": 0}, {"age": 77, "has_middle_or_higher_cdp_care_award": True, AS: True}], [{**AA, "age": 88}]]),
        ("no resident", "SCOTLAND", 2026, [[{**A, "adp_daily_living": 0}, {"age": 77, "has_middle_or_higher_cdp_care_award": True, AS: True}]]),
    ]
    out = [(n, c, y, both([(c, f, O)], y)) for n, c, y, f in rows]
    named = ("ENGLAND", [[{**P, CF: False}, {**B, CF: True}]], O)
    free = ("ENGLAND", [[P, B], [{**PIP, **CA}]], O)
    out += [("only the first names", both([named, free], 2026)), ("free alone", both([free], 2026))]
    raise AssertionError("\n".join("@@ " + str(x) for x in out))
