import numpy as np
import pytest
from policyengine_uk import Simulation

R, A = 86.45, 10.40


def sim_of(people, bens, hhs):
    return Simulation(situation={"people": people, "benunits": bens, "households": hhs})


def rate(x):
    x = round(x + 1e-9, 2)
    for top, r in [(480, 1), (530, 0.75), (580, 0.5), (660, 0.25)]:
        if x <= top:
            return r
    return 0


def oxford():
    homes = [(h, n, c) for h in range(9000, 20000, 50) for n in (1, 2) for c in (1800, 3000)]
    out = {}
    for with_pay in (True, False):
        P, B, H = {}, {}, {}
        for i, (h, n, c) in enumerate(homes):
            Y = lambda v: {2026: v}
            p = dict(age=Y(39), is_carer_for_benefits=Y(True), carers_allowance=Y(0),
                     would_claim_carers_allowance=Y(False), carer_support_payment=Y(13 * R),
                     scottish_carer_supplement=Y(152.10),
                     carer_additional_people_count=Y(n if with_pay else 0))
            P[f"p{i}"], P[f"c{i}"], P[f"d{i}"] = p, {"age": Y(5)}, {"age": Y(8)}
            m = [f"p{i}", f"c{i}", f"d{i}"]
            B[f"b{i}"] = dict(members=m, would_claim_uc=Y(True), claims_all_entitled_benefits=Y(True),
                              uc_housing_costs_element=Y(h), uc_deduction_rate=Y(0))
            H[f"h{i}"] = dict(members=m, country=Y("ENGLAND"), local_authority=Y("OXFORD"),
                              council_tax=Y(c), savings=Y(0))
        s = sim_of(P, B, H)
        out[with_pay] = {v: np.array(s.calculate(v, 2026), dtype=float) for v in
                         ("oxford_council_tax_reduction", "household_net_income",
                          "oxford_council_tax_reduction_universal_credit_income")}
    now, old = out[True], out[False]
    res = dict(homes=len(homes), changed=0, ctr_nearer=0, ctr_further=0, net_further_when_changed=0,
               main_right=0, max_loss=0.0)
    for i, (h, n, c) in enumerate(homes):
        inc = old["oxford_council_tax_reduction_universal_credit_income"][i]
        o = (inc - 152.10) / 52
        law = c * (39 * rate(o) + 13 * rate(o + 11.70 + A * n)) / 52
        a, b = now["oxford_council_tax_reduction"][i], old["oxford_council_tax_reduction"][i]
        lawnet = old["household_net_income"][i] + 13 * A * n + law - b
        if abs(b - law) < 0.02:
            res["main_right"] += 1
        if abs(a - b) > 0.01:
            res["changed"] += 1
            res["ctr_nearer"] += abs(a - law) < abs(b - law) - 0.01
            res["ctr_further"] += abs(a - law) > abs(b - law) + 0.01
            en, eo = abs(now["household_net_income"][i] - lawnet), abs(old["household_net_income"][i] - lawnet)
            res["net_further_when_changed"] += en > eo + 0.01
            res["max_loss"] = max(res["max_loss"], old["household_net_income"][i] - now["household_net_income"][i])
    j = homes.index((10000, 1, 1800))
    res["row"] = [round(float(x[k][j]), 2) for x in (old, now) for k in ("oxford_council_tax_reduction", "household_net_income")]
    return res


