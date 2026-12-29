from policyengine_uk.model_api import *
from policyengine_uk.utils.main_rate_first_year_allowance import (
    main_rate_first_year_allowance_rates,
    main_rate_spend_after_aia,
)


class firm_main_pool_balance(Variable):
    value_type = float
    entity = Firm
    label = "Firm main pool balance before writing-down allowance"
    documentation = (
        "Available qualifying expenditure in the main pool less disposal "
        "receipts (AQE less TDR): the balance brought forward plus main-rate "
        "spend that no first-year allowance covers, less disposal proceeds. "
        "Disposal receipts are reduced by the full expensing balancing charge "
        "(section 59A), so a disposal of fully expensed plant does not reduce "
        "the pool. "
        "Spend on which a first-year allowance is claimed joins the pool only "
        "next year (section 58(5) of the Capital Allowances Act 2001). "
        "Negative where disposals exceed the pool."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/55",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/58",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/59A",
    )

    def formula(firm, period, parameters):
        used_unrelieved = firm("firm_capex_main_pool_used", period) - firm(
            "firm_aia_main_pool_used", period
        )
        rates = main_rate_first_year_allowance_rates(parameters, period)
        spend_after_aia = main_rate_spend_after_aia(firm, period)
        # Spend with a first-year allowance joins the pool next year.
        new_pooled = sum(
            spend for rate, spend in zip(rates, spend_after_aia) if rate == 0
        )
        disposals = max_(
            firm("firm_disposal_proceeds_main_pool", period)
            - firm("firm_full_expensing_balancing_charge", period),
            0,
        )
        return (
            firm("firm_main_pool_brought_forward", period)
            + used_unrelieved
            + new_pooled
            - disposals
        )
