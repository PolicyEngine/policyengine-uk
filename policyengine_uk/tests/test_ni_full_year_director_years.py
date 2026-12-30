"""Which years have their own National Insurance rates for directors.

The Class 1 rates changed during 2022-23 and 2023-24. For those years the law
gives directors one rate for the whole year: the Health and Social Care Levy
(Repeal) Act 2022 Sch. para 5 and the National Insurance Contributions
(Reduction in Rates) Act 2023 Sch. para 1.
"""

import itertools

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

CLASS_1 = "gov.hmrc.national_insurance.class_1"
EMPLOYER_RATE = f"{CLASS_1}.employer_scale[1].rate"
SECONDARY_THRESHOLD = f"{CLASS_1}.employer_scale[1].threshold"
UNDER_21_THRESHOLD = f"{CLASS_1}.thresholds.upper_secondary_threshold"
SACRIFICE_CAP = "gov.hmrc.national_insurance.salary_sacrifice_pension_cap"
PENSION_EXEMPTION = (
    "gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions"
)
SCHEDULES = {
    2022: "full_year_category_a_2022_23",
    2023: "full_year_category_a_2023_24",
}
DIRECTOR_EMPLOYER_RATE = f"{CLASS_1}.directors.{SCHEDULES[2022]}.employer_rate"


def two_employees(year, reform=None, directors=(True, False), pay=30_000):
    """A full-year director and another employee, each with the same pay.
    ``directors`` of None leaves the input out."""
    people = {
        name: {
            "age": {year: 40},
            "employment_income": {year: pay},
            **(
                {}
                if directors is None
                else {"is_full_year_category_a_director": {year: director}}
            ),
        }
        for name, director in zip(("director", "employee"), directors or (None, None))
    }
    return Simulation(
        situation={
            "people": people,
            "benunits": {f"{name}_unit": {"members": [name]} for name in people},
            "households": {f"{name}_home": {"members": [name]} for name in people},
        },
        reform=reform,
    )


def test_only_two_years_have_a_director_schedule():
    system = CountryTaxBenefitSystem()
    for year in range(2015, 2031):
        directors = system.parameters(
            str(year)
        ).gov.hmrc.national_insurance.class_1.directors
        in_effect = [name for name in SCHEDULES.values() if directors[name].in_effect]
        assert in_effect == ([SCHEDULES[year]] if year in SCHEDULES else [])
    scale = (
        system.parameters("2023")
        .gov.hmrc.national_insurance.class_1.directors[SCHEDULES[2023]]
        .employee_scale
    )
    assert scale.thresholds == [0, 12_570, 50_270]
    assert scale.rates == [0, 0.115, 0.02]


@pytest.mark.parametrize(
    "path, expected_pay",
    [
        # A director's employer pays 14.53% whatever the ordinary rate is, so
        # only the other employee's pay changes. Their employer's cost is
        # 30,000 + 20,900 x 15.05% = 33,145.45, and pay at the same cost is
        # (33,145.45 + 16% x 9,100) / 1.16 = 29,828.84.
        (f"{CLASS_1}.employer_scale[1].rate", [30_000, 29_828.84]),
        # The director's employer's cost is 30,000 + 20,900 x 14.53% =
        # 33,036.77, and pay is (33,036.77 + 16% x 9,100) / 1.16 = 29,735.15.
        (
            f"{CLASS_1}.directors.{SCHEDULES[2022]}.employer_rate",
            [29_735.15, 30_000],
        ),
    ],
)
def test_fixed_employer_cost_uses_each_persons_own_rate(path, expected_pay):
    """Raise one 2022-23 employer rate to 16% and hold employer cost fixed."""
    simulation = two_employees(2022, reform={path: {"2022-01-01.2100-12-31": 0.16}})
    cost = [33_036.77, 33_145.45]
    for variable, expected in [
        ("baseline_employer_cost", cost),
        ("adjusted_employer_cost", cost),
        ("employment_income", expected_pay),
    ]:
        np.testing.assert_allclose(
            simulation.calculate(variable, 2022), expected, rtol=0, atol=0.02
        )


