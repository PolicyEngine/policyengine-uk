import io, copy, warnings
import numpy as np
import pandas as pd
import pytest
from policyengine_uk import Simulation
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.utils.household_subset import household_subset

warnings.simplefilter("ignore")
F = "is_before_first_september_following_16th_birthday"
EL = "uc_childcare_element"
UC = "universal_credit"
DED = "council_tax_reduction_working_age_childcare_deduction"
Y = 2025
T = []
ABATE = {"gov.dwp.universal_credit.means_test.reduction_rate": {"2025-01-01.2100-12-31": 0.5}}


def sit(families, y=Y):
    P, B, H = {}, {}, {}
    for i, (ps, b, h) in enumerate(families):
        m = [f"p{i}_{j}" for j in range(len(ps))]
        for n, f in zip(m, ps):
            P[n] = {k: (v if isinstance(v, dict) else {y: v}) for k, v in f.items()}
        B[f"b{i}"] = {"members": m, **{k: {y: v} for k, v in {"would_claim_uc": True, **b}.items()}}
        H[f"h{i}"] = {"members": m, **{k: {y: v} for k, v in {"region": "LONDON", "household_weight": 1, **h}.items()}}
    return {"people": P, "benunits": B, "households": H}


def e(s, v=EL, y=Y, n=1):
    return [round(float(x), 2) for x in np.asarray(s.calculate(v, y))[:n]]


def fam(dob, flag="other", pay=12_000, y=Y, **kid):
    """home 0: parent, the older child with 6,000 of costs, a child of 6; home 1 holds the entry"""
    a = y - dob // 10000 - (dob % 10000 > 1006)
    older = {"age": a, "date_of_birth": dob, "childcare_expenses": 6000, **kid}
    a_ = [{"age": 35, "employment_income": pay}, older, {"age": 6}]
    b_ = [{"age": 40, "employment_income": 30_000}, {"age": 16}]
    if flag == "other":
        b_[1][F] = True
    if flag == "sibling":
        a_.append({"age": 16, F: True})
    if flag == "own":
        older[F] = True
    if flag == "all":
        ok = {20080831: False}.get(dob, True)
        for f, v in zip(a_ + b_, [False, ok, True, False, True]):
            f[F] = v
    d = {"uc_deduction_random_draw": 0.2, "uc_latent_deduction_rate": 0.15, "uc_deduction_combination": "ADVANCE_ONLY"}
    return [(a_, d, {}), (b_, {}, {})]


def safe(label, fn):
    try:
        T.append(f"{label}: {fn()}")
    except Exception as ex:
        T.append(f"{label}: ERR {type(ex).__name__} {str(ex)[:200]}")


def ways(dob, flag):
    s = Simulation(situation=sit(fam(dob, flag)))
    out = {"sim": e(s)[0]}
    home = np.arange(s.persons.count) < 3 + (flag == "sibling")

    def go(k, fn):
        try:
            out[k] = fn()
        except Exception as ex:
            out[k] = f"ERR {type(ex).__name__} {str(ex)[:60]}"

    go("clone", lambda: e(s.clone())[0])
    go("branch", lambda: e(s.get_branch("c"))[0])
    go("deepcopy", lambda: e(copy.deepcopy(s))[0])

    def sub(q, pick, i):
        with household_subset(q, "part", pick) as h:
            return [e(h.simulation, n=2)[i], e(h.simulation.clone(), n=2)[i], e(h.simulation.get_branch("z"), n=2)[i], h.simulation.persons.count]

    go("subset", lambda: sub(Simulation(situation=sit(fam(dob, flag))), home, 0))
    go("subset_of_clone", lambda: sub(Simulation(situation=sit(fam(dob, flag))).clone(), home, 0))
    go("subset_of_branch", lambda: sub(Simulation(situation=sit(fam(dob, flag))).get_branch("q"), home, 0))

    def subsub():
        f3 = fam(dob, flag) + [([{"age": 50}], {}, {})]
        q = Simulation(situation=sit(f3))
        n = len(home)
        with household_subset(q, "one", np.arange(q.persons.count) < n) as h:
            with household_subset(h.simulation, "two", home) as hh:
                return [e(hh.simulation)[0], hh.simulation.persons.count]

    go("subset_of_subset", subsub)

    def frame(csv):
        q = Simulation(situation=sit(fam(dob, flag)))
        d = q.to_input_dataframe()
        col = [c for c in d.columns if c.startswith(F)]
        if csv:
            at = d.attrs
            d = pd.read_csv(io.StringIO(d.to_csv(index=False)))
            d.attrs.update(at)
        r = Simulation(dataset=d)
        x = e(r)[0]
        r2 = Simulation(dataset=d)
        r2.subsample(n=1, seed=3)
        ps = np.asarray(r2.calculate("person_id", Y)).tolist()
        return [x, "col" if col else "no col", "sub", ps[:1], e(r2)[0]]

    go("frame", lambda: frame(False))
    go("csv", lambda: frame(True))

    def single():
        q = Simulation(situation=sit(fam(dob, flag)))
        d = UKSingleYearDataset.from_simulation(q, fiscal_year=Y)
        r = Simulation(dataset=d)
        return [e(r)[0], "col" if F in d.person.columns else "no col"]

    go("single_year", single)
    return out


