"""Statutory payments as a cost to firms, net of recovery.

``firm_statutory_payments_net_cost`` is statutory sick pay plus the six family
payments, less the family pay recovered from HMRC. Recovery depends on the
small employer test, which reads the previous year's Class 1 contributions
and so the previous year's parameters. Those start in 2015, so in 2015 the
test rests on supplied contributions alone. The YAML tests under
``tests/policy/baseline/gov/hmrc/statutory_payments/firm`` cover the
formulas; these cover the guards, the estimate's years and the switches.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
WAITING_DAYS = "gov.hmrc.statutory_payments.ssp.waiting_days_apply"
SMALL = "firm_is_small_employer_for_statutory_pay"
CONTRIBUTIONS = "firm_prior_year_class_1_contributions"
EARNINGS = "normal_weekly_earnings"
SECONDARY = "firm_prior_year_secondary_class_1_liabilities"

# Every new input, at its default.
STATUTORY_PAY_INPUTS = (
    "firm_ssp_weeks",
    "firm_ssp_waiting_weeks",
    "firm_ssp_normal_weekly_earnings",
    "firm_ssp_weeks_below_lower_earnings_limit",
    "firm_ssp_normal_weekly_earnings_below_lower_earnings_limit",
    "firm_smp_weeks_at_earnings_related_rate",
    "firm_smp_weeks_at_prescribed_rate",
    "firm_smp_normal_weekly_earnings",
    "firm_sap_weeks_at_earnings_related_rate",
    "firm_sap_weeks_at_prescribed_rate",
    "firm_sap_normal_weekly_earnings",
    "firm_spp_weeks",
    "firm_spp_normal_weekly_earnings",
    "firm_shpp_weeks",
    "firm_shpp_normal_weekly_earnings",
    "firm_spbp_weeks",
    "firm_spbp_normal_weekly_earnings",
    "firm_sncp_weeks",
    "firm_sncp_normal_weekly_earnings",
    "firm_family_pay_employees_work_in_great_britain",
)


def firm_simulation(firms, year=YEAR, reform=None):
    """A simulation of ``firms``, each a dict of inputs for ``year``."""
    situation = {
        "firms": {
            name: {variable: {year: value} for variable, value in inputs.items()}
            for name, inputs in firms.items()
        }
    }
    return Simulation(situation=situation, reform=reform)


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def computed(simulation, variable, year):
    """Whether the engine has a value of ``variable`` for ``year``."""
    return simulation.get_holder(variable).get_array(year) is not None


# The early-year guard


@pytest.mark.parametrize("variable", STATUTORY_PAY_INPUTS)
def test_every_input_defaults_to_zero(variable):
    simulation = firm_simulation({"firm": {"firm_paybill": 100_000}})
    assert values(simulation, variable).tolist() == [0]


def test_2015_with_no_inputs_never_reads_the_previous_year():
    """2014's parameters do not exist. With every new input at its default,
    the net cost and the aggregate are 0 in 2015 and the small employer test
    is never calculated."""
    simulation = firm_simulation(
        {"firm": {"firm_paybill": 100_000, "firm_employees": 5}}, year=2015
    )
    assert values(simulation, "firm_statutory_payments_net_cost", 2015).tolist() == [0]
    assert values(simulation, "firm_statutory_payments_recovered", 2015).tolist() == [0]
    values(simulation, "firm_statutory_cost", 2015)
    assert not computed(simulation, SMALL, 2015)
    assert not computed(simulation, CONTRIBUTIONS, 2015)


def test_2015_sick_pay_alone_never_reads_the_previous_year():
    """Sick pay is not recovered, so it does not trigger the small employer
    test: 10 weeks less 2 waiting weeks at the 2015-16 rate of 88.45,
    707.60."""
    simulation = firm_simulation(
        {"firm": {"firm_ssp_weeks": 10, "firm_ssp_waiting_weeks": 2}}, year=2015
    )
    assert values(
        simulation, "firm_statutory_payments_net_cost", 2015
    ) == pytest.approx([707.60], abs=0.01)
    assert not computed(simulation, SMALL, 2015)


def test_2015_family_pay_falls_back_to_ordinary_recovery():
    """2014's rules are not in the model, so contributions cannot be
    estimated for 2015. A firm with no payroll, and one whose payroll would
    make it small if they could, both recover 92%. A firm that supplies
    contributions of 45,000 or less is small and recovers 103%. (None:
    not supplied. Left out, a firm beside one that supplies it would count
    as supplying the default.)"""
    pay = {"firm_spp_weeks": 2, "firm_spp_normal_weekly_earnings": 500}
    payroll = {"firm_paybill": 100_000, "firm_employees": 5}
    simulation = firm_simulation(
        {
            "no_payroll": {
                **pay,
                "firm_paybill": None,
                "firm_employees": None,
                CONTRIBUTIONS: None,
            },
            "payroll": {**pay, **payroll, CONTRIBUTIONS: None},
            "supplied": {**pay, **payroll, CONTRIBUTIONS: 30_000},
        },
        year=2015,
    )
    paid = values(simulation, "firm_spp_paid", 2015)
    assert (paid > 0).all()
    assert values(simulation, SMALL, 2015).tolist() == [0, 0, 1]
    recovered = values(simulation, "firm_statutory_payments_recovered", 2015)
    assert recovered / paid == pytest.approx([0.92, 0.92, 1.03], abs=1e-6)
    # 2 x 139.58 = 279.16 paid, 0.92 x 279.16 = 256.83 recovered, 22.33 net.
    net = values(simulation, "firm_statutory_payments_net_cost", 2015)
    assert paid[0] == pytest.approx(279.16, abs=0.01)
    assert net[0] == pytest.approx(22.33, abs=0.01)
    assert values(simulation, "firm_statutory_cost", 2015)[0] == pytest.approx(
        22.33, abs=0.01
    )


@pytest.mark.parametrize(
    "year, sick, family",
    [
        (2015, 88.45, 139.58),
        # 6 April 2016 to 1 April 2017 at 139.58, then 4 days at 140.98:
        # (361 x 139.58 + 4 x 140.98) / 365.
        (2016, 88.45, 139.5953),
        # 360 days at 140.98 and 5 (from 1 April 2018) at 145.18.
        (2017, 89.35, 141.0375),
        (2018, 92.05, 145.18),
        # One day at 145.18, 364 at 148.68 and one (5 April 2020) at 151.20.
        (2019, 94.25, 148.6773),
    ],
)
def test_one_week_in_the_years_before_2020(year, sick, family):
    """The weekly rates of SI 2015/30, 2017/260, 2018/281 and 2019/480; there
    was no change for 2016-17. The family rate is day-weighted."""
    simulation = firm_simulation(
        {
            "a": {
                "firm_ssp_weeks": 1,
                "firm_smp_weeks_at_prescribed_rate": 1,
                "firm_smp_normal_weekly_earnings": 500,
            }
        },
        year=year,
    )
    assert values(simulation, "firm_ssp_paid", year) == pytest.approx([sick], abs=1e-3)
    assert values(simulation, "firm_smp_paid", year) == pytest.approx(
        [family], abs=1e-3
    )


def test_2015_family_pay_with_nothing_supplied_makes_no_estimate():
    """With no contributions and no payroll the small employer test is
    False without calculating the contributions."""
    firms = {"a": {"firm_spp_weeks": 2, "firm_spp_normal_weekly_earnings": 500}}
    for year in (2015, 2016):
        simulation = firm_simulation(firms, year=year)
        assert values(simulation, SMALL, year).tolist() == [0]
        assert not computed(simulation, CONTRIBUTIONS, year)


def test_family_pay_in_one_firm_reads_the_test_for_all():
    """Once any firm has family pay, every firm takes the test; a firm with
    no pay recovers nothing whatever its size."""
    simulation = firm_simulation(
        {
            "mother": {
                "firm_spp_weeks": 2,
                "firm_spp_normal_weekly_earnings": 1_000,
                "firm_paybill": 100_000,
                "firm_employees": 5,
            },
            "other": {"firm_paybill": 100_000, "firm_employees": 5},
        }
    )
    # 1.09 x 2 x 194.32 = 423.62 for the small firm with pay.
    assert values(simulation, "firm_statutory_payments_recovered") == pytest.approx(
        [423.62, 0], abs=0.01
    )
    assert values(simulation, SMALL).tolist() == [1, 1]


# The previous year's contributions


def test_payroll_alone_gives_contributions_after_2024_25():
    """The Employment Allowance limit ended after 2024-25, so the secondary
    liabilities variable is 0 in 2026. The contributions estimate is not:
    2025-26 rules on 1,000,000 of pay for 20 employees give secondary 15% x
    (1,000,000 - 20 x 5,000) = 135,000 and primary 8% x (1,000,000 - 20 x
    12,569.96) = 59,888.06."""
    simulation = firm_simulation(
        {
            "large": {"firm_paybill": 1_000_000, "firm_employees": 20},
            "small": {"firm_paybill": 100_000, "firm_employees": 5},
        }
    )
    assert values(simulation, SECONDARY).tolist() == [0, 0]
    contributions = values(simulation, CONTRIBUTIONS)
    assert contributions == pytest.approx([194_888.06, 14_222.02], abs=0.05)
    assert values(simulation, SMALL).tolist() == [0, 1]


def test_the_secondary_part_matches_the_liabilities_in_a_limit_year():
    """In 2024 the limit applies, so the liabilities variable runs the same
    helper as the secondary part of the contributions: the difference is
    the primary estimate alone, the main primary rate of 2023-24 on the
    paybill above 5 annual primary thresholds of that year."""
    simulation = firm_simulation(
        {"firm": {"firm_paybill": 100_000, "firm_employees": 5}}, year=2024
    )
    secondary = values(simulation, SECONDARY, 2024)
    contributions = values(simulation, CONTRIBUTIONS, 2024)
    assert secondary[0] > 0
    rules = simulation.tax_benefit_system.get_parameters_at_instant("2023")
    scale = rules.gov.hmrc.national_insurance.class_1.employee_scale
    threshold = scale.components[1].threshold * 52
    expected_primary = scale.components[1].rate * (100_000 - 5 * threshold)
    assert contributions - secondary == pytest.approx([expected_primary], abs=0.05)


def test_supplied_contributions_override_the_estimate():
    simulation = firm_simulation(
        {
            "firm": {
                "firm_paybill": 1_000_000,
                "firm_employees": 20,
                CONTRIBUTIONS: 30_000,
            }
        }
    )
    assert values(simulation, CONTRIBUTIONS).tolist() == [30_000]
    assert values(simulation, SMALL).tolist() == [1]


# The switches are live


def test_restoring_waiting_days_lowers_sick_pay():
    """10 weeks of which 2 were waiting weeks, at 500 a week: 10 x 123.25 =
    1,232.50 under 2026 law; with waiting days restored, 8 x 123.25 =
    986."""
    firms = {
        "firm": {
            "firm_ssp_weeks": 10,
            "firm_ssp_waiting_weeks": 2,
            "firm_ssp_normal_weekly_earnings": 500,
        }
    }
    baseline = firm_simulation(firms)
    reformed = firm_simulation(firms, reform={WAITING_DAYS: {ALWAYS: True}})
    assert values(baseline, "firm_ssp_paid") == pytest.approx([1_232.5], abs=0.01)
    assert values(reformed, "firm_ssp_paid") == pytest.approx([986], abs=0.01)
    assert values(reformed, "firm_statutory_payments_net_cost") == pytest.approx(
        [986], abs=0.01
    )


def test_sick_pay_is_not_recovered():
    simulation = firm_simulation(
        {
            "firm": {
                "firm_ssp_weeks": 10,
                "firm_ssp_normal_weekly_earnings": 500,
                SMALL: True,
            }
        }
    )
    paid = values(simulation, "firm_ssp_paid")
    assert paid == pytest.approx([1_232.5], abs=0.01)
    assert values(simulation, "firm_statutory_payments_net_cost").tolist() == (
        paid.tolist()
    )


# The 2026 rise: maternity pay on 5 April, the other five on 6 April


def test_only_maternity_pay_rises_on_5_april_2026():
    """SI 2026/148 art 1(3)(c) and (e). 200 weeks in 2025-26 at 500 a week:
    maternity pay has one day at 194.32, 200 x (364 x 187.18 + 194.32) / 365 =
    37,439.91; the other five are 200 x 187.18 = 37,436. A large employer
    bears 8% of the paternity pay, 2,994.88."""
    firms = {
        pay: {f"firm_{pay}_weeks{suffix}": 200, f"firm_{pay}_{EARNINGS}": 500}
        for pay, suffix in {
            "smp": "_at_prescribed_rate",
            "sap": "_at_prescribed_rate",
            "spp": "",
            "shpp": "",
            "spbp": "",
            "sncp": "",
        }.items()
    }
    simulation = firm_simulation(firms, year=2025)
    paid = {
        pay: values(simulation, f"firm_{pay}_paid", 2025)[i]
        for i, pay in enumerate(firms)
    }
    assert paid.pop("smp") == pytest.approx(37_439.91, abs=0.01)
    assert list(paid.values()) == pytest.approx([37_436] * 5, abs=0.01)
    net = values(simulation, "firm_statutory_payments_net_cost", 2025)
    assert net[list(firms).index("spp")] == pytest.approx(2_994.88, abs=0.01)


def test_the_two_prescribed_rates_differ_only_on_5_april_2026():
    """Every year's up-rating order gave the six payments one amount."""
    parameters = CountryTaxBenefitSystem().parameters
    family = parameters.gov.hmrc.statutory_payments.family
    for year in [y for y in range(2015, 2030) if y != 2025]:
        for day in ("01-01", "04-30"):
            instant = f"{year}-{day}"
            assert family.prescribed_rate(instant) == pytest.approx(
                family.prescribed_rate_other(instant)
            )