@pytest.mark.parametrize("year", [2021, 2022, 2023, 2024])
@pytest.mark.parametrize("directors", [None, (False, False), (True, False)])
def test_no_reform_leaves_two_peoples_pay_alone(year, directors):
    """Pay changes only where a reform changes an employer rate. In 2022-23 the
    rate is an amount for each person, and it must be compared as one."""
    simulation = two_employees(year, directors=directors)
    change = simulation.calculate("employer_ni_fixed_employer_cost_change", year)
    assert np.all(change == 0)
    pay = simulation.calculate("employment_income", year)
    assert pay.tolist() == [30_000, 30_000]


def simulate(people, year, reform=None, unit=None):
    """Each person alone in a household. ``reform`` maps paths to values, and
    ``unit`` holds inputs for every benefit unit."""
    return Simulation(
        situation={
            "people": {
                f"person_{i}": {name: {year: value} for name, value in person.items()}
                for i, person in enumerate(people)
            },
            "benunits": {
                f"unit_{i}": {
                    "members": [f"person_{i}"],
                    **{name: {year: value} for name, value in (unit or {}).items()},
                }
                for i in range(len(people))
            },
            "households": {
                f"home_{i}": {"members": [f"person_{i}"]} for i in range(len(people))
            },
        },
        reform=reform
        and {
            path: {f"{year}-01-01.2100-12-31": value} for path, value in reform.items()
        },
    )


SACRIFICER = {
    "age": 40,
    "employment_income": 30_000,
    "pension_contributions_via_salary_sacrifice": 6_000,
}
DIRECTOR = {**SACRIFICER, "is_full_year_category_a_director": True}
UNDER_21 = {**SACRIFICER, "age": 20, "employment_income": 55_000}


@pytest.mark.parametrize(
    "reform, director_pay, employee_pay",
    [
        # The cap makes 4,000 of the sacrifice liable. On its own it takes
        # 0.16% off everyone's pay (salary_sacrifice_broad_base_haircut), which
        # leaves 29,952. Where the employer's rate changes too, pay holds the
        # whole employer cost fixed instead. For the director that is 33,036.77,
        # and pay is (33,036.77 + 16% x (9,100 - 4,000)) / 1.16 = 29,183.42.
        ({DIRECTOR_EMPLOYER_RATE: 0.16}, 29_183.42, 29_952),
        # For the employee it is 33,145.45, and pay is
        # (33,145.45 + 16% x (9,100 - 4,000)) / 1.16 = 29,277.11.
        ({EMPLOYER_RATE: 0.16}, 29_952, 29_277.11),
        # Neither person's threshold changes, only that of the person under 21.
        ({UNDER_21_THRESHOLD: 500}, 29_952, 29_952),
    ],
)
def test_a_cap_and_somebody_elses_schedule(reform, director_pay, employee_pay):
    """A change in one person's employer schedule leaves the others' pay as the
    cap alone sets it."""
    pay = simulate(
        [DIRECTOR, SACRIFICER, UNDER_21], 2022, {SACRIFICE_CAP: 2_000, **reform}
    ).calculate("employment_income", 2022)
    np.testing.assert_allclose(pay[:2], [director_pay, employee_pay], atol=0.02)


REFORMS = {
    "employer rate": {EMPLOYER_RATE: 0.16},
    "director rate": {DIRECTOR_EMPLOYER_RATE: 0.16},
    "threshold": {SECONDARY_THRESHOLD: 100},
    "threshold under 21": {UNDER_21_THRESHOLD: 500},
    "pension exemption": {PENSION_EXEMPTION: False},
}


def drawn_people(seed, count):
    """Directors and employees of every age group, with pay on both sides of
    the thresholds."""
    rng = np.random.default_rng(seed)
    return [
        {
            "age": int(rng.choice([18, 20, 21, 24, 25, 40, 60])),
            "is_apprentice": bool(rng.random() < 0.3),
            "is_full_year_category_a_director": bool(rng.random() < 0.5),
            "employment_income": round(rng.choice([15_000, 60_000]) * rng.random(), 2)
            + 1,
            "pension_contributions_via_salary_sacrifice": round(
                float(rng.choice([0, 8_000]) * rng.random()), 2
            ),
            "employer_pension_contributions": round(
                float(rng.choice([0, 5_000]) * rng.random()), 2
            ),
        }
        for _ in range(count)
    ]


