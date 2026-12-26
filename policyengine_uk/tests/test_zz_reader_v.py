"""Throwaway table for a review: not for merging."""
import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

F, W, A = "is_foster_parent", "foster_parent_work_agreed_for_free_hours", "foster_child_work_agreed_for_free_hours"
KNOWN = {n for n in (F, W, A) if n in CountryTaxBenefitSystem().variables}
VARS = ["extended_childcare_entitlement_per_child", "universal_childcare_entitlement", "targeted_childcare_entitlement"]


def adult(pay=0, foster=False, **more):
    return dict(age=35, is_parent=True, employment_income=float(pay), **({F: True} if foster else {}), **more)


def kid(born, year, foster=True):
    return dict(date_of_birth=born, age=year - born // 10000 - (born % 10000 > 1006),
                **(dict(is_looked_after_by_local_authority=True, **{A: True}) if foster else {}))


def run(year, families, region="LONDON"):
    people, bens, hhs = {}, {}, {}
    for f, m in enumerate(families):
        for i, p in enumerate(m):
            people[f"p{f}_{i}"] = {k: {year: v} for k, v in p.items() if k in KNOWN or k not in (F, W, A)}
        names = [f"p{f}_{i}" for i in range(len(m))]
        bens[f"b{f}"], hhs[f"h{f}"] = {"members": names}, {"members": names, "region": {year: region}}
    sim = Simulation(situation={"people": people, "benunits": bens, "households": hhs})
    r = [np.asarray(sim.calculate(v, year)) for v in VARS]
    out, i = [], 0
    for m in families:
        out.append(" ".join("/".join(f"{x[i + j]:.2f}" for x in r) for j, p in enumerate(m) if "date_of_birth" in p))
        i += len(m)
    return out


def test_named():
    y, L = 2026, []

    def show(name, year, *fams, one=False):
        if one:
            for f in fams:
                L.append(f"{name} {year}: {run(year, [f])}")
        else:
            L.append(f"{name} {year}: {run(year, list(fams))}")

    three = lambda year, foster=True: kid((year - 3) * 10000 + 115, year, foster)
    show("worked", 2026, [adult(30000, True), kid(20230115, y), kid(20250601, y)],
         [adult(60000, True), kid(20240115, y), kid(20240115, y, False)])
    show("two 2024-25", 2024, [adult(60000, True), kid(20220115, 2024), kid(20220115, 2024, False)])
    show("own 1000", 2026, [adult(1000, True), three(2026), three(2026, False)])
    show("own 1000", 2019, [adult(1000, True), three(2019), three(2019, False)])
    lc = dict(uc_limited_capability_for_WRA=True)
    show("jan23 a:nonfoster LCW b:both foster c:partner carer's allowance", 2022,
         *[[adult(30000, True), adult(0, **x), kid(20190915, 2022)] for x in (lc, {F: True, **lc}, dict(receives_carers_allowance=True))])
    show("jan23 full-year child", 2022, [adult(30000, True), adult(0, **lc), three(2022)])
    show("apr23", 2023, [adult(30000, True), adult(0, **lc), three(2023)])
    # joint carers: one only fosters (self-employed fostering pay), the other works outside; own three-year-old
    for yr in (2023, 2026, 2031):
        for flag in (None, False):
            only = adult(0, True, self_employment_income=25000.0, **({W: False} if flag is False else {}))
            show(f"only-fosters flag {flag}", yr, [only, adult(30000, True), three(yr), three(yr, False)])
    # the same with own baby, and a lone-foster-only partner not marked as foster parent
    only = adult(0, True, self_employment_income=25000.0, **{W: False})
    show("only-fosters own baby", 2026, [only, adult(30000, True), three(2026), kid(20250601, 2026, False)])
    only = adult(0, True, self_employment_income=25000.0, **{W: False})
    show("only-fosters own baby", 2031, [only, adult(30000, True), three(2031), kid(20300615, 2031, False)])
    # income limit
    for yr in (2025, 2028, 2029, 2030, 2031):
        show("inc 100000|100000.01|100150|100200 foster+own3+own baby", yr,
             *[[adult(p, True), three(yr), three(yr, False)] for p in (100000, 100000.01, 100150, 100200)])
    show("own baby 100000.01", 2031, [adult(100000.01, True), three(2031), kid(20300615, 2031, False)])
    show("ordinary 100000.01", 2031, [adult(100000.01), three(2031, False)])
    show("pension relief", 2031, [adult(101000, True, employee_pension_contributions=2000.0), three(2031)],
         [adult(101000, True, gift_aid=1000.0), three(2031)], [adult(101000, True), three(2031)])
    show("pension relief", 2026, [adult(101000, True, employee_pension_contributions=2000.0), three(2026)],
         [adult(101000, True, gift_aid=1000.0), three(2026)], [adult(101000, True), three(2026)])
    show("explicit ANI 0/none mixed", 2031, [adult(30000, True, adjusted_net_income=99999.0), three(2031)],
         [adult(30000, True), three(2031), three(2031, False)], [adult(150000, True), three(2031), three(2031, False)])
    # work entry
    baby = lambda yr: kid((yr - 1) * 10000 + 615, yr)
    for yr in (2018, 2022, 2025, 2026, 2031):
        k = three(yr) if yr < 2025 else baby(yr)
        show("voluntary default|False|two children", yr, [adult(0, True, hours_worked=100.0), k],
             [adult(0, True, hours_worked=100.0, **{W: False}), k], [adult(0, True, hours_worked=100.0), k, k])
    show("partner ended: autumn child default|False, full-year default", 2031,
         [adult(30000, True), adult(30000), kid(20301115, 2031)], [adult(30000, True), adult(30000, **{W: False}), kid(20301115, 2031)],
         [adult(30000, True), adult(30000), baby(2031)])
    show("LCW foster with flag False beside worker | worker False beside LCW", 2026,
         [adult(0, True, **{W: False}, **lc), adult(30000), three(2026)], [adult(0, True, **lc), adult(30000, **{W: False}), three(2026)])
    show("critical worker", 2020, [adult(110000, True), three(2020)])
    leave = dict(tax_free_childcare_qualifying_temporary_absence=True)
    ownbaby = kid(20251115, 2026, False)
    show("leave indicator of another family", 2026, [adult(8000, True, **leave), adult(30000), three(2026), ownbaby],
         [adult(0, **leave), kid(20251115, 2026, False)], [adult(30000), {**three(2026, False), "is_child_parental_leave_is_for": True}])
    show("leave no other", 2026, [adult(8000, True, **leave), adult(30000), three(2026), ownbaby], [adult(0, **leave), kid(20251115, 2026, False)])
    show("Wales", 2026, [adult(30000, True), three(2026), three(2026, False)], one=False)
    L.append("WALES " + str(run(2026, [[adult(30000, True), three(2026), three(2026, False)]], "WALES")))
    pytest.fail("\n".join(x[:390] for x in L), pytrace=False)
