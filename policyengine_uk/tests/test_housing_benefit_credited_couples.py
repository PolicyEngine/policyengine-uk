"""SI 2006/213 B13, regs 70–71, Sch 3 paras 21–24 and Sch 4 para 10A."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def awards(year, *homes, allowance=None, bedrooms=2, rent=7800):
    situation = dict(people={}, benunits={}, households={})

    def dated(values):
        return {key: {year: value} for key, value in values.items()}

    for i, adults in enumerate(homes):
        members = []
        for j, adult in enumerate(adults):
            name = f"person{i}_{j}"
            members.append(name)
            situation["people"][name] = dated(dict(age=35, **adult))
        family = dict(
            would_claim_uc=False,
            housing_benefit_claimant_has_limited_capability_for_work=True,
            housing_benefit_permitted_work_disregard=0,
        )
        if allowance is not None:
            family["housing_benefit_applicable_amount"] = allowance
        home = dict(
            country="ENGLAND",
            tenure_type="RENT_FROM_HA" if year in (2015, 2017) else "RENT_FROM_COUNCIL",
            num_bedrooms=bedrooms,
            rent=rent,
        )
        situation["benunits"][f"family{i}"] = dict(members=members, **dated(family))
        situation["households"][f"home{i}"] = dict(members=members, **dated(home))
    return Simulation(situation=situation).calculate("housing_benefit", year)


def worker(pay, hours, **facts):
    return dict(
        employment_income=pay * 52,
        weekly_hours=hours,
        receives_limited_capability_for_work_credits=True,
        housing_benefit_reported=4000,
        **facts,
    )


def test_credited_worker_and_exempt_partner():
    pair = (
        worker(8.12, 0.5075),
        dict(employment_income=3120, weekly_hours=3.75, private_pension_income=9100),
    )
    # Both jobs fit £120/week. £9,048 × 75% − 65% × (£9,100 − £5,972.20).
    result = awards(2017, pair, pair[::-1], allowance=5972.20, bedrooms=3, rent=9048)
    assert result == pytest.approx([4752.9300, 4752.9300], abs=0.001)


@pytest.mark.parametrize(
    "first, second, hours, pension, expected",
    [
        # £6,708 less 65% of counted income above £7,397.
        # £180/week counted after the partner's £20.
        (20.01, 200, 16, 0, 5432.0500),
        # £7,280 + £163.51 × 52 − (£4,252.52 × 20% − £252).
        (50, 183.51, 15.99, 7280, 1646.4396),
        # The partner's entire pay fits £20. Only £7,800 counts.
        (50, 19.99, 16, 7800, 6446.0500),
    ],
)
def test_partner_allocation(first, second, hours, pension, expected):
    pair = (
        worker(first, first / 16),
        dict(
            employment_income=second * 52,
            weekly_hours=hours,
            private_pension_income=pension,
        ),
    )
    assert awards(2024, pair, allowance=7397)[0] == pytest.approx(expected, abs=0.001)


def test_calculated_allowance():
    # £5,850 less 65% of £923 (couple) or £754 (single).
    couple = (worker(45, 3), dict(private_pension_income=8320))
    single = (worker(45, 3, private_pension_income=5460),)
    assert awards(2024, couple, single, bedrooms=3) == pytest.approx(
        [5250.0500, 5359.9000], abs=0.001
    )


def test_lower_route_before_abolition():
    pair = (worker(20, 1.25), dict(private_pension_income=8580))
    # 65% × (£8,580 − £5,972.20) = £1,695.07. Only an entered allowance
    # settles the potential work-related component before April 2017.
    assert awards(2015, pair, allowance=5972.20)[0] == pytest.approx(
        5012.9300, abs=0.001
    )
    assert awards(2016, pair)[0] == pytest.approx(6104.9300, abs=0.001)


def test_support_and_partner_credits():
    pension = dict(private_pension_income=7800)
    both = (worker(45, 3), worker(20, 2, **pension))
    support = (worker(45, 3, uc_limited_capability_for_WRA=True), pension)
    esa = (worker(45, 3, esa_includes_support_component=True), pension)
    # £261.95 taper throughout. Keep full rent for possible missing support.
    assert awards(2024, both, support, esa, both[::-1]) == pytest.approx(
        [6446.0500, 7538.0500, 7538.0500, 6446.0500], abs=0.001
    )
    assert awards(2024, both, bedrooms=1)[0] == pytest.approx(7538.0500, abs=0.001)


def test_only_uncredited_partner_works():
    pair = (
        worker(0, 0, private_pension_income=7800),
        dict(employment_income=2340, weekly_hours=3),
    )
    # No replacement. £7,800 − 65% × (£7,800 + £2,340 − £520 − £7,397).
    assert awards(2024, pair, pair[::-1]) == pytest.approx(
        [6355.0500, 6355.0500], abs=0.001
    )


def test_couple_limits():
    # £403 pension excess. At or below £10 the standard covers all pay.
    # Outside both routes add (pay − £10) × 52 to the excess and retain rent.
    cases = [
        (9.99, 2, 7538.0500),
        (10, 2, 7538.0500),
        (10.01, 2, 6446.0500),
        (19.99, 16, 6446.0500),
        (20, 16, 6446.0500),
        (20.01, 16, 7199.7120),
        (183.49, 15.99, 6446.0500),
        (183.50, 15.99, 6446.0500),
        (183.51, 15.99, 1673.4120),
        (183.50, 16, 1673.7500),
        (183.50, 16.01, 1673.7500),
    ]
    homes = [
        (worker(pay, hours), dict(private_pension_income=7800))
        for pay, hours, _ in cases
    ]
    assert awards(2024, *homes, allowance=7397) == pytest.approx(
        [expected for _, _, expected in cases], abs=0.001
    )
