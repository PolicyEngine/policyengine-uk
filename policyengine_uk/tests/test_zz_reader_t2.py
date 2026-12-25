"""Throwaway reader's test: prints a table and fails on purpose. Not for merging."""

import copy
import warnings
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation

warnings.filterwarnings("ignore")
A = {"age": {2025: 30}}
K = {"age": {2025: 8}}
F = {"would_claim_uc": {2025: False}}
C = {"is_couple": {2025: True}}


def ag(x):
    return {"age": {2025: x}}


CASES = {
    "one": ({"a": A}, {"benunits": {"f": F}}),
    "one_noage": ({"a": {}}, {"benunits": {"f": F}}),
    "one_17": ({"a": ag(17)}, {"benunits": {"f": F}}),
    "one_2homes": ({"a": A}, {"benunits": {"f": F}, "households": {"x": {"members": ["a"]}, "y": {}}}),
    "one_hh{}": ({"a": A}, {"benunits": {"f": F}, "households": {}}),
    "one_marked_couple": ({"a": A}, {"benunits": {"f": C}}),
    "one_bu{}": ({"a": A}, {"benunits": {}}),
    "one_None_unit": ({"a": A}, {"benunits": {"f": None}}),
    "one_None_members": ({"a": A}, {"benunits": {"f": {"members": None}}}),
    "one_tuple": ({"a": A}, {"benunits": {"f": {"members": ()}}}),
    "one_intname": ({0: A}, {"benunits": {"f": F}}),
    "one_intname_home": ({0: A}, {"benunits": {"f": F}, "households": {"h": {"members": [0]}}}),
    "one_memberstring": ({"a": A}, {"benunits": {"f": F}, "households": {"h": {"members": "a"}}}),
    "one_unlisted_two_units": ({"a": A}, {"benunits": {"f": {"members": ["a"]}, "g": {}}}),
    "singular_both": ({"a": A}, {"benunit": F, "household": {"council_tax": {2025: 2000}}}),
    "one_axes": ({"a": {**A, "employment_income": {2025: None}}}, {"benunits": {"f": F}, "axes": [[{"name": "employment_income", "min": 0, "max": 20000, "count": 3, "period": 2025}]]}),
    "nomembers_nogroups": ({"a": A}, {}),
    "parent_kid": ({"a": A, "k": K}, {"benunits": {"f": {}}}),
    "parent_kid_npint": ({"a": ag(np.int64(30)), "k": ag(np.int64(8))}, {"benunits": {"f": {}}}),
    "parent_kid_npfloat": ({"a": ag(np.float32(30)), "k": ag(np.float32(8))}, {"benunits": {"f": {}}}),
    "parent_kid_plainage": ({"a": {"age": 30}, "k": {"age": 8}}, {"benunits": {"f": {}}}),
    "parent_kid_kidnoage": ({"a": A, "k": {}}, {"benunits": {"f": {}}}),
    "parent_17": ({"a": A, "k": ag(17)}, {"benunits": {"f": {}}}),
    "parent_18pupil": ({"a": ag(45), "k": ag(18)}, {"benunits": {"f": {}}}),
    "parent_kid_married_flag": ({"a": A, "k": K}, {"benunits": {"f": {"is_married": {2025: True}}}}),
    "parent_kid_axes": ({"a": A, "k": K}, {"benunits": {"f": {}}, "axes": [[{"name": "employment_income", "min": 0, "max": 20000, "count": 2, "period": 2025}]]}),
    "two_kids_only": ({"a": K, "k": K}, {"benunits": {"f": {}}}),
    "couple": ({"a": A, "b": A}, {"benunits": {"f": C}}),
    "couple_plainflag": ({"a": A, "b": A}, {"benunits": {"f": {"is_couple": True}}}),
    "couple_npbool": ({"a": A, "b": A}, {"benunits": {"f": {"is_couple": {2025: np.True_}}}}),
    "couple_int1": ({"a": A, "b": A}, {"benunits": {"f": {"is_couple": {2025: 1}}}}),
    "couple_married_kids": ({"a": A, "b": A, "k": K}, {"benunits": {"f": {"is_married": {2025: True}}}, "household": {}}),
    "couple_married_kid_as_claimant": ({"a": A, "b": A, "k": {**K, "is_claimant_or_partner": {2025: False}}}, {"benunits": {"f": {"is_married": {2025: True}}}}),
    "couple_married_false_couple": ({"a": A, "b": A}, {"benunits": {"f": {"is_married": {2025: True}, "relation_type": {2025: "SINGLE"}}}}),
    "couple_two_years": ({"a": A, "b": A}, {"benunits": {"f": {"is_couple": {2025: True, 2026: False}}}}),
    "couple_kid17": ({"a": A, "b": A, "k": ag(17)}, {"benunits": {"f": C}}),
    "couple_kid18": ({"a": A, "b": A, "k": ag(18)}, {"benunits": {"f": C}}),
    "two_unmarked": ({"a": A, "b": A}, {"benunits": {"f": {}}}),
    "two_unmarked_nobu": ({"a": A, "b": A}, {}),
    "two_unmarked_bu_missing_hh": ({"a": A, "b": A}, {"households": {"h": {"council_tax": {2025: 2000}}}}),
    "two_units_home_empty": ({"a": A, "b": A}, {"benunits": {"x": {"members": ["a"]}, "y": {"members": ["b"]}}, "households": {"h": {"council_tax": {2025: 2000}}}}),
    "two_hh{}": ({"a": A, "b": A}, {"benunits": {"f": C}, "households": {}}),
    "two_partial_home": ({"a": A, "b": A}, {"benunits": {"f": C}, "households": {"h": {"members": ["a"]}}}),
    "three_home_empty": ({"a": A, "b": A, "c": A}, {"households": {"h": {}}}),
}
OUT = ["household_net_income", "universal_credit", "esa_income", "housing_benefit", "child_benefit", "benunit_weight", "household_weight", "income_tax"]