OUTPUTS = [
    "employer_ni_fixed_employer_cost_change",
    "employment_income",
    "baseline_employer_cost",
    "adjusted_employer_cost",
    "ni_class_1_employer",
    "ni_class_1_employee",
]


@pytest.mark.parametrize(
    "names",
    [
        *((name,) for name in REFORMS),
        # Each of these pairs leaves one group's own schedule alone.
        ("director rate", "threshold under 21"),
        ("employer rate", "threshold under 21"),
    ],
)
def test_each_group_is_the_same_alone_and_beside_the_others(names):
    """To the last bit, for directors, other people and people under 21, where
    a reform changes one or two parts of the employer charge and the salary
    sacrifice cap."""
    reform = {SACRIFICE_CAP: 2_000}
    for name in names:
        reform |= REFORMS[name]
    groups = [[], [], []]
    for person in [
        DIRECTOR,
        SACRIFICER,
        UNDER_21,
        *drawn_people(len("".join(names)), 40),
    ]:
        under_21 = person["age"] < 21
        director = person.get("is_full_year_category_a_director", False)
        groups[2 if under_21 else int(director)].append(person)
    together = simulate(sum(groups, []), 2022, reform)
    first = 0
    for group in groups:
        alone = simulate(group, 2022, reform)
        for variable in OUTPUTS:
            np.testing.assert_array_equal(
                together.calculate(variable, 2022)[first : first + len(group)],
                alone.calculate(variable, 2022),
            )
        first += len(group)


def own_schedule(person, reform):
    """The employer's rate, annual threshold and pension exemption in 2022-23."""
    if person["is_full_year_category_a_director"]:
        rate = reform.get(DIRECTOR_EMPLOYER_RATE, 0.1453)
    else:
        rate = reform.get(EMPLOYER_RATE, 0.1505)
    weekly = reform.get(SECONDARY_THRESHOLD, 175)
    if person["age"] < 21:
        weekly = max(weekly, reform.get(UNDER_21_THRESHOLD, 966.73))
    if person["is_apprentice"] and person["age"] < 25:
        weekly = max(weekly, 966.73)
    return rate, weekly * 52, reform.get(PENSION_EXEMPTION, True)


@pytest.mark.parametrize(
    "names, cap",
    [
        *((c, 2_000) for n in (1, 2) for c in itertools.combinations(REFORMS, n)),
        (tuple(REFORMS), 2_000),
        (tuple(REFORMS), None),
    ],
)
def test_pay_follows_each_persons_own_schedule(names, cap):
    """Against the rule worked out here, person by person, in 64 bits."""
    reform = {} if cap is None else {SACRIFICE_CAP: cap}
    for name in names:
        reform |= REFORMS[name]
    people = drawn_people(len(names) + len(names[0]), 60)

    expected = []
    for person in people:
        pay = person["employment_income"]
        pension = person["employer_pension_contributions"]
        rate, threshold, exempt = own_schedule(person, {})
        new_rate, new_threshold, new_exempt = own_schedule(person, reform)
        # The cap's effect on everyone's pay.
        pay_with_cap = pay if cap is None else pay * (1 - 0.0016)
        if (rate, threshold, exempt) == (new_rate, new_threshold, new_exempt):
            expected.append(pay_with_cap)
            continue
        # Current law: pensions are exempt and no sacrifice is liable.
        cost = pay + rate * max(pay - threshold, 0)
        sacrifice = person["pension_contributions_via_salary_sacrifice"]
        excess = 0 if cap is None else max(sacrifice - cap, 0)
        # The rest of the charge starts at this much pay.
        start = new_threshold - excess - (0 if new_exempt else pension)
        new_pay = cost if cost <= start else (cost + new_rate * start) / (1 + new_rate)
        expected.append(max(new_pay, 0))
    pay = simulate(people, 2022, reform).calculate("employment_income", 2022)
    np.testing.assert_allclose(pay, expected, rtol=0, atol=0.03)


