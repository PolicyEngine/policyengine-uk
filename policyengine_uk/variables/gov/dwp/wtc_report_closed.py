from policyengine_uk.model_api import *
from policyengine_uk.utils.tax_credit_claims import (
    claim_ends_report,
    earlier_claim_ended_report,
)


class wtc_report_closed(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Reported Working Tax Credit award ended by a Universal Credit claim"
    documentation = (
        "In 2023-24 and 2024-25, evidence of a UC claim is an entered "
        "claim (including would_claim_uc), a positive UC payment or a "
        "claim at legacy closure. For an earlier claim before 2022, "
        "entered capital above the UC limit prevents termination unless "
        "a payment was recorded. A report carried "
        "forward across such a claim cannot establish a continuing award. "
        "A later positive report supplies fresh evidence of an award."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/8",
        "https://www.legislation.gov.uk/uksi/2014/1230/regulation/6A",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/6",
        "https://www.legislation.gov.uk/nisr/2016/226/regulation/4A",
    )

    def formula(benunit, period, parameters):
        return benunit("wtc_terminated_by_universal_credit_claim", period)

    def formula_2023_01_01(benunit, period, parameters):
        return claim_ends_report(
            benunit, period, parameters
        ) | earlier_claim_ended_report(
            benunit, period, parameters, "working_tax_credit_reported"
        )

    def formula_2025_01_01(benunit, period, parameters):
        return benunit("wtc_terminated_by_universal_credit_claim", period)
