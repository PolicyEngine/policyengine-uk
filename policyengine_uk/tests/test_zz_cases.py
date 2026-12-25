import warnings

import pytest

from policyengine_uk import Simulation


class Tally(UserWarning):
    pass


P = "council_tax_reduction_pensioner_severe_disability_premium"
M = "pension_age_severe_disability_premium"
CS = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
AS = "would_receive_aa_or_dla_care_but_for_hospital_stay"
SAYS = "carer_benefit_for_caring_for_this_person"
NAMED = "is_cared_for_by_carer_benefit_recipient"
UC, CA, CSP = "UNIVERSAL_CREDIT_CARER_ELEMENT", "CARERS_ALLOWANCE", "CARER_SUPPORT_PAYMENT"



def sim(homes, y, reform=None, **home):
    """homes: (nation, [unit, unit...]) with each unit a list of facts."""
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, (n, units) in enumerate(homes):
        names = []
        for u, unit in enumerate(units):
            here = [f"p{h}_{u}_{i}" for i in range(len(unit))]
            names += here
            for name, f in zip(here, unit):
                s["people"][name] = {k: {y: v} for k, v in f.items()}
            s["benunits"][f"b{h}_{u}"] = {"members": here, **({"would_claim_uc": {y: False}} if u else {})}
        s["households"][f"h{h}"] = {"members": names, "country": {y: n}, "region": {y: "SOUTH_EAST" if n == "ENGLAND" else n}, "council_tax": {y: 2000}, "savings": {y: 0}, "tenure_type": {y: "OWNED_OUTRIGHT"}, **{k: {y: v} for k, v in home.items()}}
    return Simulation(situation=s, reform=reform), list(s["benunits"])


def show(label, homes, y, **k):
    try:
        x, b = sim(homes, y, **k)
        got = {}
        for v in (P, M):
            a = dict(zip(b, x.calculate(v, y)))
            got[v] = [round(float(a[f"b{h}_0"]), 2) for h in range(len(homes))]
        ctr = [round(float(c), 2) for c in x.calculate("council_tax_reduction", y)]
        warnings.warn(f"CASE {label} {y}: new {got[P]} main {got[M]} CTR {ctr}", Tally)
    except Exception as e:
        warnings.warn(f"CASE {label} {y}: {type(e).__name__} {str(e)[:200]}", Tally)


def test_cases():
    G = ("ENGLAND", "SCOTLAND", "WALES")

    def pair(pension, a=(), b=()):
        x = {"aa_category": "HIGHER", "state_pension": pension}
        return [{**x, "age": 80, **dict(a)}, {**x, "age": 78, **dict(b)}]

    res = {"age": 40, "dla_sc_category": "HIGHER"}
    for y in (2015, 2016, 2017):
        show("review 1", [(n, [pair(11000, {CS: True, SAYS: CA}), [{**res, "has_uc_award_with_carer_element": True}]]) for n in G], y)
        show("review 2", [(n, [pair(14000, {CS: True, SAYS: UC})]) for n in G], y)
        show("element, not stated", [(n, [pair(14000, {CS: True})]) for n in G], y)
    five = [{**res, NAMED: True, "receives_carers_allowance": True} for _ in range(3)]
    for y in (2024, 2026):
        n = "WALES" if y == 2026 else "ENGLAND"
        show("five named carers", [(n, [[{"age": 80, "state_pension": 14000, "pip_dl_category": "STANDARD", NAMED: True, "receives_carers_allowance": True}, {"age": 78, "state_pension": 14000, "aa_category": "HIGHER", NAMED: True, "receives_carer_support_payment": True}], *[[r] for r in five]])], y)
