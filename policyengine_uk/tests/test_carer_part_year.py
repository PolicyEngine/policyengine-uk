"""Carer payments and Income Support in weeks with overlapping benefits."""

import pytest

from policyengine_uk import Simulation


def homes(year, country, adults, children=(), **family):
    def inputs(values):
        return {key: {year: value} for key, value in values.items()}

    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, adult in enumerate(adults):
        people = {f"a{i}": inputs(dict(age=35, **adult))}
        for age in children:
            people[f"c{i}_{age}"] = inputs(dict(age=age))
        situation["people"].update(people)
        situation["benunits"][f"b{i}"] = dict(members=list(people), **inputs(family))
        situation["households"][f"h{i}"] = dict(
            members=list(people), country={year: country}
        )
    return Simulation(situation=situation)


@pytest.mark.parametrize(
    "award,ma,weeks,paid,esa,due",
    [
        (40, 1638, 20, 1901.90, 0, 40),
        (40, 1146.60, 21, 2420.60, 0, 40),
        (40, 2311.92, 36, 1210.30, 0, 40),
        (52, 2247.70, 35, 2161.25, 95.55, 51),
    ],
)
def test_scottish_maternity_weeks(award, ma, weeks, paid, esa, due):
    # SSI 2023/302 regs 14A, 14B and 16. Only the separate ESA week
    # consumes a whole £86.45. MA leaves something in every paid week.
    facts = dict(
        carer_support_payment_pre_overlap=award * 86.45,
        carer_support_payment=paid,
        maternity_allowance=ma,
        maternity_allowance_weeks=weeks,
        esa_contrib=esa,
        carer_additional_people_count=1,
    )
    sim = homes(2026, "SCOTLAND", [facts, dict(facts, carer_additional_person_weeks=2)])
    assert sim.calculate("scottish_carer_supplement", 2026) == pytest.approx(
        [due * 11.70] * 2, abs=0.01
    )
    assert sim.calculate("carer_additional_person_payment", 2026) == pytest.approx(
        [due * 10.40, 20.80], abs=0.01
    )


@pytest.mark.parametrize("rate,due", [(86.44, 40), (86.45, 10), (86.46, 10)])
def test_maternity_boundary(rate, due):
    facts = dict(
        carer_support_payment_pre_overlap=40 * 86.45,
        carer_support_payment=40 * 86.45 - 30 * min(rate, 86.45),
        maternity_allowance=30 * rate,
        maternity_allowance_weeks=30,
        carer_additional_people_count=1,
    )
    sim = homes(2026, "SCOTLAND", [facts])
    assert sim.calculate("scottish_carer_supplement", 2026)[0] == pytest.approx(
        due * 11.70, abs=0.01
    )
    assert sim.calculate("carer_additional_person_payment", 2026)[0] == pytest.approx(
        due * 10.40, abs=0.01
    )


@pytest.mark.parametrize("reverse", [True, False])
def test_minimum_pension_overlap(reverse):
    # Even with no dates, 51 + 51 - 52 = 50 weeks coincide.
    # With two 26-week spells there is no guaranteed overlap.
    lengths = [51, 26, 0]
    if reverse:
        lengths.reverse()
    adults = [
        dict(
            carer_support_payment_pre_overlap=n * 86.45,
            war_widows_pension=n * 188.15,
            war_widows_pension_weeks=n,
            carer_additional_people_count=1,
        )
        for n in lengths
    ]
    sim = homes(2026, "SCOTLAND", adults)
    for name, rate in (
        ("carer_support_payment", 86.45),
        ("carer_additional_person_payment", 10.40),
        ("scottish_carer_supplement", 11.70),
    ):
        assert sim.calculate(name, 2026) == pytest.approx(
            [min(n, 52 - n) * rate for n in lengths], abs=0.01
        )


@pytest.mark.parametrize("award,pension,due", [(51, 51, 0), (26, 51, 0), (51, 50, 1)])
def test_common_end_with_maternity(award, pension, due):
    facts = dict(
        carers_allowance_pre_overlap=award * 83.30,
        war_widows_pension=pension * 160,
        war_widows_pension_weeks=pension,
        maternity_allowance=25 * 150,
        maternity_allowance_weeks=25,
    )
    sim = homes(2025, "ENGLAND", [facts], [0])
    assert sim.calculate("carers_allowance", 2025)[0] == pytest.approx(
        due * 83.30, abs=0.01
    )


