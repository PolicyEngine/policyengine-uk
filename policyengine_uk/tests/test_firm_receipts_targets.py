"""Firm tax receipts targets: published totals and the gap a weighted firm run must close.

Each line below pairs a published receipts total with the firm variables that
should add up to it once summed over firms with ``firm_weight``. The targets
are the OBR's October 2026 Economic and fiscal outlook (EFO) forecast of cash
receipts, read from the committed fixture, with two exceptions:
- business rates and corporate SDLT (non-residential land and dwellings) use
  their existing ``statistics`` projections, already pinned to the same EFO in
  ``test_corporate_receipts_statistics.py``;
- employer NICs come from the EFO's Table 4.4, which is not in the fixture and
  is not on the cash basis of Table 4.8, so its values are pinned here by hand
  from the original workbook.

Some firm taxes have no line. Class 1A and 1B NICs (``firm_class_1a_ni``,
``firm_class_1b_ni``, ``firm_termination_award_class_1a_ni``) sit in the OBR's
"Other NIC" line with Class 3 and settlements. The unassessed transfer pricing
profits charge has no OBR line. ``firm_uk_ets_cost`` and the LBTT and LTT part
of ``firm_property_transaction_tax`` are left out, as are the tax on vans and
stamp taxes on shares, whose published totals do not single out firms. So the
lines do not cover all of ``firm_tax`` or ``firm_borne_tax``.

The devolved levies come from the EFO's Table 4.2 "Other taxes", which does not
name its basis but says its total is consistent with the "other taxes" line in
Table A.5; the other fixture lines come from Table 4.8, on a cash basis.

The two corporation tax lines are gross of company tax credits, R&D credits
included: HMRC says its receipts are, and the OBR's 2025-26 outturn is HMRC's
(``test_corporation_tax_lines_are_hmrc_receipts``). The same guidance says
liabilities are gross of them too, which can only mean before credit is set
against the tax. So the onshore line is compared with
``corporation_tax_before_credits``, not with ``corporation_tax``, which is what
is left after the expenditure credits are set against the tax; the credits paid
out are separate variables and are not subtracted. Table 4.8's notes do not
mention credits, and the OBR's other documentation was not read.

These are targets, not a calibration. No dataset is changed. The certified
dataset has no firm table yet, so no weighted firm total is computed here: the
small table in ``test_gap_arithmetic_on_an_illustrative_table`` only checks the
arithmetic of ``firm_receipts_gap``. When a real firm table exists, a gap from
that function mixes three things: timing (cash receipts against liabilities for
an April to March year), coverage (some lines include households) and model
error. Public bodies are rows in the Microcosm firm table, so every line is
compared with the sum over every firm row, public bodies included.

Basis of each line:
- ``target``: the firm variables, summed over every firm row (public bodies
  included), should match the published total.
- ``ceiling``: the published total also covers payers outside the firm table, so
  the firm total should be at or below it: households or, for the gambling
  duties, remote operators abroad.
- ``check``: the published total does not match what the model computes, so it
  is a sense check, not a target. Either it covers more than firms pay (VAT is
  net receipts of the whole economy) or, in a line's ``check_years``, the cash
  is not one year's liability (the two top-up taxes in 2026-27).
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from policyengine_uk import Microsimulation, parameters
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.utils.import_obr_forecasts import read_sheet_rows

FIXTURE = (
    Path(__file__).parent
    / "fixtures"
    / "obr_receipts"
    / "obr_efo_october_2026_receipts.xlsx"
)
FORECAST_YEARS = range(2026, 2032)  # 2026-27 to 2031-32
HMRC = "gov.hmrc"


@dataclass(frozen=True)
class Line:
    targets: tuple  # parameter paths summed to the published total
    adds: tuple  # firm variables summed to the model total
    subtracts: tuple = ()
    basis: str = "target"
    obr_lines: tuple = ()  # fixture labels the targets are read from
    obr_table: str = "4.8"  # the fixture table that holds obr_lines
    check_years: tuple = ()  # years in which the line is only a ``check``

    def basis_in(self, year: int) -> str:
        return "check" if year in self.check_years else self.basis


LINES = {
    # Tax before credits: the published lines are gross of company tax credits,
    # read as including those set against the tax. corporation_tax_before_credits
    # already includes ring fence corporation tax, so the onshore line takes it
    # out and the offshore line adds it back with the supplementary charge.
    "corporation_tax_onshore": Line(
        (f"{HMRC}.corporation_tax.statistics.forecast.onshore",),
        ("corporation_tax_before_credits",),
        ("firm_ring_fence_corporation_tax",),
        obr_lines=("Onshore",),
    ),
    "corporation_tax_offshore": Line(
        (f"{HMRC}.corporation_tax.statistics.forecast.offshore",),
        ("firm_ring_fence_corporation_tax", "supplementary_charge"),
        obr_lines=("Offshore",),
    ),
    "domestic_top_up_tax": Line(
        (f"{HMRC}.pillar_two.statistics.forecast.domestic_top_up_tax",),
        ("firm_domestic_top_up_tax",),
        obr_lines=("Pillar 2: Domestic top-up tax",),
        # First year of payment: about two years' liability in one year's cash.
        check_years=(2026,),
    ),
    "multinational_top_up_tax": Line(
        (f"{HMRC}.pillar_two.statistics.forecast.multinational_top_up_tax",),
        ("firm_multinational_top_up_tax",),
        obr_lines=("Pillar 2: Multinational top-up tax",),
        # First year of payment: about 3.3 times that year's Table 4.6 figure.
        check_years=(2026,),
    ),
    "bank_surcharge": Line(
        (f"{HMRC}.bank_surcharge.statistics.forecast",),
        ("bank_surcharge",),
        obr_lines=("Bank surcharge",),
    ),
    "bank_levy": Line(
        (f"{HMRC}.bank_levy.statistics.forecast",),
        ("bank_levy",),
        obr_lines=("Bank levy",),
    ),
    "apprenticeship_levy": Line(
        (f"{HMRC}.apprenticeship_levy.statistics.forecast",),
        ("apprenticeship_levy",),
        obr_lines=("Apprenticeship Levy",),
    ),
    "employer_ni": Line(
        (f"{HMRC}.national_insurance.statistics.forecast.class_1_employer",),
        ("firm_employer_ni", "firm_off_payroll_employer_ni"),
    ),
    "energy_profits_levy": Line(
        (f"{HMRC}.energy_profits_levy.statistics.forecast",),
        ("energy_profits_levy",),
        obr_lines=("Energy profits levy",),
    ),
    "electricity_generator_levy": Line(
        (f"{HMRC}.electricity_generator_levy.statistics.forecast",),
        ("electricity_generator_levy",),
        obr_lines=("Electricity generators levy",),
    ),
    "digital_services_tax": Line(
        (f"{HMRC}.digital_services_tax.statistics.forecast",),
        ("digital_services_tax",),
        obr_lines=("Digital services tax",),
    ),
    "diverted_profits_tax": Line(
        (f"{HMRC}.diverted_profits_tax.statistics.forecast",),
        ("diverted_profits_tax",),
        obr_lines=("Diverted profits tax",),
    ),
    "soft_drinks_industry_levy": Line(
        (f"{HMRC}.soft_drinks_industry_levy.statistics.forecast",),
        ("soft_drinks_industry_levy",),
        obr_lines=("Soft drinks industry levy",),
    ),
    "plastic_packaging_tax": Line(
        (f"{HMRC}.plastic_packaging_tax.statistics.forecast",),
        ("plastic_packaging_tax",),
        obr_lines=("Plastic Packaging tax",),
    ),
    "residential_property_developer_tax": Line(
        (f"{HMRC}.residential_property_developer_tax.statistics.forecast",),
        ("residential_property_developer_tax",),
        obr_lines=("Residential property developer tax",),
    ),
    "climate_change_levy": Line(
        (f"{HMRC}.climate_change_levy.statistics.forecast",),
        ("firm_climate_change_levy_borne", "carbon_price_support"),
        obr_lines=("Climate change levy",),
    ),
    "landfill_tax": Line(
        (f"{HMRC}.landfill_tax.statistics.forecast",),
        ("landfill_tax",),
        obr_lines=("Landfill tax",),
    ),
    "aggregates_levy": Line(
        (f"{HMRC}.aggregates_levy.statistics.forecast",),
        ("aggregates_levy",),
        obr_lines=("Aggregates levy",),
    ),
    "scottish_landfill_tax": Line(
        ("gov.revenue_scotland.landfill_tax.statistics.forecast",),
        ("scottish_landfill_tax",),
        obr_lines=("Scottish landfill tax",),
        obr_table="4.2",
    ),
    "landfill_disposals_tax": Line(
        ("gov.wra.landfill_disposals_tax.statistics.forecast",),
        ("landfill_disposals_tax",),
        obr_lines=("Welsh landfill tax",),
        obr_table="4.2",
    ),
    "scottish_aggregates_tax": Line(
        ("gov.revenue_scotland.aggregates_tax.statistics.forecast",),
        ("scottish_aggregates_tax",),
        obr_lines=("Scottish aggregates levy",),
        obr_table="4.2",
    ),
    # From 2027-28 both sides leave out departures from airports in Scotland:
    # see test_air_passenger_duty_target_leaves_out_scotland_from_2027.
    "air_passenger_duty": Line(
        (f"{HMRC}.air_passenger_duty.statistics.forecast",),
        ("air_passenger_duty",),
        obr_lines=("Air passenger duty",),
    ),
    "alcohol_duty": Line(
        tuple(
            f"{HMRC}.alcohol_duty.statistics.forecast.{kind}"
            for kind in ("spirits", "wine", "beer_and_cider")
        ),
        ("firm_alcohol_duty",),
        obr_lines=("Spirits duties", "Wine duties", "Beer and cider duties"),
    ),
    "tobacco_duty": Line(
        (f"{HMRC}.tobacco_duty.statistics.forecast",),
        ("firm_tobacco_duty",),
        obr_lines=("Tobacco duties",),
    ),
    # Existing projections, uprated with the OBR's growth in these receipts.
    "business_rates": Line(
        tuple(
            f"{HMRC}.business_rates.statistics.revenue.{nation}"
            for nation in (
                "ENGLAND",
                "ENGLAND_CENTRAL_LIST",
                "SCOTLAND",
                "WALES",
                "WALES_CENTRAL_LIST",
                "NORTHERN_IRELAND",
            )
        ),
        ("firm_business_rates",),
    ),
    "sdlt_non_residential_corporate": Line(
        (f"{HMRC}.stamp_duty.statistics.non_residential.corporate.revenue",),
        ("firm_stamp_duty_land_tax",),
    ),
    # Dwellings bought by non-natural persons in England and Northern Ireland.
    # Whether purchases of six or more dwellings are in the series is not
    # confirmed.
    "sdlt_residential_corporate": Line(
        (f"{HMRC}.stamp_duty.statistics.residential.corporate.revenue",),
        ("firm_residential_stamp_duty_land_tax",),
    ),
    "gambling_duty": Line(
        (f"{HMRC}.gambling_duty.statistics.forecast",),
        ("firm_gambling_duty",),
        basis="ceiling",
        obr_lines=("Betting and gaming duties",),
    ),
    "insurance_premium_tax": Line(
        (f"{HMRC}.insurance_premium_tax.statistics.forecast",),
        ("firm_insurance_premium_tax_borne",),
        basis="ceiling",
        obr_lines=("Insurance premium tax",),
    ),
    "fuel_duty": Line(
        (f"{HMRC}.fuel_duty.statistics.forecast",),
        ("firm_fuel_duty_borne",),
        basis="ceiling",
        obr_lines=("Fuel duties",),
    ),
    "vat": Line(
        (f"{HMRC}.vat.statistics.forecast",),
        ("firm_vat",),
        basis="check",
        obr_lines=("Value added tax",),
    ),
}

# OBR October 2026 EFO, Table 4.4 "Income tax and NICs forecast: detailed
# breakdown", "Class 1 Employer NICs", £ billion, 2026-27 to 2031-32. Table 4.4
# is not in the committed fixture, so these are pinned here by hand.
EMPLOYER_NICS_BN = (
    152.73994517063883,
    157.48596094251889,
    162.95634610972459,
    171.85599898915149,
    178.04794600840214,
    183.86021485476411,
)


def target(line: Line, year: int) -> float:
    return sum(parameters.get_child(path)(f"{year}-01-01") for path in line.targets)


def firm_receipts_gap(simulation, year: int) -> pd.DataFrame:
    """Published target, weighted firm total and gap, one row per line.

    The gap is target less model total: what a weighted firm run would still
    need to raise (or, if negative, raises too much).
    """
    if year not in FORECAST_YEARS:
        raise ValueError(
            f"Targets are forecasts for {FORECAST_YEARS.start} to "
            f"{FORECAST_YEARS.stop - 1}; other years only repeat the first or last value."
        )
    weight = np.asarray(simulation.calculate("firm_weight", year), dtype=float)

    def weighted(variables):
        return sum(
            float(np.sum(weight * np.asarray(simulation.calculate(v, year))))
            for v in variables
        )

    rows = []
    for name, line in LINES.items():
        published = target(line, year)
        model = weighted(line.adds) - weighted(line.subtracts)
        rows.append(
            dict(
                line=name,
                basis=line.basis_in(year),
                target=published,
                model=model,
                gap=published - model,
            )
        )
    return pd.DataFrame(rows).set_index("line")


def fixture_table(sheet: str) -> dict:
    out = {}
    for row in read_sheet_rows(FIXTURE.read_bytes(), sheet):
        cells = [c.strip() for c in row.values() if c and c.strip()]
        try:
            values = [float(x) for x in cells[1:8]]
        except ValueError:
            continue
        if len(values) == 7:
            out.setdefault(cells[0], values)
    return out


T48 = fixture_table("4.8")
T42 = fixture_table("4.2")
TABLES = {"4.2": T42, "4.8": T48}


@pytest.mark.parametrize(
    "name", [name for name, line in LINES.items() if line.obr_lines]
)
def test_forecast_parameters_match_the_obr_fixture(name):
    line = LINES[name]
    for year in FORECAST_YEARS:
        # Columns: 2025-26 outturn, then 2026-27 to 2031-32.
        table = TABLES[line.obr_table]
        published_bn = sum(table[label][year - 2025] for label in line.obr_lines)
        assert target(line, year) == pytest.approx(
            published_bn * 1e9, abs=len(line.obr_lines)
        )


def test_employer_nics_forecast_matches_table_4_4():
    line = LINES["employer_ni"]
    for year, value_bn in zip(FORECAST_YEARS, EMPLOYER_NICS_BN):
        assert target(line, year) == pytest.approx(value_bn * 1e9, abs=1)


# OBR, Devolved tax and spending forecasts, October 2026, Table 3.1, £ million,
# 2027-28 to 2031-32: air passenger duty in England, Wales and Northern Ireland,
# and Scottish air departure tax, which is announced to replace it in Scotland
# from 1 April 2027. Not in the committed fixture, so pinned here by hand.
APD_OUTSIDE_SCOTLAND_M = (4_760, 5_040, 5_344, 5_622, 5_947)
SCOTTISH_AIR_DEPARTURE_TAX_M = (424, 445, 466, 485, 503)


def test_air_passenger_duty_target_leaves_out_scotland_from_2027():
    # The inputs leave out departures from airports in Scotland from 2027-28, so
    # the line is a target only if the OBR's does too. Table 4.8 has no note on
    # this. It is on a cash basis and differs slightly from Table 3.1, by much
    # less than the Scottish tax.
    line = LINES["air_passenger_duty"]
    assert line.basis == "target"
    for year, outside, scottish in zip(
        range(2027, 2032), APD_OUTSIDE_SCOTLAND_M, SCOTTISH_AIR_DEPARTURE_TAX_M
    ):
        difference = abs(target(line, year) / 1e6 - outside)
        assert difference < scottish / 4, year


# OBR October 2026 EFO, receipts Table 4.6, £ billion, 2026-27 to 2031-32: the
# domestic top-up tax part of the onshore corporation tax forecast. The table
# does not name its basis. Not in the committed fixture, so pinned here by hand.
DOMESTIC_TOP_UP_TAX_TABLE_46_BN = (
    0.14763964646427485,
    0.15223883703675026,
    0.15963319923546263,
    0.16649005620442234,
    0.17359968771915887,
    0.18122608166317486,
)


def test_domestic_top_up_tax_is_a_target_from_2027():
    # Groups with calendar-year periods pay for 2024 by 30 June 2026 and for 2025
    # by 31 March 2027, both in 2026-27. So that year's cash is about twice one
    # year's liability, and each later year's is close to the year before's.
    line = LINES["domestic_top_up_tax"]
    assert [line.basis_in(year) for year in FORECAST_YEARS] == ["check"] + [
        "target"
    ] * 5
    one_year = [value * 1e9 for value in DOMESTIC_TOP_UP_TAX_TABLE_46_BN]
    assert target(line, 2026) == pytest.approx(2 * one_year[0], rel=0.05)
    for year, year_before in zip(range(2027, 2032), one_year):
        assert target(line, year) == pytest.approx(year_before, rel=0.05), year


# OBR October 2026 EFO, receipts Table 4.6, £ billion, 2026-27 to 2031-32: the
# multinational top-up tax part of the onshore corporation tax forecast. The
# table does not name its basis. Not in the committed fixture, so pinned here by
# hand.
MULTINATIONAL_TOP_UP_TAX_TABLE_46_BN = (
    0.3518011598715043,
    0.36396732191006786,
    0.38115770597322013,
    0.39904650147579596,
    0.4175512099829291,
    0.4235234708284429,
)


def test_multinational_top_up_tax_is_a_target_from_2027():
    # 2026-27 is the first year of payment, and its cash is about 3.3 times that
    # year's Table 4.6 figure; each later year's is close to the year before's.
    line = LINES["multinational_top_up_tax"]
    assert [line.basis_in(year) for year in FORECAST_YEARS] == ["check"] + [
        "target"
    ] * 5
    one_year = [value * 1e9 for value in MULTINATIONAL_TOP_UP_TAX_TABLE_46_BN]
    assert target(line, 2026) == pytest.approx(3.3 * one_year[0], rel=0.05)
    for year, year_before in zip(range(2027, 2032), one_year):
        assert target(line, year) == pytest.approx(year_before, rel=0.05), year


def test_pillar_two_lines_are_outside_the_onshore_line():
    # The four parts add up to the corporation tax line, so the onshore target
    # holds no top-up tax, and each top-up tax has a line of its own.
    multinational = "Pillar 2: Multinational top-up tax"
    parts = ("Onshore", "Pillar 2: Domestic top-up tax", multinational, "Offshore")
    for column in range(7):
        assert sum(T48[part][column] for part in parts) == pytest.approx(
            T48["Corporation tax"][column], abs=1e-6
        )
    assert T48[multinational][2] == pytest.approx(0.3676, abs=1e-4)
    assert LINES["multinational_top_up_tax"].obr_lines == (multinational,)
    assert LINES["domestic_top_up_tax"].obr_lines == ("Pillar 2: Domestic top-up tax",)


# HMRC, Corporation Tax statistics commentary 2026, receipts in 2025-26, £ billion:
# https://www.gov.uk/government/statistics/corporation-tax-statistics-2026/corporation-tax-statistics-commentary-2026
# The background note beside it says "receipts are gross of company tax credits".
HMRC_ONSHORE_CT_2025_BN = 92.9
HMRC_OFFSHORE_CT_2025_BN = 2.2


def test_corporation_tax_lines_are_hmrc_receipts():
    # So the OBR lines take HMRC's definition: gross of R&D and other company tax
    # credits.
    assert T48["Onshore"][0] == pytest.approx(HMRC_ONSHORE_CT_2025_BN, abs=0.05)
    assert T48["Offshore"][0] == pytest.approx(HMRC_OFFSHORE_CT_2025_BN, abs=0.05)


def test_devolved_landfill_lines_match_the_tax_authorities_outturn():
    # 2025-26: OBR £55.6m and £32.4m, Revenue Scotland £56.0m of net tax declared
    # and the Welsh Government £31.8m of tax due.
    scotland = parameters.gov.revenue_scotland.landfill_tax.statistics.net_tax_declared
    wales = parameters.gov.wra.landfill_disposals_tax.statistics.tax_due
    for label, outturn in (
        ("Scottish landfill tax", scotland),
        ("Welsh landfill tax", wales),
    ):
        assert T42[label][0] * 1e9 == pytest.approx(outturn("2025-01-01"), rel=0.03)


def test_every_target_is_a_referenced_statistic_outside_the_economy():
    for line in LINES.values():
        for path in line.targets:
            parameter = parameters.get_child(path)
            assert parameter.metadata["economy"] is False, path
            assert parameter.metadata["reference"], path


def test_every_forecast_parameter_has_a_line():
    paths = {path for line in LINES.values() for path in line.targets}
    forecasts = [
        p.name
        for authority in (
            parameters.gov.hmrc,
            parameters.gov.revenue_scotland,
            parameters.gov.wra,
        )
        for p in authority.get_descendants()
        if ".statistics.forecast" in p.name and hasattr(p, "values_list")
    ]
    assert forecasts
    assert set(forecasts) <= paths


def test_forecasts_cover_only_the_forecast_years():
    # The loader extends every parameter backwards and forwards, so read the
    # years written in the YAML files.
    root = Path(__file__).parents[1] / "parameters"
    for line in LINES.values():
        for path in line.targets:
            if ".statistics.forecast" not in path:
                continue
            directory, _, keys = path.partition(".statistics.")
            node = yaml.safe_load(
                (root / directory.replace(".", "/") / "statistics.yaml").read_text()
            )
            for key in keys.split("."):
                node = node[key]
            years = sorted(int(str(instant)[:4]) for instant in node["values"])
            assert years == list(FORECAST_YEARS), path


def test_outturn_receipts_are_not_overwritten():
    # HMRC outturn, kept next to the OBR forecast: the OBR's 2025-26 bank levy
    # outturn is £1.442bn, HMRC's £1.4bn.
    receipts = parameters.gov.hmrc.bank_levy.statistics.receipts
    assert receipts("2025-01-01") == 1_400_000_000


# 2027-28 targets in £ billion, to the nearest £10 million (diverted profits tax to
# £5 million, the devolved levies to £1 million).
TARGETS_2027_BN = {
    "corporation_tax_onshore": 110.39,
    "corporation_tax_offshore": 1.13,
    "domestic_top_up_tax": 0.15,
    "multinational_top_up_tax": 0.37,
    "bank_surcharge": 2.39,
    "bank_levy": 1.63,
    "apprenticeship_levy": 4.77,
    "employer_ni": 157.49,
    "energy_profits_levy": 3.10,
    "electricity_generator_levy": 0.19,
    "digital_services_tax": 1.11,
    "diverted_profits_tax": 0.115,
    "soft_drinks_industry_levy": 0.40,
    "plastic_packaging_tax": 0.25,
    "residential_property_developer_tax": 0.10,
    "climate_change_levy": 1.73,
    "landfill_tax": 0.37,
    "aggregates_levy": 0.36,
    "scottish_landfill_tax": 0.022,
    "landfill_disposals_tax": 0.030,
    "scottish_aggregates_tax": 0.046,
    "air_passenger_duty": 4.74,
    "alcohol_duty": 13.03,
    "tobacco_duty": 7.33,
    "business_rates": 38.00,
    "gambling_duty": 5.42,
    "insurance_premium_tax": 9.43,
    "fuel_duty": 25.71,
    "vat": 193.97,
}


@pytest.mark.parametrize("name", sorted(TARGETS_2027_BN))
def test_2027_28_targets(name):
    expected = TARGETS_2027_BN[name]
    assert target(LINES[name], 2027) / 1e9 == pytest.approx(
        expected, abs=0.005 if expected > 0.05 else 0.0005
    )


@pytest.mark.parametrize("property_type", ["non_residential", "residential"])
def test_corporate_sdlt_targets_are_the_existing_projections(property_type):
    value = target(LINES[f"sdlt_{property_type}_corporate"], 2027)
    statistics = parameters.gov.hmrc.stamp_duty.statistics
    projection = getattr(statistics, property_type).corporate.revenue
    assert value == projection("2027-01-01")
    # 2024-25 outturn, which the OBR's growth in these receipts raises.
    outturn = {"non_residential": 3_260_000_000, "residential": 1_230_000_000}
    assert projection("2024-01-01") == outturn[property_type]
    assert value > outturn[property_type]


# An illustrative table: two firms, enough to check the gap arithmetic. It is
# not data, and its totals say nothing about the size of any real gap.
def illustrative_dataset(year: int) -> UKSingleYearDataset:
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [40],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [1.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
            }
        ),
        firm=pd.DataFrame(
            {
                "firm_id": [1, 2],
                "firm_weight": [10.0, 3.0],
                "firm_taxable_trading_profit": [1_000_000.0, 0.0],
                "firm_paybill": [4_000_000.0, 0.0],
                "firm_employees": [40.0, 0.0],
            }
        ),
        fiscal_year=year,
    )


def test_gap_arithmetic_on_an_illustrative_table():
    year = 2027
    simulation = Microsimulation(dataset=illustrative_dataset(year))
    gaps = firm_receipts_gap(simulation, year)
    assert list(gaps.index) == list(LINES)
    assert np.isfinite(gaps[["target", "model", "gap"]].to_numpy()).all()
    assert (gaps.gap == gaps.target - gaps.model).all()
    # Firm 1, weight 10: corporation tax at the 25% main rate on £1m of
    # profit is £250,000, so £2.5m weighted. Firm 2 has no profit.
    assert gaps.loc["corporation_tax_onshore", "model"] == pytest.approx(
        2_500_000, abs=1
    )
    # Apprenticeship levy: 0.5% x £4m less the £15,000 allowance = £5,000,
    # so £50,000 weighted.
    assert gaps.loc["apprenticeship_levy", "model"] == pytest.approx(50_000, abs=1)


def test_gap_refuses_years_without_a_forecast():
    for year in (2025, 2032):
        with pytest.raises(ValueError):
            firm_receipts_gap(None, year)
