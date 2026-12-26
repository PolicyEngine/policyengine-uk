"""Throwaway table for a review: not for merging."""
import hashlib

import numpy as np
import pytest
from policyengine_core.parameters import Parameter

from policyengine_uk.tests.test_zz_reader_t2 import AGES, PAY, PAYS, SYSTEM, UC, calc, net25, ni, relief, sim


def test_early():
    L = []
    pars = {p.name: p for p in SYSTEM.parameters.get_descendants() if isinstance(p, Parameter)}
    new = [n for n in pars if "local_authorities.domestic_rates" in n]
    old = sorted(n for n in pars if n not in new)
    sw = "gov.contrib.abolish_domestic_rates"
    early = [n for n in old if min(v.instant_str for v in pars[n].values_list) < "2000-01-01"] if old else []
    L.append(f"parameters {len(pars)} new {len(new)} others {len(old)} {hashlib.sha256(' '.join(old).encode()).hexdigest()[:8]}; start before 2000: {len(early)}, without the switch {hashlib.sha256(' '.join(n for n in early if n != sw).encode()).hexdigest()[:8]}, switch in {sw in early}")
    L.append(f"switch values {[(v.instant_str, v.value) for v in pars[sw].values_list]}")
    from policyengine_uk.variables.gov.gov_tax import GOV_TAX_VARIABLES
    for y in (1990, 1995, 1998, 1999, 2000, 2001, 2006, 2007, 2008):
        homes = [dict(fams=[([dict(age=35)], {})], hh=ni(1200)), dict(fams=[([dict(age=75)], {})], hh=ni(1200)), dict(fams=[([dict(age=40)], {})], hh=dict(ni(1200), region="LONDON"))]
        row = []
        for v in ("domestic_rates", PAY, "gov_tax", "household_tax", "pre_budget_change_household_tax", "hbai_household_net_income_before_reset_to_zero", "household_net_income"):
            try:
                row.append(f"{v[:9]} {[round(float(x), 2) for x in calc(sim(y, homes), v, y)]}")
            except Exception as e:
                row.append(f"{v[:9]} {type(e).__name__}")
        try:
            s = sim(y, homes)
            for n in GOV_TAX_VARIABLES:
                if n != PAY:
                    s.set_input(n, y, np.zeros(3))
            row.append(f"others 0 {[round(float(x), 2) for x in calc(s, 'gov_tax', y)]}")
        except Exception as e:
            row.append(f"others 0 {type(e).__name__}")
        L.append(f"{y}: " + " | ".join(row))
    pytest.fail("\n".join(x[:395] for x in L), pytrace=False)


def test_more():
    L, year = [], 2025
    # where the model's UC and own sums differ
    homes, keys = [], []
    for a in AGES:
        if a[1] < 25:
            continue
        for k in ((), (0,), (10,)):
            for p in PAYS:
                for q in PAYS:
                    homes.append(dict(fams=[([dict(age=a[0], employment_income=float(p), is_claimant_or_partner=True), dict(age=a[1], employment_income=float(q), is_claimant_or_partner=True)] + [dict(age=x, is_claimant_or_partner=False) for x in k], {})], hh=ni(2400)))
                    keys.append((a, k, p, q))
    s = sim(year, homes)
    c = {v: calc(s, v, year) for v in UC}
    ma = calc(s, "marriage_allowance", year)
    out = {}
    for b, (a, k, p, q) in enumerate(keys):
        d = c[UC[0]][b] - net25(p) - net25(q)
        if abs(d) > 0.05:
            out.setdefault((a, p, q), []).append(round(float(d), 2))
    L.append(f"net earnings differ {len(out)}: {list(out.items())[:6]} marriage allowance used {int((ma > 0).sum())}")
    # partner aged 17 with ordinary pay; bills 2400 and 3650
    for a in ((20, 17), (24, 17), (18, 17)):
        for kids in ((), (0,)):
            ps = [(0, 0), (12000, 0), (16000, 0), (20000, 0), (24000, 0), (30000, 0), (33000, 0), (12000, 9000), (0, 12000), (9000, 6000)]
            def h(role, bill=2400):
                r = [dict(is_claimant_or_partner=True)] * 2 if role else [{}, {}]
                return [dict(fams=[([dict(age=a[0], employment_income=float(p), **r[0]), dict(age=a[1], employment_income=float(q), **r[1])] + [dict(age=x) for x in kids], {})], hh=ni(bill)) for p, q in ps]
            for role in (False, True):
                s = sim(year, h(role))
                L.append(f"{a}{kids} roles {role} pay {ps if not role and not kids else ''}: {[round(float(x), 2) for x in calc(s, PAY, year)]} UC {[round(float(x)) for x in calc(s, 'universal_credit', year)]}")
    real = [dict(fams=[([dict(age=x, employment_income=float(p)), dict(age=17)], {})], hh=ni(2400)) for x in (32, 36, 45) for p in (0, 12000, 24000)]
    L.append(f"real parent 32, 36, 45 with a child of 17, pay 0 12k 24k: {[round(float(x), 2) for x in calc(sim(year, real), PAY, year)]}")
    for bill in (2400, 3650):
        for more in ({}, dict(uc_limited_capability_for_WRA=False), dict(uc_limited_capability_for_WRA=False, uc_limited_capability_for_work=False)):
            s = sim(year, [dict(fams=[([dict(age=35, employment_income=float(p), is_disabled_for_benefits=True, **more)], {})], hh=ni(bill)) for p in (8700, 8800, 12000, 17000, 18000, 24000, 30000)])
            L.append(f"disabled flag bill {bill} pays 8700 8800 12k 17k 18k 24k 30k, entered {list(more)}: {[round(float(x), 2) for x in calc(s, PAY, year)]} UC {[round(float(x)) for x in calc(s, 'universal_credit', year)]}")
    pytest.fail("\n".join(x[:395] for x in L), pytrace=False)
