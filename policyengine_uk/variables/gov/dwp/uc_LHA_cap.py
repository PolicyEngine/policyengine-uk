from policyengine_uk.model_api import *
from policyengine_uk.utils.lha import benunit_lha


class uc_LHA_cap(Variable):
    value_type = float
    entity = BenUnit
    label = "Applicable amount for LHA under Universal Credit"
    documentation = (
        "The lower of the claim’s rent and eligible service charges combined "
        "and its Local Housing Allowance limit, before housing cost "
        "contributions."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/22",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/21",
        "https://www.legislation.gov.uk/uksi/2013/382/schedule/1",
        "https://www.gov.uk/government/collections/universal-credit-local-housing-allowance-rates",
    ]

    def formula(benunit, period, parameters):
        """Universal Credit uses a monthly LHA determination.

        Schedule 1 to the Rent Officers (Universal Credit Functions) Order 2013
        determines monthly rates from monthly rents, with monthly national
        maxima set independently of the weekly Housing Benefit ones, so the
        weekly rate is not simply annualised. For Great Britain before April 2020,
        the calculation uses the published monthly rates as they stand.
        """
        relevant_payments = benunit("uc_renter_relevant_payments", period)
        monthly = benunit_lha(benunit, period, "rate", universal_credit=True)
        return min_(relevant_payments, monthly * MONTHS_IN_YEAR)
