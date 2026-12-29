import pytest

from policyengine_uk import Simulation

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


def test_new_publication_at_the_same_price_restarts_growth(monkeypatch):
    from policyengine_core.parameters import ParameterAtInstant
    from policyengine_uk import tax_benefit_system

    sim = home(None)
    history = tax_benefit_system.projected_timelines().copy()
    # A new publication can leave the charge unchanged. The annualised
    # prices already match, so only the publication history needs a fixture.
    history[MAIDSTONE] = [
        ParameterAtInstant(MAIDSTONE, "2027-04-01", 2502.59),
        *history[MAIDSTONE],
    ]
    monkeypatch.setattr(tax_benefit_system, "projected_timelines", lambda: history)
    assert charge(sim, 2027) == pytest.approx(2502.59, abs=0.001)
    # £2,502.59 × 1.0561 / 1.0017
    assert charge(sim, 2028) == pytest.approx(2638.50, abs=0.001)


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
