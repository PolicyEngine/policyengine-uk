import pandas as pd

from policyengine_uk.model_api import *
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.measurement_branches import drop_calculated_values

# The VAT rates under gov.hmrc.vat. Household vat carries a change in them,
# so the firm-only total holds them at baseline.
VAT_RATE_PARAMETERS = ("standard_rate", "reduced_rate")
BASELINE_RATES_BRANCH = "firm_vat_at_baseline_vat_rates"


def _firms(simulation):
    firms = simulation.populations.get("firm")
    if firms is None or firms.count == 0:
        return None
    return firms


def _baseline_rows(firms, baseline_firms) -> np.ndarray:
    """For each of the reform's firms, the row that holds the same firm in
    the baseline, matched by firm id. The two simulations may give their
    firms in different orders, but must give the same firms, each once."""
    ids = pd.Index(np.asarray(firms.ids))
    baseline_ids = pd.Index(
        [] if baseline_firms is None else np.asarray(baseline_firms.ids)
    )
    if len(ids) != len(baseline_ids):
        raise ValueError(
            "The baseline holds a different number of firms from the "
            "reform, so their taxes cannot be compared firm by firm. "
            "Build both from the same firm table."
        )
    if not (ids.is_unique and baseline_ids.is_unique):
        raise ValueError(
            "A firm id repeats in the reform or the baseline, so their taxes "
            "cannot be compared firm by firm. Give each firm one row."
        )
    rows = baseline_ids.get_indexer(ids)
    if (rows < 0).any():
        raise ValueError(
            "The baseline holds different firms from the reform, so their "
            "taxes cannot be compared firm by firm. Build both from the same "
            "firm table."
        )
    return rows


def _weighted(firms, values, period) -> np.ndarray:
    """``values`` times each firm's weight in double precision: model values
    are single precision, in which a national total of billions of pounds
    loses changes of thousands."""
    return np.asarray(values).astype(float) * np.asarray(
        firms("firm_weight", period)
    ).astype(float)


def _weighted_change(firms, baseline_firms, variable: str, period) -> float:
    """The change in the weighted total of ``variable``, reform less
    baseline. Each firm is differenced before summing, so firms that do not
    change contribute exactly 0."""
    rows = _baseline_rows(firms, baseline_firms)
    reform = _weighted(firms, firms(variable, period), period)
    baseline = _weighted(baseline_firms, baseline_firms(variable, period), period)
    return float((reform - baseline[rows]).sum())


def _vat_under_reform_rules_at_baseline_rates(
    firms, baseline_firms, period
) -> np.ndarray:
    """Each firm's VAT under the reform's rules (registration, the flat rate
    scheme and partial exemption) with the VAT rates held at baseline, in the
    reform's order of firms: firm_vat in a branch of the reform whose VAT
    rates (VAT_RATE_PARAMETERS) are the baseline's. Everything else is the
    reform's, including any variable it redefines or neutralises, which the
    branch works out at the baseline's rates. Where the rates are the
    baseline's already, this is the reform's own firm_vat."""
    _baseline_rows(firms, baseline_firms)
    simulation = firms.simulation
    rates = simulation.tax_benefit_system.parameters.gov.hmrc.vat
    baseline_rates = (
        baseline_firms.simulation.tax_benefit_system.parameters.gov.hmrc.vat
    )
    if all(
        rates.children[name] == baseline_rates.children[name]
        for name in VAT_RATE_PARAMETERS
    ):
        return firms("firm_vat", period)
    # get_branch returns an existing branch of that name, or this simulation
    # if it has that name, so take a name in use by neither.
    name = BASELINE_RATES_BRANCH
    while name in simulation.branches or name == simulation.branch_name:
        name += "_"
    branch = simulation.get_branch(name, clone_system=True)
    try:
        if branch.tax_benefit_system is simulation.tax_benefit_system:
            raise RuntimeError(
                "Holding the VAT rates at baseline requires a cloned "
                "tax-benefit system; refusing to change the reform's own."
            )
        branch_rates = branch.tax_benefit_system.parameters.gov.hmrc.vat
        for parameter in VAT_RATE_PARAMETERS:
            branch_rates.children[parameter].values_list = [
                value.clone()
                for value in baseline_rates.children[parameter].values_list
            ]
        branch.tax_benefit_system.reset_parameter_caches()
        drop_calculated_values(branch)
        # Through the population, so a microsimulation returns an
        # unweighted array.
        return branch.populations[firms.entity.key]("firm_vat", period)
    finally:
        simulation.branches.pop(name, None)


