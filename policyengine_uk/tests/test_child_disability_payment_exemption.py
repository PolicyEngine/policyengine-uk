"""Council Tax Reduction, non-dependant deductions for 2026-27."""

import pytest

from policyengine_uk import Simulation


def reduction(country, cdp):
    people = {
        "applicant": {"age": {2026: 70}, "is_claimant_or_partner": {2026: True}},
        "partner": {
            "age": {2026: 18},
            "is_claimant_or_partner": {2026: True},
            "cdp_care": {2026: cdp},
        },
        "son": {
            "age": {2026: 40},
            "employment_income": {2026: 20_000},
            "hours_worked": {2026: 20 * 52},
        },
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "couple": {
                    "members": ["applicant", "partner"],
                    "would_claim_uc": {2026: False},
                },
                "worker": {"members": ["son"], "would_claim_uc": {2026: False}},
            },
            "households": {
                "home": {
                    "members": list(people),
                    "country": {2026: country},
                    "council_tax": {2026: 2_000},
                }
            },
        }
    )
    return simulation.calculate("council_tax_reduction", 2026)[0]


# £20,000 / 52 = £384.62 a week. Apply the second earnings band in
# SI 2012/2885 Sch 1 para 8, WSI 2013/3029 Sch 1 para 3 and SSI 2012/319 reg 48.
CDP = 30.30 * 52


def test_english_applicant_with_partner_of_18():
    assert reduction("ENGLAND", CDP) == pytest.approx(2_000 - 10.60 * 52)


def test_welsh_applicant_with_partner_of_18():
    assert reduction("WALES", CDP) == pytest.approx(2_000 - 13.35 * 52)


def test_scottish_applicant_with_partner_of_18():
    assert reduction("SCOTLAND", CDP) == pytest.approx(2_000)


@pytest.mark.parametrize(
    "country,weekly", [("ENGLAND", 10.60), ("WALES", 13.35), ("SCOTLAND", 10.95)]
)
def test_without_payment(country, weekly):
    assert reduction(country, 0) == pytest.approx(2_000 - weekly * 52)


# Each row is a separate one-person household. Only one award is supplied.
COMMON = (
    "is_blind",
    "attendance_allowance",
    "dla_sc",
    "pip_dl",
    "armed_forces_independence_payment",
)
ADP = "adp_daily_living"
CHILD = "cdp_care"


def check_awards(year, schemes):
    people, families, homes = {}, {}, {}
    expected = {}
    for country, area, age, additions in schemes:
        for award in (*COMMON, ADP, CHILD):
            key = f"{area}_{age}_{award}"
            people[key] = {"age": {year: age}, award: {year: 1}}
            families[key] = {"members": [key], "would_claim_uc": {year: False}}
            homes[key] = {
                "members": [key],
                "country": {year: country},
                "local_authority": {year: area},
            }
            expected[key] = award in COMMON or award in additions
    simulation = Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )
    exempt = simulation.calculate(
        "council_tax_reduction_applicant_has_non_dep_exemption", year
    )
    assert dict(zip(simulation.populations["benunit"].ids, exempt)) == expected


def test_benefits_by_scheme():
    schemes = []
    for age in (40, 70):
        schemes.extend(
            [
                ("WALES", "CARDIFF", age, ()),
                ("SCOTLAND", "CITY_OF_EDINBURGH", age, (ADP, CHILD)),
                ("ENGLAND", "MERTON", age, (ADP,)),
                ("ENGLAND", "OXFORD", age, (ADP,)),
            ]
        )
        # Westminster's summary doesn't give its list, so main's result stays.
        schemes.append(("ENGLAND", "WESTMINSTER", age, (ADP,)))
        for area in ("KINGSTON_UPON_THAMES", "NEWHAM"):
            schemes.append(("ENGLAND", area, age, (ADP,) if age == 70 else ()))
    check_awards(2026, schemes)


@pytest.mark.parametrize(
    "year,additions", [(2015, ()), (2020, ()), (2021, (CHILD,)), (2022, (ADP, CHILD))]
)
def test_scottish_awards_by_scheme_year(year, additions):
    # SSI 2021/73 and SSI 2022/31, using the model's annual award start years.
    check_awards(
        year,
        [("SCOTLAND", "CITY_OF_EDINBURGH", age, additions) for age in (40, 70)],
    )


@pytest.mark.parametrize("year,additions", [(2021, ()), (2022, ()), (2023, (ADP,))])
def test_english_pension_age_awards_by_scheme_year(year, additions):
    # SI 2023/16 regs 1(3) and 6(2)(f): from schemes for 2023-24. The
    # pension-age scheme applies in every council.
    areas = ("LEEDS", "MERTON", "OXFORD", "WESTMINSTER", "NEWHAM")
    check_awards(year, [("ENGLAND", area, 70, additions) for area in areas])


@pytest.mark.parametrize("year", [2022, 2023, 2026])
def test_welsh_awards_by_scheme_year(year):
    check_awards(year, [("WALES", "CARDIFF", age, ()) for age in (40, 70)])
