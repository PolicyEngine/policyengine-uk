import pytest
from policyengine_core.periods import instant, period
from policyengine_core.reforms import Reform, set_parameter

from policyengine_uk import Simulation
from policyengine_uk.utils.dated_reforms import ParameterAssignment
from policyengine_uk.utils.scenario import Scenario

AMOUNTS = "gov.local_authorities.council_tax.band_d.amounts."
LIMIT = "gov.contrib.scotland.council_tax_growth_limit."
GROWTH = "gov.economic_assumptions.yoy_growth.obr.council_tax.england"
MAIDSTONE = AMOUNTS + "MAIDSTONE"


def home(reform, authority="MAIDSTONE", region="SOUTH_EAST", band="D"):
    years = range(2026, 2032)
    return Simulation(
        situation={
            "people": {
                "p": {
                    "age": dict.fromkeys(years, 35),
                    "employment_income": dict.fromkeys(years, 32000),
                }
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "local_authority": dict.fromkeys(years, authority),
                    "region": dict.fromkeys(years, region),
                    "council_tax_band": dict.fromkeys(years, band),
                }
            },
        },
        reform=reform,
    )


def charge(simulation, year):
    return simulation.calculate("council_tax_band_d_amount", year)[0]


@pytest.mark.parametrize(
    "authority,region,window,amount,year",
    [
        ("SWANSEA", "WALES", "2028-04-01.2035-03-31", 2400, 2028),
        ("BRIGHTON_AND_HOVE", "SOUTH_EAST", "2026-04-01.2035-03-31", 2700, 2026),
        ("GLASGOW_CITY", "SCOTLAND", "2027-04-01.2035-03-31", 1800, 2027),
        ("BRIGHTON_AND_HOVE", "SOUTH_EAST", "2028-04-01.2031-03-31", 2850, 2028),
        ("MAIDSTONE", "SOUTH_EAST", "2026", 2700, 2026),
        ("MAIDSTONE", "SOUTH_EAST", "2028", 2700, 2028),
        ("MAIDSTONE", "SOUTH_EAST", "2028-01-01", 2700, 2028),
        ("MAIDSTONE", "SOUTH_EAST", "2028-01-01", 2502.59, 2028),
    ],
)
def test_stated_year(authority, region, window, amount, year):
    sim = home({AMOUNTS + authority: {window: amount}}, authority, region)
    assert charge(sim, year) == pytest.approx(amount, abs=0.001)
    if authority == "MAIDSTONE":
        # £2,502.59 × 1.0524 / 1.0013 × 1.0561 / 1.0017 × 1.0555 / 1.0021
        assert charge(sim, 2029) == pytest.approx(2920.93, abs=0.001)
    if authority == "SWANSEA":
        assert sim.calculate("simulated_council_tax_less_discounts", year)[0] == 1800


@pytest.mark.parametrize("amount", [2600, 2502.59])
def test_fixed_charge_even_when_receipts_grow(amount):
    sim = home({MAIDSTONE: {"2027-01-01.2031-12-31": amount}, GROWTH: {"2028": 0.10}})
    for year in range(2027, 2032):
        assert charge(sim, year) == pytest.approx(amount, abs=0.001)


def test_expired_charge_resumes_both_years_growth():
    sim = home({MAIDSTONE: {"2027-01-01.2027-12-31": 2600}})
    assert charge(sim, 2027) == 2600
    # £2,502.59 × 1.0524 / 1.0013 × 1.0561 / 1.0017
    assert charge(sim, 2028) == pytest.approx(2773.15, abs=0.001)


def test_late_reform_overrides_then_restores_the_first():
    sim = home({MAIDSTONE: {"2027-01-01.2031-12-31": 2600}})
    assert charge(sim, 2027) == 2600
    # Core applies runtime changes to the already annualised January values.
    sim.apply_reform({MAIDSTONE: {"year:2028:1": 2700}})
    assert charge(sim, 2028) == 2700
    assert charge(sim, 2029) == 2600


def test_scottish_cap_rounds_half_penny_up():
    sim = home(
        {LIMIT + "in_effect": True, LIMIT + "maximum_bill_growth": 0.0125},
        "GLASGOW_CITY",
        "SCOTLAND",
        "F",
    )
    # £1,706 × 1.0125 = £1,727.325
    assert charge(sim, 2027) == pytest.approx(1727.33, abs=0.001)


def test_new_publication_at_the_same_price_restarts_growth():
    sim = home(None)
    # Publish on the raw timeline before the system projects the charges.
    system = sim.tax_benefit_system
    system.reset_parameters()
    system.parameters.get_child(MAIDSTONE).update(start="2027-04-01", value=2502.59)
    system.process_parameters()
    assert charge(sim, 2027) == pytest.approx(2502.59, abs=0.001)
    # £2,502.59 × 1.0561 / 1.0017
    assert charge(sim, 2028) == pytest.approx(2638.50, abs=0.001)


