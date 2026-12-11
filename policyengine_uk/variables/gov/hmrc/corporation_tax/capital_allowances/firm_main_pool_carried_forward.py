from policyengine_uk.model_api import *
from policyengine_uk.utils.main_rate_first_year_allowance import (
    main_rate_first_year_allowance_rates,
    main_rate_spend_after_aia,
)


class firm_main_pool_carried_forward(Variable):
    value_type = float
    entity = Firm
    label = "Firm main pool carried forward"
    documentation = (
        "Tax written-down value of the main pool carried to next year: the "
        "pool balance less the writing-down allowance (zero after a balancing "
        "charge), plus the part of this year's first-year allowance spend not "
        "relieved by the allowance, which joins the pool next year."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/58"

    def formula(firm, period, parameters):
        balance = max_(firm("firm_main_pool_balance", period), 0)
        written_down = balance - firm("firm_main_pool_writing_down_allowance", period)
        fully_expensed = add(
            firm,
            period,
            ["firm_capex_main_pool_new", "firm_capex_main_pool_new_for_leasing"],
        ) - firm("firm_main_pool_new_expenditure_after_full_expensing", period)
        full_expensing_balance = max_(
            fully_expensed - firm("firm_full_expensing_allowance", period), 0
        )
        rates = main_rate_first_year_allowance_rates(parameters, period)
        spend_after_aia = main_rate_spend_after_aia(firm, period)
        with_allowance = sum(
            spend for rate, spend in zip(rates, spend_after_aia) if rate > 0
        )
        fya_balance = with_allowance - firm(
            "firm_main_rate_first_year_allowance", period
        )
        return written_down + full_expensing_balance + fya_balance