@pytest.mark.parametrize("rate", [0, 0.1505, 0.173, 0.18])
def test_the_rate_for_directors_leaves_others_as_with_one_rate(rate):
    """In 2022-23 each person has their own employer rate. For everyone but a
    director the results are, to the last bit, those of a single rate."""
    pay = np.float32(np.linspace(500, 300_000, 200).round(2))
    people = [{"age": 40, "employment_income": float(x)} for x in pay]
    simulation = simulate(people, 2022, {EMPLOYER_RATE: rate, SACRIFICE_CAP: 1e6})
    cost = pay + 0.1505 * np.maximum(pay - np.float32(9_100), 0)
    charge_starts = np.float32(9_100)
    new_pay = np.where(
        cost <= charge_starts, cost, (cost + rate * charge_starts) / (1 + rate)
    )
    assert new_pay.dtype == np.float32
    haircut = -pay * 0.0016
    previous = pay + haircut
    change = 0 if rate == 0.1505 else np.where(pay > 0, new_pay - previous, 0)
    np.testing.assert_array_equal(
        simulation.calculate("employer_ni_fixed_employer_cost_change", 2022),
        change * np.ones_like(pay),
    )


def test_employee_on_a_high_pay_at_a_rate_of_18_percent():
    """250,000 + 240,900 x 15.05% = 286,255.45, and pay at that cost is
    (286,255.45 + 18% x 9,100) / 1.18 = 243,977.50."""
    person = {"age": 40, "employment_income": 250_000}
    simulation = simulate([person], 2022, {EMPLOYER_RATE: 0.18})
    pay = simulation.calculate("employment_income", 2022)
    np.testing.assert_allclose(pay, [243_977.5], rtol=0, atol=0.01)


@pytest.mark.parametrize("year", [2022, 2023])
def test_a_director_schedule_leaves_other_people_alone_to_the_last_bit(year):
    """Against the same year with the director schedules switched off."""
    people = [
        {**person, "is_full_year_category_a_director": False}
        for person in drawn_people(year, 60)
    ]
    off = {
        f"{CLASS_1}.directors.{name}.in_effect": False for name in SCHEDULES.values()
    }
    with_schedule = simulate(people, year)
    without = simulate(people, year, off)
    for variable in [
        *OUTPUTS,
        "salary_sacrifice_pension_ni_employee",
        "esa_exempt_work_earnings",
    ]:
        np.testing.assert_array_equal(
            with_schedule.calculate(variable, year), without.calculate(variable, year)
        )


def test_employer_rate_reform_without_directors():
    """Neither person has the director input. 30,000 + 20,900 x 15.05% =
    33,145.45, and pay at that cost with a 16% rate is 29,828.84. Employee NI
    without the reform is the same for both: 12 months of (2,500 less 52/12 of
    190) x 13.25% on the April threshold."""
    path = f"{CLASS_1}.employer_scale[1].rate"
    reform = {path: {"2022-01-01.2100-12-31": 0.16}}
    pay = two_employees(2022, reform=reform, directors=None).calculate(
        "employment_income", 2022
    )
    np.testing.assert_allclose(pay, [29_828.84] * 2, rtol=0, atol=0.02)
    employee = two_employees(2022, directors=None).calculate(
        "ni_class_1_employee", 2022
    )
    np.testing.assert_allclose(
        employee, [(30_000 - 190 * 52) * 0.1325] * 2, rtol=0, atol=0.02
    )


