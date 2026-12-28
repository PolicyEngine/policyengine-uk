"""Throwaway: the made-up homes with entries for some families only. Not for merging."""

import base64, copy, json, zlib

from policyengine_uk.tests.test_zz_checkfour import LIABLE, YEARS, cases, simulate


def way(homes, how):
    out = copy.deepcopy(homes)
    for i, h in enumerate(out):
        for j, f in enumerate(h["families"]):
            f["facts"].pop(LIABLE, None)
            k = i % 4
            if how == "none" or k == 0:
                continue
            first = j == (i // 4) % len(h["families"])
            if k == 1 and first:
                f["facts"][LIABLE] = True
            if k == 2 and first:
                f["facts"][LIABLE] = False
            if k == 3:
                f["facts"][LIABLE] = f["kind"] != "none"
            if k == 1 and not first and how == "filled" and f["kind"] != "none":
                f["facts"][LIABLE] = True
    return out


def test_print():
    import pytest
    from policyengine_uk import CountryTaxBenefitSystem

    known, res = CountryTaxBenefitSystem().variables, []
    for year in YEARS[::2]:
        drawn = cases(year)
        for how in ("none", "mixed", "filled"):
            homes, out = way(drawn, how), {}
            for amounts in (False, True):
                ids = [
                    i
                    for i, h in enumerate(homes)
                    if any("benunit_rent" in f["facts"] for f in h["families"])
                    == amounts
                ]
                sim = simulate([(i, homes[i]) for i in ids], year, known)
                hb = sim.calculate("housing_benefit", year)
                el = sim.calculate("uc_housing_costs_element", year) * (
                    sim.calculate("universal_credit", year) > 0
                )
                ok = sim.calculate("housing_benefit_eligible", year)
                at = 0
                for i in ids:
                    n = len(homes[i]["families"])
                    out[i] = [
                        [round(100 * float(hb[b] + el[b])), int(ok[b])]
                        for b in range(at, at + n)
                    ]
                    at += n
            res.append([out[i] for i in range(len(homes))])
    text = json.dumps(res, separators=(",", ":"))
    packed = base64.b85encode(zlib.compress(text.encode(), 9)).decode()
    lines = [packed[i : i + 380] for i in range(0, len(packed), 380)]
    pytest.fail(
        "\n".join(f"Z{n:03d} {line}" for n, line in enumerate(lines)), pytrace=False
    )