# Weeks without earnings

FAMILY_WEEKS = (
    ("firm_smp_weeks_at_earnings_related_rate", "firm_smp_normal_weekly_earnings"),
    ("firm_smp_weeks_at_prescribed_rate", "firm_smp_normal_weekly_earnings"),
    ("firm_sap_weeks_at_earnings_related_rate", "firm_sap_normal_weekly_earnings"),
    ("firm_sap_weeks_at_prescribed_rate", "firm_sap_normal_weekly_earnings"),
    ("firm_spp_weeks", "firm_spp_normal_weekly_earnings"),
    ("firm_shpp_weeks", "firm_shpp_normal_weekly_earnings"),
    ("firm_spbp_weeks", "firm_spbp_normal_weekly_earnings"),
    ("firm_sncp_weeks", "firm_sncp_normal_weekly_earnings"),
)


def paid_variable(weeks):
    return "firm_" + weeks.split("_")[1] + "_paid"


# Neonatal care pay starts on 6 April 2025, so it pays nothing in 2020 and
# its check is off then.
FAMILY_WEEKS_2020 = tuple(pair for pair in FAMILY_WEEKS if "sncp" not in pair[0])


@pytest.mark.parametrize(
    "weeks, earnings, year",
    [(*pair, 2020) for pair in FAMILY_WEEKS_2020]
    + [(*pair, 2026) for pair in FAMILY_WEEKS],
)
def test_family_weeks_without_earnings_raise(weeks, earnings, year):
    """Family pay is at most 90% of normal weekly earnings in every year it
    is in force, so weeks with earnings of 0 or less raise instead of paying
    nothing. The second firm supplies earnings, so the first takes the
    default of 0."""
    simulation = firm_simulation(
        {"a": {weeks: 2}, "b": {weeks: 2, earnings: 500}}, year=year
    )
    with pytest.raises(ValueError, match=f"{weeks} is above 0 for 1 firms"):
        simulation.calculate(paid_variable(weeks), year)