def part_year():
    rng = np.random.default_rng(3606)
    kinds = {
        "none": (None, 0), "esa 95.55 inside": ("esa_contrib", 95.55), "jsa 95.55 inside": ("jsa_contrib", 95.55),
        "ma 194.32 inside": ("maternity_allowance", 194.32), "esa 75.65 inside, under 25": ("esa_contrib", 75.65),
        "ma 100 inside": ("maternity_allowance", 100), "ma 80 inside": ("maternity_allowance", 80),
        "ma 40 inside": ("maternity_allowance", 40), "esa 95.55 after": ("esa_contrib", 95.55),
        "steady pension": ("state_pension", None), "pension starts inside": ("state_pension", None),
    }
    P, B, H, meta = {}, {}, {}, []
    for kind, (name, amt) in kinds.items():
        for _ in range(150):
            a = int(rng.integers(1, 52))
            k = int(rng.integers(1, a + 1)) if name else 0
            if "after" in kind:
                k = int(rng.integers(1, 52 - a + 1)); overlap = k * amt; paid, L = a * R, a
            elif kind == "steady pension":
                w = round(float(rng.uniform(5, 86)), 2); overlap = a * w; paid, L = a * (R - w), a
            elif kind == "pension starts inside":
                w = round(float(rng.uniform(86.45, 241.30)), 2); overlap = k * w; paid, L = (a - k) * R, a - k
            elif name is None:
                overlap, paid, L = 0, a * R, a
            else:
                overlap = k * amt; left = max(R - amt, 0)
                paid = (a - k) * R + k * left; L = a - k + (k if left > 0 else 0)
            i = len(meta)
            p = dict(age={2026: 72 if name == "state_pension" else (23 if "under 25" in kind else 40)},
                     care_hours={2026: 40}, would_claim_carers_allowance={2026: True},
                     carer_support_payment_pre_overlap={2026: a * R}, carer_support_payment={2026: paid},
                     carer_additional_people_count={2026: 1},
                     esa_contrib={2026: 0}, jsa_contrib={2026: 0}, maternity_allowance={2026: 0}, state_pension={2026: 0})
            if name:
                p[name] = {2026: overlap}
            P[f"p{i}"] = p; B[f"b{i}"] = dict(members=[f"p{i}"])
            H[f"h{i}"] = dict(members=[f"p{i}"], country={2026: "SCOTLAND"})
            meta.append((kind, L))
    pay = np.array(sim_of(P, B, H).calculate("carer_additional_person_payment", 2026), dtype=float)
    lines = []
    for kind in kinds:
        c = dict(right=0, nearer=0, same=0, further=0); worst = 0
        for (q, L), x in zip(meta, pay):
            if q != kind:
                continue
            law = A * L; e, m = abs(x - law), law
            key = "right" if e < 0.011 else "nearer" if e < m - 0.01 else "same" if e <= m + 0.01 else "further"
            c[key] += 1
            if key == "further":
                worst = max(worst, e)
        lines.append(f"{kind}: {c} worst {worst:.2f}")
    return lines


def test_table():
    pytest.fail("TABLE\n" + str(oxford()) + "\n" + "\n".join(part_year()))


def test_councils():
    Y = lambda v: {2026: v}
    places = [("ENGLAND", c) for c in ("KINGSTON_UPON_THAMES", "MERTON", "NEWHAM", "OXFORD", "WESTMINSTER")]
    places += [("WALES", None), ("SCOTLAND", None), ("NORTHERN_IRELAND", None), ("ENGLAND", None)]
    homes = [(pl, uc, age, inc) for pl in places for uc in (True, False) for age in (39, 72) for inc in range(0, 24000, 300)]
    got = []
    for n in (0, 1):
        P, B, H = {}, {}, {}
        for i, ((country, la), uc, age, inc) in enumerate(homes):
            P[f"p{i}"] = dict(age=Y(age), carer_support_payment=Y(13 * R), scottish_carer_supplement=Y(152.10),
                              would_claim_carers_allowance=Y(False), carer_additional_people_count=Y(n),
                              private_pension_income=Y(inc))
            m = [f"p{i}"]
            if age == 39:
                P[f"c{i}"] = {"age": Y(5)}
                m.append(f"c{i}")
            B[f"b{i}"] = dict(members=m, would_claim_uc=Y(uc), claims_all_entitled_benefits=Y(True))
            H[f"h{i}"] = dict(members=m, country=Y(country), council_tax=Y(3000), rent=Y(6000), savings=Y(0))
            if la:
                H[f"h{i}"]["local_authority"] = Y(la)
        s = sim_of(P, B, H)
        got.append({v: np.array(s.calculate(v, 2026, map_to="household"), dtype=float) for v in
                    ("council_tax_benefit", "household_net_income", "universal_credit", "housing_benefit", "household_tax", "carer_additional_person_payment")})
    d = {v: got[1][v] - got[0][v] for v in got[0]}
    out = [f"{len(homes)} homes; moves: " + ", ".join(f"{v} {(abs(x) > 0.01).sum()}" for v, x in d.items())]
    for pl in places:
        for age in (39, 72):
            k = np.array([h[0] == pl and h[2] == age for h in homes])
            out.append(f"{pl} {age}: support paid in {(got[0]['council_tax_benefit'][k] > 0).sum()} of {k.sum()}, moves in {(abs(d['council_tax_benefit'][k]) > 0.01).sum()}")
    pytest.fail("COUNCILS\n" + "\n".join(out))