@pytest.mark.parametrize("reported", [4706, 0])
def test_ni_maternity(reported):
    facts = dict(
        income_support_reported=reported,
        maternity_allowance=26 * 130,
        maternity_allowance_weeks=26,
        statutory_maternity_pay=26 * 130,
        statutory_maternity_pay_weeks=26,
    )
    sim = homes(
        2025,
        "NORTHERN_IRELAND",
        [facts],
        [0, 2],
        would_claim_IS=True,
        would_claim_uc=False,
    )
    # Each of the 52 weeks has £130 against £92.05.
    assert sim.calculate("income_support", 2025)[0] == pytest.approx(0, abs=0.01)
    assert sim.calculate("income_support_applicable_income", 2025)[0] == pytest.approx(
        52 * 130, abs=0.01
    )


def test_unknown_weeks_and_combined_deductions():
    facts = dict(
        carer_support_payment_pre_overlap=40 * 86.45,
        carer_support_payment=14 * 86.45,
        maternity_allowance=36 * 64.22,
        carer_additional_people_count=1,
    )
    # No timing evidence, so retain the existing 14-week estimate.
    adults = [facts] + [dict(facts, maternity_allowance_weeks=w) for w in (-1, 0, 53)]
    # Two payments can together cancel 30 weeks even though neither
    # reaches the £86.45 rate alone.
    adults.append(
        dict(
            facts,
            maternity_allowance=30 * 60,
            maternity_allowance_weeks=30,
            incapacity_benefit=30 * 30,
            carer_support_payment=10 * 86.45,
        )
    )
    sim = homes(2026, "SCOTLAND", adults)
    assert sim.calculate("carer_additional_person_payment", 2026) == pytest.approx(
        [14 * 10.40] * 4 + [10 * 10.40], abs=0.01
    )


@pytest.mark.parametrize("rate", [92.04, 92.05, 92.06])
def test_ni_maternity_only(rate):
    facts = dict(
        income_support_reported=4706,
        maternity_allowance=26 * rate,
        maternity_allowance_weeks=26,
    )
    sim = homes(
        2025,
        "NORTHERN_IRELAND",
        [facts],
        [0, 2],
        would_claim_IS=True,
        would_claim_uc=False,
    )
    assert sim.calculate("income_support", 2025)[0] == pytest.approx(
        26 * (92.05 + max(0, 92.05 - rate)), abs=0.01
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_pension_rate_in_unavoidable_weeks(reverse):
    # SSI 2023/302 reg 16. One week is clear, 50 have the pension.
    # At £86.44 each of those 50 still pays a penny and both additions.
    people, families, households = {}, {}, {}
    for i, rate in enumerate((86.44, 86.45, 86.46)):
        carer, partner = f"carer{i}", f"partner{i}"
        members = [partner, carer] if reverse else [carer, partner]
        for name in members:
            people[name] = {"age": {2026: 35}}
        people[carer].update(
            carer_support_payment_pre_overlap={2026: 51 * 86.45},
            war_widows_pension={2026: 51 * rate},
            war_widows_pension_weeks={2026: 51},
            carer_additional_people_count={2026: 1},
            maternity_allowance={2026: 0},
            maternity_allowance_weeks={2026: -1},
            carer_support_payment_weeks={2026: -1},
            carer_additional_person_weeks={2026: -1},
        )
        families[f"b{i}"] = dict(members=members)
        households[f"h{i}"] = dict(members=members, country={2026: "SCOTLAND"})
    sim = Simulation(
        situation=dict(people=people, benunits=families, households=households)
    )
    for name, amounts in (
        ("carer_support_payment", [86.9500, 86.4500, 86.4500]),
        ("scottish_carer_supplement", [596.7000, 11.7000, 11.7000]),
        ("carer_additional_person_payment", [530.4000, 10.4000, 10.4000]),
    ):
        expected = [[0, x] if reverse else [x, 0] for x in amounts]
        assert sim.calculate(name, 2026) == pytest.approx(sum(expected, []), abs=0.01)
