"""Care charges come off a carer's earnings for the earnings limit.

Social Security Benefit (Computation of Earnings) Regulations 1996 (SI
1996/2745) regs. 10(3)(b) and 13(3) and Schedule 3: what a carer pays for care
while at work comes off net earnings, up to half of them. Carer Support Payment
has the same rule (SSI 2023/302 Schedule 2). Weekly amounts are times 52. The
wages here are below the tax and National Insurance thresholds.
"""

import pytest

from policyengine_uk import Simulation

# Year: weekly allowance and earnings limit.
RULES = {
    2015: (62.10, 110),
    2017: (62.70, 116),
    2019: (66.15, 123),
    2021: (67.60, 128),
    2023: (76.75, 139),
    2024: (81.90, 151),
    2025: (83.30, 196),
    2026: (86.45, 204),
}


def simulate(year, homes, **options):
    """Each home is (nation, [families])."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for h, (nation, families) in enumerate(homes):
        members = []
        for f, family in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(family))]
            for name, person in zip(names, family):
                situation["people"][name] = {
                    variable: {year: value} for variable, value in person.items()
                }
            situation["benunits"][f"b{h}_{f}"] = {"members": names}
            members += names
        situation["households"][f"h{h}"] = {
            "members": members,
            "country": {year: nation},
        }
    return Simulation(situation=situation, **options)


def carer(pay=0, charges=0, **inputs):
    return {
        "age": 40,
        "care_hours": 35,
        "employment_income": pay * 52,
        "carers_allowance_care_charges": charges * 52,
        **inputs,
    }


def allowance(simulation, year):
    return (
        simulation.calculate("carers_allowance", year)
        + simulation.calculate("carer_support_payment", year)
    ).tolist()


def test_carer_who_pays_a_neighbour_in_each_nation():
    # £220 less £40 is £180 a week, below the £196 limit.
    homes = [
        (nation, [[carer(220, 40)]])
        for nation in ("ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND")
    ]
    simulation = simulate(2025, homes)
    # SR 1996/520 reg. 10(3)(b) and Schedule 3 also deduct the £40 in NI.
    assert allowance(simulation, 2025) == pytest.approx([83.30 * 52] * 4, abs=0.01)
    assert simulation.calculate("carers_allowance_earnings", 2025).tolist() == (
        pytest.approx([180 * 52] * 4, abs=0.01)
    )


@pytest.mark.parametrize("year", list(RULES))
def test_exact_limit_and_half_of_earnings(year):
    rate, limit = RULES[year]
    homes = [
        ("ENGLAND", [[carer(pay, charges)]])
        for pay, charges in (
            # Exactly at the limit after charges, and a penny over it.
            (limit + 20, 20),
            (limit + 20, 19.99),
            # No charges, and a negative amount, which counts as nil.
            (limit + 20, 0),
            (limit + 20, -20),
        )
    ]
    simulation = simulate(year, homes)
    assert allowance(simulation, year) == pytest.approx([rate * 52, 0, 0, 0], abs=0.01)


def test_charges_stop_at_half_of_net_earnings():
    homes = [("ENGLAND", [[carer(200, charges)]]) for charges in (100, 150, 500)]
    earnings = simulate(2025, homes).calculate("carers_allowance_earnings", 2025)
    assert earnings.tolist() == pytest.approx([100 * 52] * 3, abs=0.01)


def test_the_cap_uses_earnings_after_tax_and_national_insurance():
    # £21,000 of pay: tax (21,000 - 12,570) x 20% = £1,686 and National
    # Insurance (21,000 - 12,570) x 8% = £674.40, so net £18,639.60, or
    # £358.45 a week. Half is £179.23, below the limit of £196.
    homes = [
        ("ENGLAND", [[carer(0, 400, employment_income=21_000)]]),
        # £24,000: tax £2,286, National Insurance £914.40, net £20,799.60, or
        # £399.99 a week. Half is £199.99, above the limit.
        ("ENGLAND", [[carer(0, 400, employment_income=24_000)]]),
    ]
    simulation = simulate(2025, homes)
    earnings = simulation.calculate("carers_allowance_earnings", 2025)
    assert earnings.tolist() == pytest.approx([9_319.80, 10_399.80], abs=0.01)
    assert allowance(simulation, 2025) == pytest.approx([4_331.60, 0], abs=0.01)


def test_trading_profit_and_losses():
    homes = [
        # £10,400 of profit is below the tax and Class 4 thresholds.
        ("ENGLAND", [[carer(0, 40, self_employment_income=10_400)]]),
        # A loss leaves the pay alone.
        ("ENGLAND", [[carer(220, 40, self_employment_income=-5_000)]]),
        ("ENGLAND", [[carer(0, 40)]]),
    ]
    earnings = simulate(2025, homes).calculate("carers_allowance_earnings", 2025)
    assert earnings.tolist() == pytest.approx([160 * 52, 180 * 52, 0], abs=0.01)


def test_couple_and_second_family():
    homes = [
        # The partner's charges are not the carer's.
        (
            "ENGLAND",
            [[carer(220), {"age": 41, "carers_allowance_care_charges": 9_000}]],
        ),
        # Nor are another family's.
        (
            "WALES",
            [
                [carer(220)],
                [{"age": 70, "carers_allowance_care_charges": 9_000}],
                [carer(220, 40)],
            ],
        ),
    ]
    assert allowance(simulate(2025, homes), 2025) == pytest.approx(
        [0, 0, 0, 0, 83.30 * 52], abs=0.01
    )


def test_a_reform_of_the_share():
    reform = {"gov.dwp.carers_allowance.care_charges_maximum_share": {"2025": 0.1}}
    simulation = simulate(2025, [("ENGLAND", [[carer(220, 40)]])], reform=reform)
    # A tenth of £220 is £22, so £198 is still above £196.
    assert simulation.calculate("carers_allowance_earnings", 2025)[0] == pytest.approx(
        198 * 52, abs=0.01
    )
    assert allowance(simulation, 2025) == [0]


@pytest.mark.parametrize("reverse", [False, True])
def test_ni_care_charges_use_pay_first(reverse):
    # £300 off £600 pay, then £200 off £10,600 profit. The partner and
    # second household have no charge, even with zero explicitly supplied.
    mixed = carer(employment_income=600, self_employment_income=10600)
    family = [dict(mixed, carers_allowance_care_charges=500), mixed]
    if reverse:
        family.reverse()
    homes = [("NORTHERN_IRELAND", [family]), ("NORTHERN_IRELAND", [[mixed]])]
    simulation = simulate(2026, homes)
    # £300 / 52 + £10,400 * 7 / 365 = £205.22 after dropping subpennies.
    # With no charge £600 / 52 + £10,600 * 7 / 365 gives £214.82.
    excess = [1.2200, 10.8200]
    if reverse:
        excess.reverse()
    assert simulation.calculate(
        "carers_allowance_weekly_earnings_above_limit", 2026
    ).tolist() == pytest.approx(excess + [10.8200], abs=0.001)
