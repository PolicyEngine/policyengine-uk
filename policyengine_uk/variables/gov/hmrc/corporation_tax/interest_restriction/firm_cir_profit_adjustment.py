from policyengine_uk.model_api import *
from policyengine_uk.utils.data_source import built_from_data
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _baseline_rows,
    _firms,
)


def _net_disallowance(firms, period):
    return firms("firm_cir_disallowed_interest", period) - firms(
        "firm_cir_reactivated_interest", period
    )


class firm_cir_profit_adjustment(Variable):
    value_type = float
    entity = Firm
    label = "Firm corporate interest restriction adjustment to taxable profit"
    documentation = (
        "The amount the corporate interest restriction adds to taxable "
        "profit; negative where reactivated interest is deducted. Where "
        "firm_profit_before_interest_restriction is true, the supplied profit "
        "is before the restriction, so this is the disallowed interest less "
        "the reactivated interest. Otherwise (the default) the supplied "
        "profit is the tax-return figure, already after the restriction, so "
        "this is only the change from the baseline: the disallowed less "
        "reactivated interest under the reform, less the same under the "
        "baseline, for the same firm matched by firm_id. It is then 0 "
        "without a baseline, in a household situation, where the simulation "
        "has no firms, where no such firm supplies net tax-interest expense or "
        "disallowed interest brought forward, and where the reform leaves the "
        "restriction and its inputs unchanged. Otherwise a baseline with "
        "other firms, or a different number of them, raises an error."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/373",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/376",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/379",
    )

    def formula(firm, period, parameters):
        own = _net_disallowance(firm, period)
        before = firm("firm_profit_before_interest_restriction", period)
        # Without interest expense or disallowed interest brought forward the
        # restriction is nil in both simulations, so the baseline is not read
        # (and its firms need not match) unless a firm that needs the change
        # supplies one of them.
        supplied = (firm("firm_cir_net_tax_interest_expense", period) > 0) | (
            firm("firm_cir_disallowed_interest_brought_forward", period) > 0
        )
        simulation = firm.simulation
        baseline = getattr(simulation, "baseline", None)
        firms = _firms(simulation)
        if (
            baseline is None
            or not built_from_data(simulation)
            or firms is None
            or not (supplied & ~before).any()
        ):
            change = np.zeros(firm.count)
        else:
            baseline_firms = _firms(baseline)
            rows = _baseline_rows(firms, baseline_firms)
            change = own - _net_disallowance(baseline_firms, period)[rows]
        return where(before, own, change)