@pytest.mark.parametrize(
    "year, director, employee",
    [
        # 30,000 of pay, less 3,486 of income tax and the contributions:
        # (30,000 - 12,570) x 11.5% = 2,004.45 for the director and
        # (30,000 - 12,569.96) x 12% = 2,091.60 for the employee.
        (2023, (30_000 - 3_486 - 2_004.45) / 52, (30_000 - 3_486 - 2_091.6048) / 52),
        # (30,000 - 11,908) x 12.73% = 2,303.11 for the director and
        # (30,000 - 9,880) x 13.25% = 2,665.90 for the employee.
        (2022, (30_000 - 3_486 - 2_303.1116) / 52, (30_000 - 3_486 - 2_665.90) / 52),
        # No schedule for directors: (30,000 - 12,569.96) x 8% for both.
        (2024, (30_000 - 3_486 - 1_394.4032) / 52, (30_000 - 3_486 - 1_394.4032) / 52),
    ],
)
def test_esa_takes_a_directors_own_contributions_off_pay(year, director, employee):
    simulation = two_employees(year)
    earnings = simulation.calculate("esa_exempt_work_earnings", year)
    np.testing.assert_allclose(earnings, [director, employee], rtol=0, atol=0.002)


def test_an_ordinary_rate_reform_leaves_a_directors_esa_earnings_alone():
    path = f"{CLASS_1}.employee_scale[1].rate"
    reform = {path: {"2023-01-01.2100-12-31": 0.2}}
    earnings = two_employees(2023, reform=reform).calculate(
        "esa_exempt_work_earnings", 2023
    )
    # The director as before. The employee: (30,000 - 12,569.96) x 20%.
    expected = [(30_000 - 3_486 - 2_004.45) / 52, (30_000 - 3_486 - 3_486.008) / 52]
    np.testing.assert_allclose(earnings, expected, rtol=0, atol=0.002)


def test_a_directors_smaller_contributions_can_end_carers_allowance():
    """13,000 of pay less 86 of income tax, half of 11,270 of pension
    contributions and Class 1. The limit is 139 x 52 = 7,228 a year."""
    carer = {
        "age": 40,
        "employment_income": 13_000,
        "personal_pension_contributions": 11_270,
        "care_hours": 40,
    }
    simulation = simulate(
        [{**carer, "is_full_year_category_a_director": True}, carer], 2023
    )
    before_class_1 = 13_000 - 86 - 11_270 / 2
    for variable, expected in [
        # 430 x 11.5% for the director and 430.04 x 12% for the employee.
        (
            "carers_allowance_earnings",
            [before_class_1 - 49.45, before_class_1 - 51.6048],
        ),
        ("carers_allowance", [0, 76.75 * 52]),
    ]:
        np.testing.assert_allclose(
            simulation.calculate(variable, 2023), expected, rtol=0, atol=0.01
        )


def test_a_person_past_pension_age_has_no_contributions_taken_off():
    """No Class 1 is due from State Pension age, director or not."""
    year = 2023
    people = {
        name: {
            "age": {year: 70},
            "employment_income": {year: 30_000},
            "is_full_year_category_a_director": {year: director},
        }
        for name, director in (("director", True), ("employee", False))
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {f"{name}_unit": {"members": [name]} for name in people},
            "households": {f"{name}_home": {"members": [name]} for name in people},
        }
    )
    earnings = simulation.calculate("esa_exempt_work_earnings", year)
    np.testing.assert_allclose(
        earnings, [(30_000 - 3_486) / 52] * 2, rtol=0, atol=0.002
    )


@pytest.mark.parametrize("rate", [None, 0.2, np.float64(0.2)], ids=str)
def test_an_ordinary_rate_reform_never_ends_a_directors_esa(rate):
    """14,813.04 of pay less 448.608 of tax, 2,243.04 x 11.5% = 257.9496 and half
    of 10,844.96 of pension contributions is 167.00005 a week. To a hundredth of
    a penny that is the 167 limit, so the award of 5,000 stays. The rate is for
    other employees, whatever kind of number holds it."""
    director = {
        "age": 40,
        "employment_income": 14_813.04,
        "personal_pension_contributions": 10_844.96,
        "hours_worked": 780,
        "esa_income_reported": 5_000,
        "is_full_year_category_a_director": True,
    }
    reform = rate and {f"{CLASS_1}.employee_scale[1].rate": rate}
    for people in ([director], [director, {"age": 40, "employment_income": 30_000}]):
        simulation = simulate(people, 2023, reform, {"would_claim_uc": False})
        earnings = simulation.calculate("esa_exempt_work_earnings", 2023)
        assert earnings[0] == pytest.approx(167, abs=0.0001)
        assert simulation.calculate("esa_income", 2023)[0] == 5_000