@pytest.mark.parametrize("weeks, earnings", FAMILY_WEEKS)
def test_family_negative_earnings_with_weeks_raise(weeks, earnings):
    simulation = firm_simulation({"a": {weeks: 2, earnings: -500}})
    with pytest.raises(ValueError, match=earnings):
        simulation.calculate(paid_variable(weeks), YEAR)


def test_sick_pay_weeks_without_earnings_raise_from_2026():
    """From 6 April 2026 sick pay is capped at 80% of earnings; before then
    the flat rate needs no earnings."""
    firms = {"a": {"firm_ssp_weeks": 10}}
    with pytest.raises(ValueError, match="firm_ssp_normal_weekly_earnings"):
        firm_simulation(firms).calculate("firm_ssp_paid", YEAR)
    earlier = firm_simulation(firms, year=2025)
    assert values(earlier, "firm_ssp_paid", 2025) == pytest.approx([1_187.5], abs=0.01)


def test_below_limit_weeks_without_earnings_raise_only_when_they_count():
    """From 2026 the weeks below the lower earnings limit are paid, so they
    need earnings. Restoring the limit makes them pay nothing, and the
    check is off."""
    firms = {
        "a": {
            "firm_ssp_weeks": 1,
            "firm_ssp_normal_weekly_earnings": 500,
            "firm_ssp_weeks_below_lower_earnings_limit": 4,
        }
    }
    with pytest.raises(
        ValueError, match="firm_ssp_normal_weekly_earnings_below_lower_earnings_limit"
    ):
        firm_simulation(firms).calculate("firm_ssp_paid", YEAR)
    restored = firm_simulation(
        firms,
        reform={
            "gov.hmrc.statutory_payments.ssp.lower_earnings_limit_applies": {
                ALWAYS: True
            }
        },
    )
    assert values(restored, "firm_ssp_paid") == pytest.approx([123.25], abs=0.01)


