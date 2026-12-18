"""Who may use the VAT flat rate scheme (VAT Regulations 1995 regs 55L, 55M)."""

from policyengine_core.model_api import where
from policyengine_core.periods import period as period_

from policyengine_uk.utils.supplied_inputs import supplied_for_firms


def meets_flat_rate_scheme_limits(firm, period, parameters, flat_rate_turnover):
    """The joining limit on taxable turnover for a firm joining in the year,
    and the leaving limit on VAT-inclusive turnover for a continuing member.

    ``flat_rate_turnover`` is firm_flat_rate_turnover, passed in because it
    moves with the VAT rates: firm_tax_change_total tests the reform's limits
    at the baseline's rates.
    """
    p = parameters.gov.hmrc.vat.flat_rate
    return where(
        firm("firm_flat_rate_scheme_continuing_member", period),
        flat_rate_turnover <= p.leave_threshold,
        firm("firm_vat_taxable_turnover", period) <= p.join_threshold,
    )


def flat_rate_scheme_eligible_at(firm, period, flat_rate_turnover):
    """firm_flat_rate_scheme_eligible with another ``flat_rate_turnover``.
    A supplied value stands."""
    period = period_(period)
    parameters = firm.simulation.tax_benefit_system.get_parameters_at_instant(
        period.start
    )
    return where(
        supplied_for_firms(firm, "firm_flat_rate_scheme_eligible", period),
        firm("firm_flat_rate_scheme_eligible", period),
        meets_flat_rate_scheme_limits(firm, period, parameters, flat_rate_turnover),
    )
