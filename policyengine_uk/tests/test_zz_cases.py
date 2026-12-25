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
    # Wales today: residents whose carers are on Carer Support Payment.
    two = [{**res, SAYS: CSP}, {**res, SAYS: CSP, "receives_carers_allowance": True}]
    one = [{**res, SAYS: CSP}, {"age": 40, "is_blind": True, "receives_carers_allowance": True}]
    plain = [res, {**res, "receives_carers_allowance": True}]
    blind = {"age": 80, "is_blind": True, "aa_category": "NONE", AS: True, "state_pension": 14000}
    for label, r in (("both say CSP", two), ("one says CSP", one), ("nothing said", plain)):
        show("couple, carer stopped; " + label, [("WALES", [pair(14000, {CS: True}), r])], 2026)
        show("blind patient, AA and carer stopped; " + label, [("WALES", [[{**blind, CS: True}, pair(14000)[1]], r])], 2026)
        show("blind patient, AA stopped; " + label, [("WALES", [[blind, pair(14000)[1]], r])], 2026)
        show("England 2024 carer stopped; " + label, [("ENGLAND", [pair(14000, {CS: True}), r])], 2024)
    # Years before the schemes.
    for y in (2010, 2012, 2013, 2014, 2030):
        show("early or late year", [(n, [pair(9000, {CS: True})]) for n in G], y)
        show("early or late year, no stay", [(n, [pair(9000)]) for n in G], y)
    # Reforms.
    base = "gov.local_authorities.council_tax_reduction.pensioners.severe_disability_premium_counts_uc_carer_element."
    h = [(n, [pair(14000, {CS: True, SAYS: UC})]) for n in G]
    show("no reform", h, 2026)
    show("England's element off", h, 2026, reform={base + "england": {"2026-01-01.2026-12-31": False}})
    show("rate 100", h, 2026, reform={"gov.dwp.disability_premia.severe_single": {"2026-01-01.2026-12-31": 100}})
    # One home names a carer, the other doesn't.
    a = ("ENGLAND", [pair(14000, {CS: True, NAMED: False}, {NAMED: True})])
    b = ("ENGLAND", [pair(14000, {CS: True}), [{**res, "receives_carers_allowance": True}]])
    show("named home alone", [a], 2026)
    show("unnamed home alone", [b], 2026)
    show("both together", [a, b], 2026)
    # Money at the edges.
    show("nothing at all", [(n, [pair(0, {CS: True})]) for n in G], 2026)
    show("negative self-employment", [(n, [pair(14000, {CS: True, "self_employment_income": -5000})]) for n in G], 2026)
    # Young person of the family on Adult Disability Payment only.
    kid = {"age": 18, "adp_daily_living": 4000, "is_child_or_qualifying_young_person_for_child_benefit": True}
    show("own young person on ADP", [(n, [[*pair(14000, {CS: True}), kid]]) for n in G], 2026)
    show("resident on ADP", [(n, [pair(14000, {CS: True}), [{"age": 18, "adp_daily_living": 4000}]]) for n in G], 2026)
