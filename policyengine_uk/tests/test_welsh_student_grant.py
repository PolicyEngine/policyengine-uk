"""Welsh Council Tax Reduction, WSI 2013/3029 Sch 7 and Sch 11 para 4."""

import numpy as np

from policyengine_uk.tests.test_student_income_properties import simulate


def family(grant, loan=0, reverse=False):
    people = [
        {
            "age": 30,
            "student_grant_counted_for_benefits": grant,
            "student_loan_counted_for_benefits": loan,
            "uc_student_income_assessment_periods": 9,
            "council_tax_benefit_reported": 100,
        },
        {"age": 5},
    ]
    return {
        "people": people[::-1] if reverse else people,
        "benunit": {
            "would_claim_uc": True,
            "claims_all_entitled_benefits": True,
            "uc_housing_costs_element": 0,
            "uc_deduction_rate": 0,
        },
        "household": {
            "region": "WALES",
            "country": "WALES",
            "council_tax": 1800,
            "savings": 0,
        },
    }


def test_grant_limits_and_order():
    # 39 x (£101.85 + £87.88 + £20.22) + £693 = £8,881.05.
    # £1,350 / 20% more exhausts the nine periods, leaving £450.
    grants = [8881.04, 8881.05, 8881.06, 15631.04, 15631.05, 15631.06]
    expected = [1800.0000, 1800.0000, 1799.9980, 450.0020, 450.0000, 450.0000]
    homes = [family(g, reverse=reverse) for reverse in (False, True) for g in grants]
    # A loan of £110 per period leaves no counted loan and removes the
    # grant deduction. £1,800 - 20% x (£8,700 - £8,188.05).
    homes.extend([family(8700, 990), family(8700), family(0)])
    sim = simulate(homes, 2026)
    np.testing.assert_allclose(
        sim.calculate("simulated_council_tax_reduction_benunit", 2026),
        expected * 2 + [1697.6100, 1800.0000, 1800.0000],
        atol=0.001,
        rtol=0,
    )


def test_entered_awards_stand():
    # £856.67 x 9 + £2,000 - £8,746.08 = £963.95 excess.
    sim = simulate([family(8700)], 2026, universal_credit=[2000])
    np.testing.assert_allclose(
        sim.calculate("simulated_council_tax_reduction_benunit", 2026),
        [1607.2100],
        atol=0.001,
        rtol=0,
    )
    sim = simulate([family(8700)], 2026, simulated_council_tax_reduction_benunit=[1234])
    assert (
        sim.calculate("simulated_council_tax_reduction_benunit", 2026)[0] == 1234.0000
    )


def test_partner_loan_and_grant_in_either_order():
    # 39 x (£159.85 + £87.88 + £20.22) = £10,450.05.
    # £12,000 less that allowance withdraws £309.99. With no loan the
    # £693 deduction restores £138.60. The other three periods have UC.
    homes = []
    for reverse in (False, True):
        for loan in (990, 0):
            home = family(12000)
            partner = {"age": 32, "student_loan_counted_for_benefits": loan}
            home["people"].insert(int(reverse), partner)
            homes.append(home)
    sim = simulate(homes, 2026)
    np.testing.assert_allclose(
        sim.calculate("simulated_council_tax_reduction_benunit", 2026),
        [1490.0100, 1628.6100] * 2,
        atol=0.001,
        rtol=0,
    )
