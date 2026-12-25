"""Throwaway reader's test: prints a table and fails on purpose. Not for merging."""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem
from policyengine_uk.tests.test_zz_reader_t1 import OUT, draw, sim

SYS = CountryTaxBenefitSystem()
RATE = {2026: 10.40}


def test_law():
    rows, bad, n, paid = [], [], 0, {}
    for year in (2015, 2018, 2022, 2023, 2024, 2025, 2026, 2027, 2029, 2033):
        d = draw(year, 150, 3)
        r = np.random.default_rng(year)
        x = {}
        for k, p in d[0].items():
            c = int(r.integers(-1, 5))
            x[k] = {"carer_additional_people_count": c}
            if r.random() < 0.15:
                x[k]["carer_support_payment"] = float(r.choice([0, 1, 13, 26, 51, 52]) * 86.45)
        s = sim(d, year, x)
        a = SYS.parameters(f"{year}-04-30").gov.social_security_scotland
        rate, w = float(a.carer_additional_person_payment.rate), float(a.carer_support_payment.rate)
        paid[year] = [round(rate, 2), 0]
        got = s.calculate("carer_additional_person_payment", year)
        csp = s.calculate("carer_support_payment", year)
        pre = s.calculate("carer_support_payment_pre_overlap", year)
        for i, k in enumerate(d[0]):
            weeks = 0 if csp[i] <= 0 else 52 if pre[i] > 0 else min(52, csp[i] / w) if w > 0 else 0
            want = max(x[k]["carer_additional_people_count"], 0) * weeks * (rate if year >= 2026 else 0)
            n += 1
            paid[year][1] += int(got[i] > 0)
            if abs(want - got[i]) > 0.02:
                bad.append(f"{year} {k} want {want:.2f} got {got[i]:.2f} csp {csp[i]:.2f}")
    rows.append(f"LAW {n} people, {len(bad)} off {bad[:4]}")
    rows.append(f"PAID year:[rate, people paid] {paid}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


@pytest.mark.parametrize("part", [0, 1])
def test_moves(part):
    """Every variable: two further people against none, in drawn homes with a Scottish carer."""
    rows, moved, losers, homes = [], {}, 0, 0
    names = sorted(v.name for v in SYS.variables.values() if v.value_type in (float, int, bool) and str(v.definition_period) == "year")
    for year in [(2026,), (2028,)][part]:
        d = draw(year, 30, 5)
        for h in d[2].values():
            h.pop("local_authority", None)
            h["region"] = "SCOTLAND"
        for k in d[0]:
            if "a0" in k:
                d[0][k].update(care_hours=35.0, would_claim_carers_allowance=True, employment_income=min(d[0][k]["employment_income"], 200 * 52.0))
        a = sim(d, year, {k: {"carer_additional_people_count": 0} for k in d[0]})
        b = sim(d, year, {k: {"carer_additional_people_count": 2} for k in d[0]})
        for v in names:
            try:
                p, q = np.asarray(a.calculate(v, year), float), np.asarray(b.calculate(v, year), float)
            except Exception as e:
                moved.setdefault("ERR " + type(e).__name__, []).append(v)
                continue
            df = np.nan_to_num(q - p)
            if np.abs(df).max() > 0.01:
                moved[v] = f"{int((np.abs(df) > .01).sum())}:{df.min():.2f}..{df.max():.2f}"
        dn = b.calculate("household_net_income", year) - a.calculate("household_net_income", year)
        pay = b.calculate("carer_additional_person_payment", year, map_to="household")
        losers += int((dn < -0.01).sum())
        homes += int((pay > 0).sum())
        rows.append(f"GAIN {year}: homes paid {homes}, net income differs from payment in {int((np.abs(dn - pay) > 0.05).sum())}, losers {losers}")
    errs = {k: len(v) for k, v in moved.items() if k.startswith("ERR")}
    rows.append(f"VARS {len(names)} errors {errs}")
    rows += [f"MOVES {k} {v}" for k, v in moved.items() if not k.startswith("ERR")]
    pytest.fail("\n" + "\n".join(rows), pytrace=False)


def test_places():
    rows = []
    p13 = {"carer_support_payment": 13 * 86.45, "scottish_carer_supplement": 13 * 11.70, "carer_additional_people_count": 1}
    for la, region in (("OXFORD", "SOUTH_EAST"), ("MERTON", "LONDON"), ("NEWHAM", "LONDON"), ("WESTMINSTER", "LONDON"), ("KINGSTON_UPON_THAMES", "LONDON"), (None, "WALES"), (None, "SOUTH_WEST")):
        for age in (35, 72):
            cells = []
            for c in (0, 1):
                d = ({"a": {"age": age, "is_carer_for_benefits": True, "would_claim_carers_allowance": False, "carers_allowance": 0.0, **p13, "carer_additional_people_count": c}, "c": {"age": 6}}, {"b": {"members": ["a", "c"], "claims_all_entitled_benefits": True}}, {"h": {"members": ["a", "c"], "region": region, "council_tax": 1800.0, "rent": 9000.0, "tenure_type": "RENT_PRIVATELY", **({"local_authority": la} if la else {})}})
                s = sim(d, 2026)
                cells.append(f"{s.calculate('council_tax_benefit', 2026)[0]:.2f}/{s.calculate('universal_credit', 2026)[0]:.0f}/{s.calculate('pension_credit', 2026)[0]:.0f}/{s.calculate('housing_benefit', 2026)[0]:.0f}/{s.calculate('household_net_income', 2026)[0]:.2f}")
            rows.append(f"PLACE {la or region} age {age} ctr/uc/pc/hb/net without {cells[0]} with {cells[1]}")
    pytest.fail("\n" + "\n".join(rows), pytrace=False)