def test_no_weeks_and_no_earnings_do_not_raise():
    simulation = firm_simulation({"a": {"firm_paybill": 1_000_000}})
    assert values(simulation, "firm_statutory_payments_net_cost") == pytest.approx([0])


def test_neonatal_weeks_before_it_starts_do_not_raise():
    """Before 6 April 2025 neonatal care pay is not in force: it pays nothing,
    so weeks without earnings do not raise."""
    simulation = firm_simulation({"a": {"firm_sncp_weeks": 2}}, year=2020)
    assert values(simulation, "firm_sncp_paid", 2020) == pytest.approx([0])


@pytest.mark.parametrize(
    "year, great_britain, northern_ireland",
    [
        # Before the payment started anywhere.
        (2019, 0, 0),
        # (363 x 151.20 + 2 x 151.97) / 365 = 151.204.
        (2020, 151.204, 0),
        # (362 x 151.97 + 3 x 156.66) / 365 = 152.009.
        (2021, 152.009, 0),
        # (361 x 156.66 + 4 x 172.48) / 365 = 156.833.
        (2022, 156.833, 156.833),
    ],
)
def test_bereavement_pay_in_northern_ireland(year, great_britain, northern_ireland):
    """One week at 500 a week. The payment covers children who die on or after
    6 April 2020 in Great Britain and 6 April 2022 in Northern Ireland (SR
    2023/155 reg 2). Between the two a Northern Ireland firm pays none unless
    its weeks are for employees in Great Britain."""
    pay = {"firm_spbp_weeks": 1, "firm_spbp_normal_weekly_earnings": 500}
    ni = {**pay, "firm_region": "NORTHERN_IRELAND"}
    firms = {
        "great_britain": {**pay, "firm_region": "WALES"},
        "northern_ireland": ni,
        "cross_border": {
            **ni,
            "firm_family_pay_employees_work_in_great_britain": True,
        },
    }
    simulation = firm_simulation(firms, year=year)
    assert values(simulation, "firm_spbp_paid", year) == pytest.approx(
        [great_britain, northern_ireland, great_britain], abs=0.001
    )


