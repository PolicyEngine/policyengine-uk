from policyengine_uk.model_api import *


class firm_ct_instalment_interest_received(Variable):
    value_type = float
    entity = Firm
    label = "Interest HMRC paid the firm on overpaid instalments (memo)"
    documentation = (
        "A memo, in no total: interest HMRC pays a company on quarterly "
        "instalments of corporation tax it overpaid, "
        "firm_ct_instalment_overpaid_pound_years times HMRC's published "
        "rate. The model uses the rate at 30 April for the whole year. "
        "Interest the company pays on instalments it underpaid is a row of "
        "the fee table (hmrc_penalties.ct_instalment_interest)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = "https://www.gov.uk/government/publications/rates-and-allowances-hmrc-interest-rates-for-late-and-early-payments/rates-and-allowances-hmrc-interest-rates"

    def formula(firm, period, parameters):
        rate = parameters(
            period
        ).gov.hmrc.corporation_tax.overpaid_instalment_interest_rate
        return rate * max_(firm("firm_ct_instalment_overpaid_pound_years", period), 0)
