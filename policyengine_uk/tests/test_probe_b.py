import pytest

from policyengine_uk import Simulation

RATES = "gov.hmrc.student_loans.interest_rates"


def sim(year, people, region="LONDON", reform=None):
    names = [f"p{i}" for i in range(len(people))]
    return Simulation(
        situation={
            "people": {
                n: {"age": {year: 30}, **{k: {year: v} for k, v in p.items()}}
                for n, p in zip(names, people)
            },
            "benunits": {f"b{n}": {"members": [n]} for n in names},
            "households": {"h": {"members": names, "region": {year: region}}},
        },
        reform=reform,
    )


def pay(x):
    return {"employment_income": x}


def test_people_side_by_side_are_capped_one_by_one():
    # RPI 7.85%: the first is 0.05 over the cap of 7.8 in April and May, so not
    # capped. The second is charged 10.85% and is capped from April to August.
    s = sim(2024, [pay(20_000), pay(100_000), {"self_employment_income": -5_000.0}],
            reform={f"{RATES}.rpi_to_march": {"2024": 0.0785}})
    got = s.calculate("plan_2_interest_rate", 2024)
    capped = (2 * 0.078 + 2 * 0.079 + 0.08 + 7 * 0.1085) / 12
    assert got.tolist() == pytest.approx([0.0785, capped, 0.0785], abs=1e-6)


def test_the_lower_threshold_is_exact_for_the_6_per_cent_cap():
    s = sim(2026, [pay(29_385), pay(29_400)], reform={f"{RATES}.rpi_to_march": {"2026": 0.07}})
    at, above = s.calculate("plan_2_interest_rate", 2026)
    assert at == pytest.approx(0.07, abs=1e-6)
    assert above == pytest.approx((5 * 0.07 + 7 * 0.06) / 12, abs=1e-4)


def test_the_trigger_can_be_reformed_and_starts_in_december_2023():
    rpi = {f"{RATES}.rpi_to_march": {"2024": 0.0795}}
    s = sim(2024, [pay(20_000)], reform={**rpi, f"{RATES}.market_rate_cap_trigger": {"2024": 0.002}})
    assert s.calculate("plan_5_interest_rate", 2024)[0] == pytest.approx(0.0795, abs=1e-6)
    # 7.55%: 0.05 over December's cap of 7.5 and under January's. Before that
    # 6.9, 7.1 and 7.3 cap it.
    s = sim(2023, [pay(20_000)], reform={f"{RATES}.rpi_to_march": {"2023": 0.0755}})
    assert s.calculate("plan_5_interest_rate", 2023)[0] == pytest.approx(
        (2 * 0.069 + 3 * 0.071 + 3 * 0.073 + 4 * 0.0755) / 12, abs=1e-6
    )


@pytest.mark.parametrize("region", ["SCOTLAND", "NORTHERN_IRELAND", "WALES"])
@pytest.mark.parametrize("year", [2010, 2023, 2026, 2035])
def test_other_nations_and_years(region, year):
    s = sim(year, [pay(20_000), pay(100_000)], region)
    one, two, four, five, pg = (
        s.calculate(f"{p}_interest_rate", year)
        for p in ("plan_1", "plan_2", "plan_4", "plan_5", "postgraduate")
    )
    assert (one == four).all() and two[0] == five[0]
    assert two[1] == pytest.approx(pg[1], abs=1e-6)
    assert (one <= five[0] + 1e-6).all() or year == 2023


BEFORE_AFTER = {
    2015: (1.57, 4.57, 1.15), 2016: (1.31, 4.31, 1.16), 2017: (2.48, 5.48, 1.37),
    2018: (3.22, 6.22, 1.64), 2019: (2.78, 5.78, 1.62), 2020: (2.52, 5.52, 1.20),
    2021: (1.96, 4.77, 1.21), 2022: (4.40, 5.65, 2.87), 2023: (7.28, 7.28, 5.79),
    2024: (5.79, 7.54, 5.05), 2025: (3.66, 6.66, 3.66), 2026: (3.73, 6.08, 3.73),
    2027: (4.23, 6.77, 4.23),
}


@pytest.mark.parametrize("year", BEFORE_AFTER)
def test_the_table(year):
    s = sim(year, [pay(20_000), pay(100_000)])
    low, high = s.calculate("plan_2_interest_rate", year)
    one = s.calculate("plan_1_interest_rate", year)[0]
    assert [100 * low, 100 * high, 100 * one] == pytest.approx(BEFORE_AFTER[year], abs=0.0051)
