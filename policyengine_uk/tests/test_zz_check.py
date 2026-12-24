import numpy as np
import pytest

from policyengine_uk import Simulation

NAME = "council_tax_reduction_pensioner_severe_disability_premium"
AA = "would_receive_aa_or_dla_care_but_for_hospital_stay"
MOD = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"
CAR = "would_be_cared_for_by_carer_benefit_recipient_but_for_hospital_stay"
CARED = "is_cared_for_by_carer_benefit_recipient"
WHICH = "disability_benefit_stopped_by_hospital_stay"
CB = "carer_benefit_for_caring_for_this_person"
RATE = {2022: 69.40, 2023: 76.40, 2024: 81.50, 2025: 82.90, 2026: 86.05}
START = {"adp": 2023, "padp": 2025, "sadla": 2026, "csp": 2025}
STATED = {
    "NOT_STATED": None,
    "PERSONAL_INDEPENDENCE_PAYMENT": "pip",
    "ADULT_DISABILITY_PAYMENT": "adp",
    "PENSION_AGE_DISABILITY_PAYMENT": "padp",
    "SCOTTISH_ADULT_DISABILITY_LIVING_ALLOWANCE": "sadla",
}
CSTATED = {
    "NOT_STATED": None,
    "CARERS_ALLOWANCE": "ca",
    "UNIVERSAL_CREDIT_CARER_ELEMENT": "uc",
    "CARER_SUPPORT_PAYMENT": "csp",
}


def listed(k, nation, y):
    if k is None or k not in START:
        return True
    return nation == "SCOTLAND" or (nation == "ENGLAND" and y >= START[k])


def pays(kind, nation, y, partner):
    if kind == "none":
        return False
    if kind == "cdp":
        return nation == "SCOTLAND" and partner
    return listed(kind, nation, y)