@pytest.mark.parametrize("part", [0, 1])
def test_shapes(part):
    rows = []
    for name, (people, rest) in list(CASES.items())[part::2]:
        d = {"people": copy.deepcopy(people), **copy.deepcopy(rest)}
        before = repr(d)
        try:
            s = Simulation(situation=d)
            bu, hh = s.populations["benunit"], s.populations["household"]
            row = f"bu {dict(zip(bu.ids, bu.nb_persons().tolist()))} hh {dict(zip(hh.ids, hh.nb_persons().tolist()))}"
            for v in ("esa_income", "universal_credit", "household_net_income", "benunit_weight"):
                try:
                    row += f" {v[:3]} {np.round(s.calculate(v, 2025), 2).tolist()}"
                except Exception as e:
                    row += f" {v[:3]} !{type(e).__name__}"
        except Exception as e:
            row = f"!{type(e).__name__} {str(e)[:80]}"
        rows.append(f"E   S {name}: {row}{'' if repr(d) == before else ' INPUT CHANGED'}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def home(r, year, multi):
    pick = lambda *a: a[int(r.integers(0, len(a)))]
    people, bus, ids = {}, {}, []
    for f in range(1 + (multi and r.random() < 0.5)):
        cpl = r.random() < 0.6
        mem = []
        for a in range(1 + cpl):
            people[f"p{f}{a}"] = {"age": int(pick(18, 19, 24, 30, 45, 60, 67, 80)), "employment_income": float(pick(0, 0, 9000, 31000, 130000)), "self_employment_income": float(pick(0, 0, -4000, 6000)), "is_disabled_for_benefits": bool(r.random() < 0.2)}
            mem.append(f"p{f}{a}")
        for c in range(int(pick(0, 1, 3))):
            people[f"c{f}{c}"] = {"age": int(pick(0, 5, 11, 16, 17))}
            mem.append(f"c{f}{c}")
        bus[f"f{f}"] = {"members": mem, "claims_all_entitled_benefits": bool(r.random() < 0.8)}
        if cpl:
            m = pick("is_couple", "is_married", "relation_type")
            bus[f"f{f}"][m] = "COUPLE" if m == "relation_type" else True
        ids += mem
    hh = {"home": {"members": ids, "region": str(pick("LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_WEST")), "rent": float(pick(0, 9000)), "tenure_type": str(pick("RENT_PRIVATELY", "RENT_FROM_COUNCIL")), "council_tax": 1500.0, "savings": float(pick(0, 7000, 20000))}}
    w = lambda g: {k: {a: (b if a == "members" else {year: b}) for a, b in v.items()} for k, v in g.items()}
    return {"people": w(people), "benunits": w(bus), "households": w(hh)}


REF = {"gov.hmrc.child_benefit.amount.eldest": {"2015-01-01.2035-12-31": 50}}


def test_drawn():
    rows, bad, n, crc = [], [], 0, 0
    for i in range(110):
        r = np.random.default_rng(900 + i)
        year = 2015 + i % 16
        d = home(r, year, False)
        kw = {"reform": REF} if i % 7 == 0 else {}
        e = copy.deepcopy(d)
        for g in ("benunits", "households"):
            for u in e[g].values():
                u.pop("members") if i % 2 else u.update(members=[])
        res = []
        for x in (d, e):
            try:
                s = Simulation(situation=x, **kw)
                res.append(np.concatenate([np.asarray(s.calculate(v, year), float) for v in OUT]))
            except Exception as ex:
                res.append(np.array([type(ex).__name__ == "x"], float))
        n += 1
        if len(res[0]) != len(res[1]) or not np.allclose(res[0], res[1], atol=0.005):
            bad.append((i, year, [len(q) for q in res]))
    rows.append(f"E   DRAWN omitted against listed: homes {n} different {len(bad)} {bad[:6]}")
    for year in range(2015, 2031, 3):
        tot, crc = [], 0
        ppl = {"people": {}, "benunits": {}, "households": {}}
        for i in range(60):
            x = home(np.random.default_rng(5000 + 100 * year + i), year, True)
            for g in ppl:
                for k, v in x[g].items():
                    v = dict(v)
                    if "members" in v:
                        v["members"] = [f"{i}{m}" for m in v["members"]]
                    ppl[g][f"{i}{k}"] = v
        s = Simulation(situation=ppl)
        for v in OUT:
            z = np.round(np.asarray(s.calculate(v, year), float), 2)
            crc = zlib.crc32(z.astype(np.float32).tobytes(), crc)
            tot.append(f"{z.sum():.2f}")
        rows.append(f"E   LISTED {year} {crc:08x} {' '.join(tot)}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
