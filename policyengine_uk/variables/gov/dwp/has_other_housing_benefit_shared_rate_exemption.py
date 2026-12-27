from policyengine_uk.model_api import *


class has_other_housing_benefit_shared_rate_exemption(Variable):
    value_type = bool
    entity = BenUnit
    definition_period = YEAR
    default_value = False
    label = "Other Housing Benefit exemption from the young individual rule"
    documentation = (
        "The claimant meets another statutory exception to the young "
        "individual definition for this period and jurisdiction, such as "
        "the domestic violence exception with the required evidence. "
        "If omitted, the model assumes no other exemption applies. "
        "Enter it for each tax year it applies to. It does not establish "
        "exclusive use of accommodation. For a care leaver, use "
        "is_housing_benefit_care_leaver instead: it also spares them the rule "
        "for shared homes in regulation 13D(2)(a)(ii). Enter "
        "housing_benefit_shares_accommodation as false for a "
        "joint tenant with a bedroom and a sitting room of their own, whom the "
        "model presumes to share. Most working-age awards end on "
        "1 July 2026 (1 October 2026 in Northern Ireland). The model goes on "
        "with awards that are entered, so from then the result is an estimate "
        "for an award that continues."
    )
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2022/942/made",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2025/1148/article/7",
        "https://www.legislation.gov.uk/nisr/2025/176",
    )

    def formula(benunit, period, parameters):
        # A year without an entry has no exemption, even after an earlier one.
        return False
