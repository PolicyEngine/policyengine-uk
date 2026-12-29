from policyengine_uk.model_api import *
from policyengine_uk.utils.uk_totals import EMPLOYMENT_INCOME_TOTAL
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _vat_rule_change,
    _weighted_change,
)

SHARE_TOLERANCE = 1e-6
# The series household business_rates sums (baseline_business_rates).
BUSINESS_RATES_OUTTURN_SERIES = (
    "ENGLAND",
    "ENGLAND_CENTRAL_LIST",
    "SCOTLAND",
    "WALES",
    "WALES_CENTRAL_LIST",
    "NORTHERN_IRELAND",
)


def _check_shares(p) -> None:
    shares = {
        "capital": p.capital,
        "consumer": p.consumer,
        "labour": p.labour,
        "capital_foreign_share": p.capital_foreign_share,
    }
    for name, share in shares.items():
        if not -SHARE_TOLERANCE <= share <= 1 + SHARE_TOLERANCE:
            raise ValueError(
                f"gov.contrib.policyengine.firm_incidence.{name} is {share}; "
                "each incidence share must lie between 0 and 1."
            )
    total = p.capital + p.consumer + p.labour
    if abs(total - 1) > SHARE_TOLERANCE:
        raise ValueError(
            "The gov.contrib.policyengine.firm_incidence capital, consumer and "
            f"labour shares sum to {total}, not 1."
        )


def _firm_total_changed(simulation, variables, period) -> bool:
    firms = _firms(simulation)
    if firms is None:
        return False
    baseline_firms = _firms(simulation.baseline)
    return any(
        _weighted_change(firms, baseline_firms, variable, period) != 0
        for variable in variables
    )


def _consumer_terms_changed(simulation, period) -> bool:
    """Whether the reform changes a firm-side tax that is passed to
    consumers: VAT through its rules (registration, the flat rate scheme,
    partial exemption) at baseline rates, as firm_tax_change_total counts
    it, the soft drinks industry levy, plastic packaging tax, air passenger
    duty, Scottish air departure tax or vaping products duty, or a tax
    firms bear through prices (firm_borne_tax: fuel duty, insurance premium
    tax, climate change levy, energy bill levies and the UK ETS allowance
    cost)."""
    firms = _firms(simulation)
    if firms is not None and _vat_rule_change(
        firms, _firms(simulation.baseline), period
    ):
        return True
    return _firm_total_changed(
        simulation,
        (
            "soft_drinks_industry_levy",
            "plastic_packaging_tax",
            "air_passenger_duty",
            "scottish_air_departure_tax",
            "firm_vaping_products_duty",
            "firm_borne_tax",
        ),
        period,
    )


