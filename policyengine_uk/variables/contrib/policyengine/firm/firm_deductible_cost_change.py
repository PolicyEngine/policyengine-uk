from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _baseline_rows,
)


def _change(firm, baseline_firms, rows, variable, period):
    reform = np.asarray(firm(variable, period), dtype=float)
    baseline = np.asarray(baseline_firms(variable, period), dtype=float)
    return reform - baseline[rows]


class firm_deductible_cost_change(Variable):
    value_type = float
    entity = Firm
    label = "Change in a firm's deductible costs that falls on its profits"
    documentation = (
        "With the corporation tax feedback on "
        "(gov.contrib.policyengine.firm_feedback.corporation_tax), the "
        "reform's deductible modelled costs less the baseline's for the same "
        "firm, matched by firm id, as far as they fall on profits: the "
        "change in firm_deductible_costs times the firm-only capital share "
        "(gov.contrib.policyengine.firm_incidence.capital), plus the change "
        "in firm_deductible_employer_ni times the share of employer National "
        "Insurance not passed to pay that falls on capital "
        "(1 - employee_incidence) x capital_incidence under "
        "gov.contrib.policyengine.employer_ni, which is 0 at the defaults, "
        "both times firm_deductible_costs_ordinary_trade_share, the share of "
        "costs attributed to the ordinary trade (default 1). "
        "Taxable profit falls by this amount. 0 with the switch off, in a "
        "simulation that is its own baseline, or with no firms. Works in "
        "situations as well as data-built simulations; it needs no weights."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2009/4/section/54"

    def formula(firm, period, parameters):
        p = parameters(period).gov.contrib.policyengine
        if not p.firm_feedback.corporation_tax:
            return firm.empty_array()
        simulation = firm.simulation
        baseline = getattr(simulation, "baseline", None)
        if baseline is None or not getattr(simulation, "changed_from_baseline", False):
            return firm.empty_array()
        baseline_firms = baseline.populations.get(firm.entity.key)
        if firm.count == 0:
            return firm.empty_array()
        rows = _baseline_rows(firm, baseline_firms)
        costs = _change(firm, baseline_firms, rows, "firm_deductible_costs", period)
        employer_ni = _change(
            firm, baseline_firms, rows, "firm_deductible_employer_ni", period
        )
        ni = p.employer_ni
        ni_share = (1 - ni.employee_incidence) * ni.capital_incidence
        ordinary = np.clip(
            firm("firm_deductible_costs_ordinary_trade_share", period), 0, 1
        )
        return (costs * p.firm_incidence.capital + employer_ni * ni_share) * ordinary
