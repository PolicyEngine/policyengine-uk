import numpy as np
import pytest

from policyengine_uk.tests.test_carer_support_payment_education_couples import (
    AWARDS,
    CARER_AMOUNTS,
    SAME_PERSON,
    SUPPLIED,
    calculate,
    drawn_couples,
)


def values(s, n, y):
    return s.calculate(n, y)


@pytest.mark.parametrize("year", [2025, 2026, 2027])
def test_probe(year):
    out, details = [], []
    for supplied in [None, *SUPPLIED]:
        cs = drawn_couples(7 + year, supplied)
        a = calculate(cs, year, False)
        b = calculate(cs, year, True)
        sa, sb = values(a, SAME_PERSON, year), values(b, SAME_PERSON, year)
        ea = values(a, "is_entitled_to_carer_benefit", year)
        eb = values(b, "is_entitled_to_carer_benefit", year)
        line = [
            f"{year} {supplied} flag {int((sa != sb).sum())} two {int((~sa).sum())} ent {int((ea != eb).sum())}"
        ]
        for n in CARER_AMOUNTS + AWARDS:
            x, y = values(a, n, year), values(b, n, year)
            up = y > x + 0.005
            dn = y < x - 0.005
            if up.any() or dn.any():
                line.append(f"{n[-20:]} +{int(up.sum())} -{int(dn.sum())}")
            if n in CARER_AMOUNTS and up.any():
                i = int(np.flatnonzero(up)[0])
                p = [
                    {k[:14]: v for k, v in q.items() if v not in (False, 0)}
                    for q in cs[i][1]
                ]
                details.append(
                    f"{supplied} {n[-20:]} {x[i]:.2f}->{y[i]:.2f} same {sa[i]} {p} ent {ea[2 * i : 2 * i + 2]} {eb[2 * i : 2 * i + 2]} uc {values(a, 'universal_credit', year)[i]:.2f} {values(b, 'universal_credit', year)[i]:.2f}"
                )
        out.append("; ".join(line))
    for text in out + details[:3]:
        for k in range(0, len(text), 380):
            print("E  " + text[k : k + 380])
    raise AssertionError
