from policyengine_uk.model_api import *


class smi_modified_rules_apply(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Modified capital limit rules apply for Support for Mortgage Interest"
    documentation = (
        "Whether the Modified Rules give a legacy benefit or Pension Credit "
        "claimant the higher capital limit. The model assumes these rules "
        "apply to legacy awards. Set this to false for a legacy award outside "
        "the rules or to true for a protected Pension Credit transfer. "
        "The ordinary Pension Credit limit applies by default."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/11/2026-04-06",
        "https://www.legislation.gov.uk/uksi/2008/3195/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/11/2026-04-06",
        "https://www.nidirect.gov.uk/articles/support-mortgage-interest",
    )

    def formula(benunit, period, parameters):
        legacy = benunit("in_receipt_of_income_support_jsa_ib_or_esa_ir", period)
        return legacy & (benunit("pension_credit", period) <= 0)
