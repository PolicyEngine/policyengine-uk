"""Throwaway table: homes with members left out or listed, on two commits."""
import base64, hashlib, json, random
import numpy as np
import pytest
from policyengine_uk import Simulation
Y = 2025
V = ["universal_credit", "esa_income", "housing_benefit", "child_benefit", "income_tax", "benunit_weight", "household_weight", "household_net_income"]
def P(a=None, **k):
    d = {} if a is None else {"age": {Y: a}}
    return {**d, **{n: (v if isinstance(v, dict) else {Y: v}) for n, v in k.items()}}
def show(sit, year=Y):
    try:
        s = Simulation(situation=sit); o = []
        for g in ("benunit", "household"):
            o.append(g[0] + str(s.populations[g].nb_persons().tolist()))
        for v in V:
            try:
                x = np.asarray(s.calculate(v, year), float); o.append(v.split("_")[0][:5] + "=" + ("/".join(f"{q:.2f}" for q in x.tolist()) if len(x) < 5 else f"{x.sum():.2f}"))
            except Exception as e: o.append(v[:5] + "!" + type(e).__name__)
        return " ".join(o)
    except Exception as e:
        return type(e).__name__ + ": " + str(e)[:110].replace("\n", " ")
ED = dict(current_education="UPPER_SECONDARY")
F = {"family": {}}
def fam(**k): return {"family": {n: {Y: v} for n, v in k.items()}}
CASES = {
 "couple 30/30, no marker": ({"a": P(30), "b": P(30)}, F, None),
 "couple 30/30, no benunits key": ({"a": P(30), "b": P(30)}, None, None),
 "couple is_couple True": ({"a": P(30), "b": P(30)}, fam(is_couple=True), None),
 "couple is_couple np.True_": ({"a": P(30), "b": P(30)}, fam(is_couple=np.True_), None),
 "couple is_couple 1": ({"a": P(30), "b": P(30)}, fam(is_couple=1), None),
 "couple is_married np.True_": ({"a": P(30), "b": P(30)}, fam(is_married=np.True_), None),
 "couple relation_type 'couple' member": ({"a": P(30), "b": P(30)}, fam(relation_type="COUPLE"), None),
 "couple both claimant_or_partner": ({"a": P(30, is_claimant_or_partner=True), "b": P(30, is_claimant_or_partner=True)}, F, None),
 "couple is_benunit_head": ({"a": P(30, is_benunit_head=True), "b": P(30, is_benunit_head=False)}, F, None),
 "couple + child 5, no marker": ({"a": P(35), "b": P(33), "c": P(5)}, F, None),
 "couple + child 5, is_parent": ({"a": P(35, is_parent=True), "b": P(33, is_parent=True), "c": P(5)}, F, None),
 "couple 40/40 dividends, no marker": ({"a": P(40, employment_income=20_000), "b": P(40)}, F, None),
 "lone parent 40 + child 8": ({"a": P(40), "c": P(8)}, F, None),
 "lone parent 40 + child 8, np.int64 ages": ({"a": P(np.int64(40)), "c": P(np.int64(8))}, F, None),
 "lone parent 40 + child 8, np.float32 ages": ({"a": P(np.float32(40)), "c": P(np.float32(8))}, F, None),
 "lone parent 40 + child 8, np.float64 ages": ({"a": P(np.float64(40)), "c": P(np.float64(8))}, F, None),
 "lone parent 40 + pupil 18": ({"a": P(40), "c": P(18, **ED)}, F, None),
 "lone parent 40 + pupil 19 + child 8": ({"a": P(40), "c": P(19, **ED), "d": P(8)}, F, None),
 "lone parent 40 + child 17 turning 18": ({"a": P(40), "c": P({2025: 17, 2026: 18}, **ED)}, F, None),
 "lone parent age text + child": ({"a": P("40"), "c": P("8")}, F, None),
 "lone parent no age + child 8": ({"a": P(), "c": P(8)}, F, None),
 "lone parent birth date only + child 8": ({"a": P(date_of_birth=19850501), "c": P(8)}, F, None),
 "lone parent 40 rent, family would_claim False": ({"a": P(np.int64(40)), "c": P(np.int64(8))}, fam(would_claim_uc=False), None),
 "couple would_claim_uc False": ({"a": P(30), "b": P(30)}, fam(would_claim_uc=False), None),
 "couple benunit_rent": ({"a": P(30), "b": P(30)}, fam(would_claim_child_benefit=False), {"home": {"rent": {Y: 6000}, "tenure_type": {Y: "RENT_FROM_COUNCIL"}}}),
 "three generations": ({"a": P(70), "b": P(40), "c": P(8)}, F, None),
 "couple both empty": ({"a": P(30), "b": P(30)}, F, {"home": {}}),
 "couple home listed": ({"a": P(30), "b": P(30)}, F, {"home": {"members": ["a", "b"]}}),
 "two homes": ({"a": P(55), "b": P(25, employment_income=40_000)}, F, {"h1": {"members": ["a"]}, "h2": {"members": ["b"]}}),
 "one home lists one": ({"a": P(30), "b": P(30)}, F, {"home": {"members": ["a"]}}),
 "homes {}": ({"a": P(30), "b": P(30)}, F, {}),
 "home empty 2 adults, units listed": ({"a": P(30), "b": P(30)}, {"x": {"members": ["a"]}, "y": {"members": ["b"]}}, {"home": {}}),
 "single 30": ({"a": P(30)}, F, {"home": {}}),
 "single 17": ({"a": P(17)}, F, None),
 "single no age, homes {}": ({"a": P()}, F, {}),
 "unit 1, people 1 and 2": ({1: P(30), 2: P(30)}, {1: {}}, None),
 "unit 1, people 1 and 2, no claim": ({1: P(30), 2: P(30)}, {1: {"would_claim_uc": {Y: False}}}, None),
 "unit '1', people 1 and 2, no claim": ({1: P(30), 2: P(30)}, {"1": {"would_claim_uc": {Y: False}}}, None),
 "unit 1, people '1' (40) and '2' (8 np)": ({"1": P(40), "2": P(np.int64(8))}, {1: {}}, None),
}
def test_cases():
    T = []
    for n, (p, b, h) in CASES.items():
        s = {"people": p}
        if b is not None: s["benunits"] = b
        if h is not None: s["households"] = h
        T.append(n + " || " + show(s))
    pytest.fail("\n".join(T), pytrace=False)
def test_axes():
    T = []
    ax = [[{"name": "employment_income", "min": 0, "max": 30_000, "count": 3, "period": str(Y)}]]
    for n, b in (("no marker", F), ("is_couple", fam(is_couple=True)), ("omitted", None)):
        s = {"people": {"a": P(30), "b": P(30)}, "axes": ax}
        if b is not None: s["benunits"] = b
        T.append("AXES " + n + " || " + show(s))
    pytest.fail("\n".join(T), pytrace=False)