def _vat_rule_change(firms, baseline_firms, period) -> float:
    """The change in weighted firm VAT from VAT rules other than the rates."""
    rows = _baseline_rows(firms, baseline_firms)
    reform = _weighted(
        firms,
        _vat_under_reform_rules_at_baseline_rates(firms, baseline_firms, period),
        period,
    )
    baseline = _weighted(baseline_firms, baseline_firms("firm_vat", period), period)
    return float((reform - baseline[rows]).sum())


class firm_tax_change_total(Variable):
    label = "UK change in firm-only and firm-borne tax and UK ETS allowance cost"
    documentation = (
        "The change in firm_only_tax summed over the simulation's firms with "
        "firm_weight, the reform less its baseline, less the change in the "
        "weighted Employment Allowance, each computed by its own simulation "
        "on its own employer National Insurance liabilities. Household "
        "ni_employer counts the change in gross employer National Insurance, "
        "so subtracting the full change in the allowance leaves the change "
        "in what firms pay after it: a firm that stays under the allowance "
        "after a rate rise nets to zero. It also adds the change in firm "
        "VAT from VAT rules other than the rates (the registration and "
        "deregistration thresholds, the flat rate scheme, including leaving "
        "it part-way through the year, partial exemption, including the de "
        "minimis tests, the second-hand and tour operators' margin schemes, "
        "bad debt relief, the reverse charge, import VAT and the "
        "agricultural flat rate scheme), with the "
        "rates held at baseline, since household vat already carries rate "
        "changes; a reform that changes both drops their interaction. It "
        "adds the change in the weighted firm_borne_tax too: fuel duty, "
        "insurance premium tax, climate change levy and energy bill levies "
        "that firms bear through prices, on firms' own fuel, insurance and "
        "energy, and the "
        "cost of UK ETS allowances, which no household term counts. It is "
        "a receipts figure apart from that one term: the change in "
        "firm_uk_ets_cost is a firm cost, not a tax, so a carbon price reform "
        "moves the total, and firm_tax_incidence passes that change to "
        "households. firm_eu_ets_allowance_cost is a supplied amount, so it "
        "never changes this total. "
        "Without a supplied prior-year "
        "input, the 2020-21 to 2024-25 limit on prior-year liabilities reads "
        "the previous year's payroll, or failing that an estimate from this "
        "year's (marked by firm_prior_year_liabilities_estimated), under the "
        "previous year's rules in each simulation. So only a reform that "
        "covers the previous year can move a firm across the limit. Every "
        "household carries the same "
        "total. It is 0 without a baseline, in a household situation (which "
        "has no UK population of firms to sum), and where the simulation has "
        "no firms. The baseline must carry the same firms, which are matched by "
        "firm_id, not by row; a baseline with other firms, or a different "
        "number of them (including none), raises an error. Firms' changes "
        "are summed in double precision."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(household, period, parameters):
        simulation = household.simulation
        zero = np.zeros(household.count)
        baseline = simulation.baseline
        if baseline is None or not built_from_data(simulation):
            return zero
        firms = _firms(simulation)
        if firms is None:
            return zero
        baseline_firms = _firms(baseline)
        change = (
            _weighted_change(firms, baseline_firms, "firm_only_tax", period)
            - _weighted_change(firms, baseline_firms, "employment_allowance", period)
            + _vat_rule_change(firms, baseline_firms, period)
            + _weighted_change(firms, baseline_firms, "firm_borne_tax", period)
        )
        return zero + change
