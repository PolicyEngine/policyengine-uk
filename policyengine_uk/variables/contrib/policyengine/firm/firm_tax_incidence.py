from policyengine_uk.model_api import *
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _vat_under_reform_rules_at_baseline_rates,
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


def _weighted_firm_total(simulation, variable: str, period) -> float:
    firms = simulation.populations.get("firm")
    if firms is None or firms.count == 0:
        return 0.0
    return float((firms(variable, period) * firms("firm_weight", period)).sum())


def _firm_total_changed(simulation, variables, period) -> bool:
    baseline = simulation.baseline
    return any(
        _weighted_firm_total(simulation, variable, period)
        != _weighted_firm_total(baseline, variable, period)
        for variable in variables
    )


def _consumer_terms_changed(simulation, period) -> bool:
    """Whether the reform changes a firm-side tax that is passed to
    consumers: VAT through its rules (registration, the flat rate scheme,
    partial exemption) at baseline rates, as firm_tax_change_total counts
    it, or the soft drinks industry levy or plastic packaging tax."""
    firms = simulation.populations.get("firm")
    baseline_firms = simulation.baseline.populations.get("firm")
    if firms is not None and firms.count and baseline_firms is not None:
        vat_rule_change = _vat_under_reform_rules_at_baseline_rates(
            firms, baseline_firms, period
        ) - _weighted_firm_total(simulation.baseline, "firm_vat", period)
        if vat_rule_change != 0:
            return True
    return _firm_total_changed(
        simulation,
        ("soft_drinks_industry_levy", "plastic_packaging_tax"),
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
            "its rules, the soft drinks industry levy or the plastic "
            "packaging tax, while the firm_incidence consumer share is above "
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


class firm_tax_incidence(Variable):
    label = "Household incidence of firm-only tax changes"
    documentation = (
        "The household's share of firm_tax_change_total, split between "
        "capital (by shareholding, less the share that falls on foreign "
        "owners), consumers (by consumption_shareholding) and workers (by the "
        "household's share of the weighted employment income total) with the "
        "gov.contrib.policyengine.firm_incidence parameters, whose capital, "
        "consumer and labour shares must sum to 1. It raises an error if a "
        "reform also moves the same tax through corporate_incident_tax_change "
        "(with a capital share above 0), consumer_incident_tax_change (with a "
        "consumer share above 0) or the business rates outturn. Not "
        "yet a term of gov_tax or household_tax: it will be once a "
        "calibrated firm dataset is available."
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
        weight = household("household_weight", period)
        weighted_employment_income = (employment_income * weight).sum()
        labour = np.divide(
            employment_income,
            weighted_employment_income,
            out=np.zeros(household.count),
            where=weighted_employment_income > 0,
        )
        share = (
            p.capital * (1 - p.capital_foreign_share) * capital
            + p.consumer * consumer
            + p.labour * labour
        )
        return total * share