def _check_one_lever(simulation, p, period) -> None:
    """Raise if a reform moves a firm-side tax through both its firm rules
    and the household lever that shares the same allocation key, which
    would count the change twice once firm_tax_incidence is a term of
    household tax."""
    baseline = simulation.baseline
    reform_p = simulation.tax_benefit_system.get_parameters_at_instant(period)
    baseline_p = baseline.tax_benefit_system.get_parameters_at_instant(period)
    budget = reform_p.gov.contrib.policyengine.budget
    baseline_budget = baseline_p.gov.contrib.policyengine.budget
    if (
        p.capital * (1 - p.capital_foreign_share) > 0
        and budget.corporate_incident_tax_change
        != baseline_budget.corporate_incident_tax_change
        and _firm_total_changed(simulation, ("firm_only_tax",), period)
    ):
        raise ValueError(
            "The reform sets gov.contrib.policyengine.budget."
            "corporate_incident_tax_change and also changes the weighted "
            "firm_only_tax, while the firm_incidence capital share is above "
            "0. Both reach households by shareholding, so the change would "
            "be counted twice: model it through the firm rules or the lump "
            "sum, not both."
        )
    if (
        p.consumer > 0
        and budget.consumer_incident_tax_change
        != baseline_budget.consumer_incident_tax_change
        and _consumer_terms_changed(simulation, period)
    ):
        raise ValueError(
            "The reform sets gov.contrib.policyengine.budget."
            "consumer_incident_tax_change and also changes firm VAT through "
            "its rules, the soft drinks industry levy, the plastic packaging "
            "tax, air passenger duty, Scottish air departure tax, vaping "
            "products duty or a tax firms bear through prices "
            "(firm_borne_tax), while "
            "the firm_incidence consumer share is above "
            "0. Both reach households by consumption_shareholding, so the "
            "change would be counted twice: model it through the firm rules "
            "or the lump sum, not both."
        )
    outturn = reform_p.gov.hmrc.business_rates.statistics.revenue
    baseline_outturn = baseline_p.gov.hmrc.business_rates.statistics.revenue
    outturn_moved = any(
        getattr(outturn, region) != getattr(baseline_outturn, region)
        for region in BUSINESS_RATES_OUTTURN_SERIES
    )
    if outturn_moved and _firm_total_changed(
        simulation, ("firm_business_rates",), period
    ):
        raise ValueError(
            "The reform changes both gov.hmrc.business_rates.statistics."
            "revenue, the outturn household business_rates reads, and the "
            "firm business rates rules. Change the multipliers and reliefs "
            "for firm-level analysis or the outturn for a household-only run, "
            "not both."
        )
    stamp_duty = reform_p.gov.hmrc.stamp_duty
    baseline_stamp_duty = baseline_p.gov.hmrc.stamp_duty
    for land, firm_tax in (
        ("non_residential", "firm_stamp_duty_land_tax"),
        ("residential", "firm_residential_stamp_duty_land_tax"),
    ):
        outturn_moved = (
            stamp_duty.statistics[land].corporate.revenue
            != baseline_stamp_duty.statistics[land].corporate.revenue
        )
        if outturn_moved and _firm_total_changed(simulation, (firm_tax,), period):
            raise ValueError(
                "The reform changes both gov.hmrc.stamp_duty.statistics."
                f"{land}.corporate.revenue, the outturn household "
                "corporate_sdlt reads, and the firm Stamp Duty Land Tax that "
                f"{firm_tax} works out. Both reach households by "
                "shareholding, so the change would be counted twice: change "
                "the rates and bands for firm-level analysis or the outturn "
                "for a household-only run, not both."
            )
    if stamp_duty.abolish != baseline_stamp_duty.abolish and _firm_total_changed(
        simulation,
        ("firm_stamp_duty_land_tax", "firm_residential_stamp_duty_land_tax"),
        period,
    ):
        raise ValueError(
            "The reform sets gov.hmrc.stamp_duty.abolish, which zeroes both "
            "household corporate_sdlt and the firm Stamp Duty Land Tax that "
            "firm_stamp_duty_land_tax and firm_residential_stamp_duty_land_tax "
            "work out, so the change would be counted twice. For firm-level "
            "analysis of non-residential land, set the rates of "
            "gov.hmrc.stamp_duty.non_residential.purchase and "
            "gov.hmrc.stamp_duty.non_residential.rent to 0 instead. For "
            "dwellings, set gov.hmrc.stamp_duty.residential.purchase."
            "company_flat_rate and gov.hmrc.stamp_duty.residential."
            "non_resident_surcharge.rate to 0, which only the firm variable "
            "reads. The higher rates on dwellings (gov.hmrc.stamp_duty."
            "residential.purchase.additional.rate) have no firm-only lever: "
            "households' purchases of additional dwellings pay them too."
        )


class firm_tax_incidence(Variable):
    label = "Household incidence of firm-only and firm-borne tax changes"
    documentation = (
        "The household's share of firm_tax_change_total, split between "
        "capital (by shareholding, less the share that falls on foreign "
        "owners), consumers (by consumption_shareholding) and workers (by the "
        "household's share of UK employment income: uk_total_employment_income "
        "where the data carries it, so that part of the UK keeps its national "
        "share, and otherwise the simulation's weighted total; the carried "
        "total holds baseline employment income) with the "
        "gov.contrib.policyengine.firm_incidence parameters, whose capital, "
        "consumer and labour shares must sum to 1. It raises an error if a "
        "reform also moves the same tax through corporate_incident_tax_change "
        "(with a capital share above 0), consumer_incident_tax_change (with a "
        "consumer share above 0), the business rates outturn, or the Stamp Duty "
        "Land Tax outturn (residential or non-residential) or abolition switch "
        "that household corporate_sdlt reads. Not yet a term of gov_tax or "
        "household_tax: it will be once a calibrated firm dataset is available."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(household, period, parameters):
        p = parameters(period).gov.contrib.policyengine.firm_incidence
        _check_shares(p)
        total = household("firm_tax_change_total", period)
        if not np.any(total):
            return np.zeros(household.count)
        _check_one_lever(household.simulation, p, period)
        capital = household("shareholding", period)
        consumer = household("consumption_shareholding", period)
        employment_income = household.sum(
            household.members("employment_income", period)
        )
        uk_total = household(EMPLOYMENT_INCOME_TOTAL, period)
        weight = household("household_weight", period)
        weighted_employment_income = (employment_income * weight).sum()
        denominator = where(uk_total > 0, uk_total, weighted_employment_income)
        labour = np.divide(
            employment_income,
            denominator,
            out=np.zeros(household.count),
            where=denominator > 0,
        )
        share = (
            p.capital * (1 - p.capital_foreign_share) * capital
            + p.consumer * consumer
            + p.labour * labour
        )
        return total * share