def carries(dob, flag, pay, late=None):
    f = fam(dob, flag, pay)
    f[1][0][0]["employment_income"] = 150_000
    s = Simulation(situation=sit(f), reform=ABATE)
    if late is not None:
        s.set_input(F, Y, late)
        s.baseline.set_input(F, Y, late)
    return {"el": e(s)[0], "carries": e(s, "uc_award_carries_deductions")[0], "ded": e(s, "uc_deductions")[0], "uc": e(s, UC)[0], "base_uc": e(s.baseline, "universal_credit_pre_benefit_cap")[0]}


def dla(region, y, facts, age=16, dob=None, uc=False):
    k = {"age": age, "date_of_birth": dob or (y - 16) * 10000 + 801, "childcare_expenses": 5000, **facts}
    s = Simulation(situation=sit([([{"age": 35, "employment_income": 24_000, "weekly_hours": 35}, {"age": 6, "childcare_expenses": 2000}, k], {"would_claim_uc": uc}, {"region": region, "council_tax": 2000})], y))
    return [e(s, DED, y)[0], e(s, "council_tax_reduction", y)[0]]


def test_table():
    for dob in (20080831, 20080901, 20090831, 20090901):
        for flag in ("none", "other", "sibling", "own", "all"):
            safe(f"{dob} {flag}", lambda: ways(dob, flag))
    for flag in ("none", "other", "all"):
        for dob in (20080831, 20080901):
            safe(f"reform {dob} {flag} 42000", lambda: carries(dob, flag, 42_000))
    safe("reform 20080901 other, later full array all false", lambda: carries(20080901, "other", 42_000, [False] * 5))
    safe("reform 20080901 other, later full array, true for another in home 1", lambda: carries(20080901, "other", 42_000, [False, False, False, True, False]))
    safe("reform 20080901 other, later full array true", lambda: carries(20080901, "other", 42_000, [False, True, True, False, True]))
    for reg in ("SCOTLAND", "WALES"):
        for y in (2015, 2016, 2019, 2021, 2024, 2025, 2027):
            safe(f"{reg} {y}", lambda: {lab: dla(reg, y, f) for lab, f in (("none", {}), ("dla_m", {"dla_m": 1500}), ("dla_cat", {"dla_m_category": "LOWER"}), ("dla_sc", {"dla_sc": 1500}), ("pip_m", {"pip_m": 1500}), ("neg", {"dla_m": 0}))})
    for reg in ("SCOTLAND",):
        # first Monday in September 2024 was the 2nd: past 16 + September is over even for a disabled child
        safe(f"{reg} 2025 dla_m born 1/2 Sept 2008 (17), 1/2 Sept 2009 without", lambda: [dla(reg, 2025, {"dla_m": 1500}, 17, 20080901), dla(reg, 2025, {"dla_m": 1500}, 17, 20080902), dla(reg, 2025, {}, 16, 20090901), dla(reg, 2025, {}, 16, 20090902)])
        safe("dla_m entered for another family only", lambda: None)
    pytest.fail("TABLE\n" + "\n".join(T))