@pytest.mark.parametrize("supplied", [False, True, "mixed"])
@pytest.mark.parametrize("y", [2022, 2023, 2025, 2026])
def test_oracle(y, supplied):
    rng = np.random.default_rng(100 * y + (7 if supplied == "mixed" else supplied))
    mode = supplied
    s = {"people": {}, "benunits": {}, "households": {}}
    homes = []
    for h in range(2000):
        nation = str(rng.choice(["ENGLAND", "SCOTLAND", "WALES"]))
        young = nation == "SCOTLAND" and rng.random() < 0.3
        n = 2 + int(rng.choice([0, 0, 1, 2]))
        people = []
        supplied = rng.random() < 0.5 if mode == "mixed" else mode
        for i in range(n):
            res = i >= 2
            yy = young and i == 1
            kind = str(
                rng.choice(["none", "aa", "pip", "adp"], p=[0.25, 0.4, 0.2, 0.15])
            )
            if (yy and rng.random() < 0.7) or (res and rng.random() < 0.1):
                kind = "cdp"
            if kind == "pip" and nation == "SCOTLAND" and y >= 2026:
                kind = "adp"  # The model pays no PIP in Scotland by then.
            stop = kind == "none" and rng.random() < 0.8
            aa = bool(stop and rng.random() < 0.4)
            mod = bool(stop and not aa)
            p = {
                "age": 18 if yy else int(rng.integers(68, 90)) if not res else int(rng.integers(18, 60)),
                "is_blind": bool(res and rng.random() < 0.1),
                AA: aa,
                MOD: mod,
                WHICH: str(rng.choice(list(STATED))),
                CAR: bool(not res and rng.random() < 0.35),
                CB: str(rng.choice(list(CSTATED))),
                "aa_category": "HIGHER" if kind == "aa" else "NONE",
                "pip_dl_category": "STANDARD" if kind == "pip" else "NONE",
                "adp_daily_living": 4000 if kind == "adp" else 0,
                "has_middle_or_higher_cdp_care_award": kind == "cdp",
                "receives_carers_allowance": bool(res and rng.random() < 0.3),
                "receives_carer_support_payment": bool(res and rng.random() < 0.4),
                "has_uc_award_with_carer_element": bool(res and rng.random() < 0.15),
                "is_claimant_or_partner": True,
            }
            if supplied:
                p[CARED] = bool(not res and rng.random() < 0.6)
            people.append((p, kind))
        names = [f"p{h}_{i}" for i in range(n)]
        for nm, (p, _) in zip(names, people):
            s["people"][nm] = {a: {y: b} for a, b in p.items()}
        s["benunits"][f"b{h}"] = {"members": names[:2], "would_claim_uc": {y: False}}
        for r in names[2:]:
            s["benunits"][f"r{r}"] = {"members": [r], "would_claim_uc": {y: False}}
        s["households"][f"h{h}"] = {
            "members": names,
            "country": {y: nation},
            "region": {y: "SOUTH_EAST" if nation == "ENGLAND" else nation},
        }
        homes.append((nation, people))
    sim = Simulation(situation=s)
    units = {u: i for i, u in enumerate(s["benunits"])}
    ppl = {u: i for i, u in enumerate(s["people"])}
    got = np.asarray(sim.calculate(NAME, y))
    base = np.asarray(sim.calculate("pension_age_severe_disability_premium", y))
    pen = np.asarray(sim.calculate("council_tax_reduction_pensioner", y))
    severe = np.asarray(sim.calculate("is_severely_disabled_for_carers_allowance", y))
    bad, reached, seen = [], 0, {}
    for h, (nation, people) in enumerate(homes):
        u = units[f"b{h}"]
        assert pen[u]
        c = people[:2]
        ded = [
            p[AA] or (p[MOD] and listed(STATED[p[WHICH]], nation, y)) for p, _ in c
        ]

        def ok(a):
            b = 1 - a
            return (
                c[a][0]["age"] > 60
                and (ded[a] or pays(c[a][1], nation, y, False))
                and (ded[b] or pays(c[b][1], nation, y, True))
            )

        qualifies = ok(0) or ok(1)
        cl = [CSTATED[p[CB]] for p, _ in c]
        stopc = [p[CAR] and listed(k, nation, y) for (p, _), k in zip(c, cl)]
        if not (qualifies and (any(ded) or any(stopc))):
            expected = base[u]
        else:
            reached += 1
            bar = any(
                not pays(k, nation, y, False) and not p["is_blind"]
                for p, k in people[2:]
            )
            nl = nu = 0
            for p, _ in people[2:]:
                a = p["receives_carers_allowance"] or p["has_uc_award_with_carer_element"]
                b = p["receives_carer_support_payment"]
                good = a or (b and listed("csp", nation, y))
                nl += good
                nu += b and not good
            if CARED in people[0][0]:
                t = [
                    i for i in range(2)
                    if c[i][0][CARED] and not c[i][0][CAR] and listed(cl[i], nation, y)
                ]
                ns = [i for i in t if cl[i] is None]
                paid = len(t) - min(nu, len(t) - min(nl, len(t)), len(ns))
            else:
                t = [
                    i for i in range(2)
                    if severe[ppl[f"p{h}_{i}"]] and not c[i][0][CAR] and listed(cl[i], nation, y)
                ]
                paid = min(len(t), nl)
            expected = 0 if bar or sum(stopc) + paid == 2 else RATE[y] * 52
            key = (nation, expected > 0)
            seen[key] = seen.get(key, 0) + 1
        if abs(got[u] - expected) > 0.02:
            bad.append((h, nation, float(got[u]), float(expected), people, base[u]))
    if bad:
        from collections import Counter

        short = {AA: "AA!", MOD: "MOD!", CAR: "CAR!", CARED: "NAMED", WHICH: "which", CB: "cb"}
        lines = [f"{len(bad)} bad", str(Counter((b[1], b[2] > 0, len(b[4]), "+".join(sorted(k for _, k in b[4][:2]))) for b in bad))[:380]]
        watch = ("receives_severe_disability_premium_qualifying_benefit", "council_tax_reduction_liable_person", "is_claimant_or_partner", "is_severely_disabled_for_carers_allowance", "receives_carer_benefit", CARED)
        seen_v = {v: np.asarray(sim.calculate(v, y)) for v in watch}
        nd = np.asarray(sim.calculate("has_non_dependant_for_severe_disability_premium", y))
        cp = np.asarray(sim.calculate("is_couple", y))
        for h, nation, g, e, people, b in bad[:12]:
            lines.append(f"home {h} {nation} got {g:.2f} want {e:.2f} base {b:.2f} nondep {nd[units[f'b{h}']]} couple {cp[units[f'b{h}']]}")
            for i, (p, k) in enumerate(people):
                lines.append(f"  {i} {k} " + " ".join(f"{short.get(a, a)}={v}" for a, v in p.items() if v not in (False, "NONE", "NOT_STATED", 0) and a != "is_claimant_or_partner") + " | " + " ".join(str(int(seen_v[v][ppl[f'p{h}_{i}']])) for v in watch))
        pytest.fail("\n".join("E   " + x for x in lines), pytrace=False)
    assert reached > 500
    assert len(seen) == 6, seen


def home(nation, couple, others=(), y=2026, **hh):
    return nation, couple, others, hh


