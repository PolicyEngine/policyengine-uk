from policyengine_uk.model_api import *


class smi_modified_rules_apply(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    label = "Modified capital limit rules apply for Support for Mortgage Interest"
    documentation = (
        "Whether the Modified Rules give a legacy benefit or Pension Credit "
        "claimant the higher capital limit. Set this to true when the claim "
        "history meets the Modified Rules, including qualifying protected "
        "transfers to Pension Credit. The ordinary limit applies by default."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2017/725/regulation/11/2026-04-06",
        "https://www.legislation.gov.uk/uksi/2008/3195/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2017/176/regulation/11/2026-04-06",
        "https://www.legislation.gov.uk/nisr/2008/503/2026-04-06",
    )