def test_a_council_that_has_not_published_its_latest_charge():
    sim = home(None)
    system = sim.tax_benefit_system
    system.reset_parameters()
    maidstone = system.parameters.get_child(MAIDSTONE)
    maidstone.values_list = [
        value for value in maidstone.values_list if value.instant_str < "2026"
    ]
    system.process_parameters()
    amounts = system.parameters.gov.local_authorities.council_tax.band_d.amounts
    assert amounts.MAIDSTONE("2025-04-30") == pytest.approx(2403.78, abs=0.001)
    # £2,403.78 × 1.0610 / 1.0020
    assert charge(sim, 2026) == pytest.approx(2545.32, abs=0.001)
    # £2,403.78 × 1.0610 / 1.0020 × 1.0524 / 1.0013
    assert charge(sim, 2027) == pytest.approx(2675.22, abs=0.001)
    # The other councils keep their own last published charge.
    assert amounts.CARDIFF("2026-04-30") == pytest.approx(2013.18, abs=0.001)
    assert amounts.CARDIFF("2027-04-30") == pytest.approx(2159.35, abs=0.001)


def test_second_april_window_in_a_reform_package():
    sim = home(
        (
            {MAIDSTONE: {"2027-01-01.2031-12-31": 2600}},
            {MAIDSTONE: {"2028-04-01.2029-03-31": 2700}},
        )
    )
    assert charge(sim, 2027) == 2600
    assert charge(sim, 2028) == 2700
    assert charge(sim, 2029) == 2600


FREEZE = {MAIDSTONE: {"2027-01-01.2031-12-31": 2502.59}}


def freeze(parameters):
    parameters.get_child(MAIDSTONE).update(period=period("year:2027:5"), value=2502.59)
    return parameters


class FreezeDirect(Reform):
    def apply(self):
        freeze(self.parameters)


class FreezeModifier(Reform):
    def apply(self):
        self.modify_parameters(freeze)


@pytest.mark.parametrize(
    "reform",
    [
        FREEZE,
        Reform.from_dict(FREEZE),
        FreezeDirect,
        FreezeModifier,
        set_parameter(MAIDSTONE, 2502.59, period="year:2027:5"),
        {**FREEZE, GROWTH: {"2028": 0.10}},
        {**FREEZE, LIMIT + "in_effect": True, LIMIT + "maximum_bill_growth": 0.0125},
        "late",
        "modifier",
    ],
)
def test_freeze_at_published_price(reform):
    if reform == "late":
        sim = home(None)
        sim.apply_reform(FREEZE)
    elif reform == "modifier":
        sim = home(None)
        Scenario(
            simulation_modifier=lambda s: freeze(s.tax_benefit_system.parameters)
        ).apply(sim)
    else:
        sim = home(reform)
    for year in (2027, 2028, 2029):
        assert charge(sim, year) == pytest.approx(2502.59, abs=0.001)
    # One adult pays 75% of £2,502.59.
    assert sim.calculate("simulated_council_tax_less_discounts", 2028)[
        0
    ] == pytest.approx(1876.94, abs=0.005)


@pytest.mark.parametrize("amount", [2502.59, 2502.60, 0])
def test_late_single_year_freeze(amount):
    sim = home(None)
    sim.apply_reform({MAIDSTONE: {"year:2028:1": amount}})
    assert charge(sim, 2028) == pytest.approx(amount, abs=0.001)
    assert charge(sim, 2029) == pytest.approx(2920.93, abs=0.001)


def test_late_edinburgh_freeze():
    sim = home(
        {"gov.contrib.scotland.high_value_council_tax.in_effect": True},
        "CITY_OF_EDINBURGH",
        "SCOTLAND",
        "H",
    )
    sim.set_input("tenure_type", 2028, ["OWNED_OUTRIGHT"])
    sim.set_input("main_residence_value", 2028, [3000000])
    sim.apply_reform({AMOUNTS + "CITY_OF_EDINBURGH": {"year:2028:1": 1626.05}})
    # J less H: round(1626.05 × 1666/360) - round(1626.05 × 882/360).
    assert sim.calculate("scottish_high_value_council_tax", 2028)[0] == pytest.approx(
        3541.18, abs=0.005
    )


# The YAML runner applies inline values after uprating. Give its growth
# scenarios the same dated parameter rebuild as Simulation(reform=...).
class GrowthReform(Reform):
    def apply(self):
        change = ParameterAssignment(
            self.path, instant("2027-01-01"), instant("2027-12-31"), self.rate
        )
        self.parameters = self.baseline.parameters_with([change])


class ScottishFreeze(GrowthReform):
    path = LIMIT + "in_effect"
    rate = True


class WelshReceipts(GrowthReform):
    path = "gov.economic_assumptions.yoy_growth.obr.council_tax.wales"
    rate = 0.0013


class EnglishReceipts(GrowthReform):
    path = GROWTH
    rate = 0.10


def test_growth_follows_council_when_region_is_unknown():
    sim = home(None, "CARDIFF", "UNKNOWN")
    # £2,013.18 × 1.074 / 1.0013.
    assert charge(sim, 2027) == pytest.approx(2159.35, abs=0.001)


def test_publication_after_april_starts_the_following_year():
    sim = home(None)
    system = sim.tax_benefit_system
    system.reset_parameters()
    system.parameters.get_child(MAIDSTONE).update(start="2027-05-01", value=2500)
    system.process_parameters()
    assert charge(sim, 2028) == 2500
    # Only the 2029 factor applies to the new publication.
    assert charge(sim, 2029) == pytest.approx(
        round(2500 * 1.0555 / 1.0021, 2), abs=0.001
    )