def run(homes, y=2026, reform=None):
    s = {"people": {}, "benunits": {}, "households": {}}
    for n, (nation, couple, others, hh) in enumerate(homes):
        names = [f"{n}_{i}" for i in range(len(couple) + len(others))]
        for nm, f in zip(names, [*couple, *others]):
            s["people"][nm] = {a: {y: b} for a, b in f.items()}
        s["benunits"][f"{n}_b"] = {"members": names[: len(couple)]}
        if any("cdp" in k for f in couple for k in f):
            s["benunits"][f"{n}_b"]["would_claim_uc"] = {y: False}
        for r in names[len(couple):]:
            s["benunits"][f"{r}_b"] = {"members": [r], "would_claim_uc": {y: False}}
        s["households"][f"{n}_h"] = {
            "members": names,
            "country": {y: nation},
            "region": {y: "SOUTH_EAST" if nation == "ENGLAND" else nation},
            "tenure_type": {y: "OWNED_OUTRIGHT"},
            "council_tax": {y: 2000},
            "savings": {y: 0},
            **{a: {y: b} for a, b in hh.items()},
        }
    sim = Simulation(situation=s, reform=reform)
    out = []
    keys = list(s["benunits"])

    def pick(values, n):
        at = keys.index(f"{n}_b") if len(values) == len(keys) else n
        return float(values[at])

    for n in range(len(homes)):
        out.append(
            {
                v: round(pick(np.asarray(sim.calculate(v, y)), n), 2)
                for v in (
                    NAME,
                    "council_tax_reduction_applicable_amount",
                    "council_tax_reduction",
                    "housing_benefit_severe_disability_premium",
                    "severe_disability_minimum_guarantee_addition",
                )
            }
        )
    return out


def reviewer_homes():
    a = {"age": 80, "state_pension": 14000, "aa_category": "HIGHER", CAR: True, CARED: False}
    b = {"age": 78, "state_pension": 14000, "aa_category": "HIGHER", CARED: True}
    r = {"age": 40, "pip_dl_category": "STANDARD", CARED: False}
    csp = home("WALES", [a, b], [{**r, "receives_carer_support_payment": True}])
    ca = home("WALES", [a, b], [{**r, "receives_carers_allowance": True}])
    old = {"age": 70, "state_pension": 12000, "private_pension_income": 17000, AA: True, "is_claimant_or_partner": True}
    yng = {"age": 18, "current_education": "NOT_IN_EDUCATION", "has_middle_or_higher_cdp_care_award": True, "is_claimant_or_partner": True}
    cdp = home("SCOTLAND", [old, yng])
    p = {"age": 80, "state_pension": 16000, "aa_category": "HIGHER"}
    q = {"age": 78, "state_pension": 16000, MOD: True}
    pip = home("WALES", [p, {**q, WHICH: "PERSONAL_INDEPENDENCE_PAYMENT"}])
    adp = home("WALES", [p, {**q, WHICH: "ADULT_DISABILITY_PAYMENT"}])
    unsaid = home("WALES", [p, q])
    return {
        "csp": (csp, 4474.60, 1396.16),
        "ca": (ca, 0, 501.24),
        "cdp": (cdp, 4474.60, 1680.63),
        "pip": (pip, 4474.60, 756.16),
        "adp": (adp, 0, 0),
        "unsaid": (unsaid, 4474.60, 756.16),
    }


def test_reviewer_alone():
    out = {k: (run([h])[0], e, c) for k, (h, e, c) in reviewer_homes().items()}
    print(out)
    for k, (o, e, c) in out.items():
        assert o[NAME] == pytest.approx(e, abs=0.01), (k, out)
        assert o["council_tax_reduction"] == pytest.approx(c, abs=0.01), (k, out)
    for k in ("pip", "adp", "unsaid"):
        assert out[k][0]["housing_benefit_severe_disability_premium"] == 4474.60
        assert out[k][0]["severe_disability_minimum_guarantee_addition"] == 8949.20


def test_reform():
    rf = {"gov.dwp.disability_premia.severe_single": {"2026-01-01.2030-12-31": 100}}
    h = reviewer_homes()
    out = run([h["pip"][0], h["adp"][0]], reform=rf)
    assert out[0][NAME] == pytest.approx(5200, abs=0.01), out
    assert out[1][NAME] == 0


def second_order(extra):
    a = {"age": 80, "aa_category": "HIGHER", CAR: True}
    b = {"age": 78, "aa_category": "HIGHER"}
    r = {"age": 40, "pip_dl_category": "STANDARD", "receives_carers_allowance": True}
    homes = [home("ENGLAND", [a, b], [r])]
    if extra:
        homes.append(home("ENGLAND", [{"age": 70, CARED: True}]))
    return run(homes)[0][NAME]


def test_unnamed_alone():
    assert second_order(False) == 0


def test_unnamed_beside_a_named_household():
    assert second_order(True) == 0


def test_new_issue_example():
    y = 2026
    s = {
        "people": {
            "a": {"age": {y: 80}, "adp_daily_living": {y: 4000}, "state_pension": {y: 14000}},
            "b": {"age": {y: 30}},
        },
        "benunits": {"x": {"members": ["a"]}, "z": {"members": ["b"], "would_claim_uc": {y: False}}},
        "households": {"h": {"members": ["a", "b"], "country": {y: "WALES"}, "region": {y: "WALES"}, "council_tax": {y: 2000}}},
    }
    sim = Simulation(situation=s)
    assert bool(np.asarray(sim.calculate("council_tax_reduction_applicant_has_non_dep_exemption", y)).ravel()[0])
