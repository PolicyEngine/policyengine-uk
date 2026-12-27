"""Throwaway: which entry settles each kind. Not for merging."""

from policyengine_uk.tests import test_m4_measure_3632 as base

p, SC, R, E4, J = base.p, base.SC, base.R, base.E4, base.J


def move(tag, pair, year, rent=9_000, **family):
    base.CASES[f"{tag}|{year}|E"] = (
        year,
        "E",
        [
            (
                [dict(q, is_liable_for_household_rent=i == 0) for i, q in enumerate(pair)],
                dict(would_claim_uc=True, **family),
            )
        ],
        dict(council_tax=0, tenure_type="RENT_FROM_COUNCIL", rent=rent),
    )


def test_checks():
    base.CASES.clear()
    off = {base.EXEMPT_WORK: False}
    for year in (2015, 2019, 2025):
        base.lodger("nd-esa-ordinary", [([p(45, 20), p(42)], E4)], (year,))
        base.lodger("nd-esa-exempt-entered", [([p(45, 20, **off), p(42)], E4)], (year,))
    base.tenant("cap-ordinary", [p(45, 20, True), p(42, sc=False)], **base.ESA)
    base.tenant("cap-exempt-entered", [p(45, 20, True, **off), p(42, sc=False)], **base.ESA)
    worker = dict(is_disabled_for_benefits=True)
    pip = dict(pip_dl_category="STANDARD")
    for year, esa in ((2025, 2_400), (2026, 1_200)):
        for tag, extra in (("flag", worker), ("pip", pip)):
            head = p(45, 20, False, **extra)
            move(f"uc-{tag}-family", [head, p(42, sc=False)], year, esa_income=esa)
            move(f"uc-{tag}-partner-reports", [head, p(42, sc=False, **{R: esa})], year)
            move(f"uc-{tag}-contrib", [head, p(42, sc=False, esa_contrib=esa)], year)
            move(f"uc-{tag}-no-esa", [p(45, 20, **extra), p(42)], year)
            move(
                f"uc-{tag}-entered",
                [dict(head, uc_limited_capability_for_WRA=False), p(42, sc=False)],
                year,
                esa_income=esa,
            )
    for year, keys in base.groups():
        for key, row in base.run(year, keys).items():
            short = {
                n: row.get(n)
                for n in (
                    "net_income",
                    "housing_benefit",
                    "universal_credit",
                    "#uc_limited_capability_for_WRA",
                    "#is_on_income_related_esa",
                )
                if n in row
            }
            print(f"@@ROW {key} {short}")
    raise AssertionError("printed")
