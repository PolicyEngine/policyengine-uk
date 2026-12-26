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


def ids(x):
    ps = list(x["people"])
    for j, (b, h) in enumerate(zip(x["benunits"].values(), x["households"].values())):
        b["benunit_id"] = {Y: j + 1}
        h["household_id"] = {Y: j + 1}
        for n in b["members"]:
            x["people"][n].update({"person_id": {Y: ps.index(n) + 1}, "person_benunit_id": {Y: j + 1}, "person_household_id": {Y: j + 1}})
    return x


def go(fn):
    try:
        return fn()
    except Exception as ex:
        return f"ERR {type(ex).__name__} {str(ex)[:90]}"


def saved(dob, flag):
    def mk():
        return Simulation(situation=ids(sit(fam(dob, flag))))

    def fr(csv=False, sub=False):
        d = mk().to_input_dataframe()
        col = [c for c in d.columns if c.startswith(F)]
        if csv:
            at = d.attrs
            d = pd.read_csv(io.StringIO(d.to_csv(index=False)))
            d.attrs.update(at)
        r = Simulation(dataset=d)
        if sub:
            r.subsample(n=1, seed=sub)
            return [len(r.calculate("person_id", Y)), e(r)[0]]
        if not csv and col:
            return [e(r)[0], d[col[0]].tolist()]
        return e(r)[0]

    def one(sub=False):
        d = UKSingleYearDataset.from_simulation(mk(), fiscal_year=Y)
        r = Simulation(dataset=d)
        if sub:
            r.subsample(n=1, seed=sub)
            return [len(r.calculate("person_id", Y)), e(r)[0]]
        return [e(r)[0], F in d.person.columns]

    out = {"sim": e(mk())[0], "frame": go(fr), "csv": go(lambda: fr(True)), "single": go(one)}
    if flag in ("other", "none"):
        out["sub_f"] = [go(lambda: fr(sub=q)) for q in (1, 2)]
        out["sub_s"] = [go(lambda: one(sub=q)) for q in (1, 2)]
    return out


def test_table():
    for dob in (20080831, 20080901, 20090831, 20090901):
        for flag in ("none", "other", "own", "all") + (("sibling",) if dob == 20080901 else ()):
            r = go(lambda: saved(dob, flag))
            x = str(r)
            T.append(f"{dob} {flag}: {x[:330]}")
            if len(x) > 330:
                T.append(f"   ..{x[330:660]}")
    pytest.fail("TABLE\n" + "\n".join(T))