def test_bereavement_weeks_without_earnings_in_northern_ireland():
    """Before 2022-23 the weeks pay nothing, so they need no earnings; from
    2022-23 they do. A reform can start the payment there earlier."""
    ni = {"firm_spbp_weeks": 1, "firm_region": "NORTHERN_IRELAND"}
    simulation = firm_simulation({"a": ni}, year=2021)
    assert values(simulation, "firm_spbp_paid", 2021) == pytest.approx([0])
    with pytest.raises(ValueError, match="firm_spbp_weeks"):
        firm_simulation({"a": ni}, year=2022).calculate("firm_spbp_paid", 2022)
    reformed = firm_simulation(
        {"a": {**ni, "firm_spbp_normal_weekly_earnings": 500}},
        year=2021,
        reform={
            "gov.hmrc.statutory_payments.family.in_force.spbp_northern_ireland": {
                ALWAYS: True
            }
        },
    )
    assert values(reformed, "firm_spbp_paid", 2021) == pytest.approx(
        [152.009], abs=0.001
    )


def test_neonatal_pay_in_northern_ireland():
    """12 weeks at 500 a week in 2025-26: 12 x 187.18 = 2,246.16, 92%
    recovered (2,066.47), 179.69 net. A Northern Ireland firm has none of it
    unless its weeks are for employees in Great Britain, or a reform starts
    the payment there; its weeks then need no earnings either."""
    pay = {"firm_sncp_weeks": 12, "firm_sncp_normal_weekly_earnings": 500}
    ni = {**pay, "firm_region": "NORTHERN_IRELAND"}
    override = "firm_family_pay_employees_work_in_great_britain"
    firms = {
        "great_britain": {**pay, "firm_region": "SCOTLAND"},
        "northern_ireland": ni,
        "cross_border": {**ni, override: True},
        "no_earnings": {**ni, "firm_sncp_normal_weekly_earnings": 0},
    }
    simulation = firm_simulation(firms, year=2025)
    for variable, amount in (
        ("firm_sncp_paid", 2_246.16),
        ("firm_statutory_payments_recovered", 2_066.47),
        ("firm_statutory_payments_net_cost", 179.69),
    ):
        assert values(simulation, variable, 2025) == pytest.approx(
            [amount, 0, amount, 0], abs=0.01
        )
    reformed = firm_simulation(
        {"a": ni},
        year=2025,
        reform={
            "gov.hmrc.statutory_payments.family.in_force.sncp_northern_ireland": {
                ALWAYS: True
            }
        },
    )
    assert values(reformed, "firm_sncp_paid", 2025) == pytest.approx(
        [2_246.16], abs=0.01
    )


@pytest.mark.parametrize(
    "parameter, year, rate",
    [
        ("ssp.weekly_rate", 2027, 127.55),
        ("ssp.weekly_rate", 2028, 131.89),
        ("family.prescribed_rate", 2027, 201.11),
        ("family.prescribed_rate_other", 2027, 201.11),
        ("family.prescribed_rate_other", 2028, 207.95),
        ("family.prescribed_rate", 2028, 207.95),
    ],
)
def test_rates_rise_with_cpi_each_6_april_after_2027_28(parameter, year, rate):
    """After the last value each rate rises on 6 April with the DWP rates'
    CPI growth, so the day-weighted 2027-28 prescribed rate stays at the
    known 201.11 and 2028-29 is 201.11 x 1.034."""
    simulation = firm_simulation({"a": {}}, year=year)
    node = simulation.tax_benefit_system.parameters(f"{year}-01-01")
    value = node.gov.hmrc.statutory_payments
    for name in parameter.split("."):
        value = getattr(value, name)
    assert value == pytest.approx(rate, abs=0.01)
