import pandas as pd

from policyengine_uk.model_api import *
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.utils.flat_rate_scheme import (
    flat_rate_liability_at,
    flat_rate_scheme_eligible_at,
)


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
    reform's order of firms. Only firm_output_vat reads the rates, and
    firm_flat_rate_turnover takes them through it, so those two come from the
    baseline, matched by firm id, and everything else from the reform. The
    flat rate scheme's leaving limit, its limited cost trader test and its
    liability are worked out on that turnover too. This repeats the two
    top-level choices in firm_vat and firm_vat_liability_if_registered; keep
    them in step."""
    rows = _baseline_rows(firms, baseline_firms)
    registered = firms("firm_vat_registered", period)
    flat_rate_turnover = baseline_firms("firm_flat_rate_turnover", period)[rows]
    uses_flat_rate = firms(
        "firm_uses_flat_rate_scheme", period
    ) & flat_rate_scheme_eligible_at(firms, period, flat_rate_turnover)
    flat_rate = flat_rate_liability_at(firms, period, flat_rate_turnover)
    normal = baseline_firms("firm_output_vat", period)[rows] - firms(
        "firm_recoverable_input_vat", period
    )
    return where(registered, where(uses_flat_rate, flat_rate, normal), 0)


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
    label = "UK change in firm-only and firm-borne tax"
    documentation = (
        "The change in firm_only_tax summed over the simulation's firms with "
        "firm_weight, the reform less its baseline, less the change in the "
        "weighted Employment Allowance, each computed by its own simulation "
        "on its own employer National Insurance liabilities. Household "
        "ni_employer counts the change in gross employer National Insurance, "
        "so subtracting the full change in the allowance leaves the change "
        "in what firms pay after it: a firm that stays under the allowance "
        "after a rate rise nets to zero. It also adds the change in firm "
        "VAT from VAT rules other than the rates (the registration "
        "threshold, the flat rate scheme and partial exemption, including "
        "the de minimis tests), with the "
        "rates held at baseline, since household vat already carries rate "
        "changes; a reform that changes both drops their interaction. It "
        "adds the change in the weighted firm_borne_tax too: fuel duty, "
        "insurance premium tax and climate change levy that firms bear "
        "through prices, on firms' own fuel, insurance and energy, and the "
        "cost of UK ETS allowances, which no household term counts. "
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