@pytest.mark.parametrize("year", [2022, 2023])
@pytest.mark.parametrize("number", [float, np.float64])
def test_ordinary_rates_leave_directors_alone_to_the_last_bit(year, number):
    """Only the kind of number that holds the rate differs between the two."""
    people = [
        {**person, "is_full_year_category_a_director": True}
        for person in drawn_people(year, 40)
    ] + [
        {"age": 40, "employment_income": pay, "is_full_year_category_a_director": True}
        for pay in (100, 9_100, 238_000, 1_000_000)
    ]
    # The cap makes the salary sacrifice amounts and pay changes run.
    base = {SACRIFICE_CAP: 1_000}
    if year == 2022:
        base[DIRECTOR_EMPLOYER_RATE] = 0.16
    ordinary = {
        EMPLOYER_RATE: number(0.18),
        f"{CLASS_1}.employee_scale[1].rate": number(0.2),
        f"{CLASS_1}.employee_scale[2].rate": number(0.05),
    }
    # In 2023-24 everyone shares the employer rate.
    if year == 2023:
        del ordinary[EMPLOYER_RATE]
    without = simulate(people, year, base)
    with_reform = simulate(people, year, {**base, **ordinary})
    for variable in [
        *OUTPUTS,
        "salary_sacrifice_pension_ni_employee",
        "salary_sacrifice_pension_ni_employer",
        "esa_exempt_work_earnings",
    ]:
        np.testing.assert_array_equal(
            with_reform.calculate(variable, year),
            without.calculate(variable, year),
            err_msg=variable,
        )


@pytest.mark.parametrize(
    "birthday,claim,limit",
    [
        (19821006, "claims_veteran_employer_ni_relief", 50_270),
        (19821006, "claims_special_tax_site_employer_ni_relief", 25_000),
    ],
)
def test_director_annual_employer_rate_after_zero_rate_relief(birthday, claim, limit):
    """Reg 8 annual period, 2022 Repeal Act Sch para 5 and NIC Act 2022 s.8."""
    payments = [60_000] + [limit + delta for delta in (-0.01, 0, 0.01)]
    people = [
        {
            "age": 2022 - birthday // 10_000,
            "date_of_birth": birthday,
            "is_full_year_category_a_director": True,
            "employment_income": pay,
            claim: True,
        }
        for pay in payments
    ]
    expected = [0.1453 * max(pay - limit, 0) for pay in payments]
    simulation = simulate(people, 2022)
    assert simulation.calculate("ni_class_1_employer", 2022) == pytest.approx(
        expected, abs=0.01
    )
    assert simulation.calculate("adjusted_employer_cost", 2022) == pytest.approx(
        np.add(payments, expected), abs=0.01
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_director_carers_weekly_pence(reverse):
    from policyengine_uk.tests.test_esa_permitted_work_exact_limit import simulate

    # £1,429.66505 rounds up. The Scottish director reaches pension
    # age before the last payday: (£50,094 - £12,570) x 11.5%.
    london = dict(
        employment_income=25_001.87,
        employee_pension_contributions=24_001.87,
        carers_allowance_care_charges=4_342.75,
    )
    scotland = dict(
        age=65,
        date_of_birth=19580307,
        employment_income=54_648,
        personal_pension_contributions=54_648,
        carers_allowance_care_charges=4_789.58,
    )
    cases = [(london, "LONDON"), (scotland, "SCOTLAND")]
    if reverse:
        cases.reverse()
    families = [
        (
            [dict(person, care_hours=40, is_full_year_category_a_director=True)],
            {},
            {"region": region},
        )
        for person, region in cases
    ]
    sim = simulate(2023, families + [([{}], {}, {})])
    np.testing.assert_array_equal(
        sim.calculate("carers_allowance", 2023),
        [0, 3991, 0] if reverse else [3991, 0, 0],
    )
