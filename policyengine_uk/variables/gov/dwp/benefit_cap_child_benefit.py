from policyengine_uk.model_api import *


class benefit_cap_child_benefit(Variable):
    label = "Child Benefit counted towards the benefit cap"
    documentation = (
        "An election stops payment but preserves the claimant's entitlement. "
        "It counts only for somebody who claims Child Benefit: enter "
        "would_claim_child_benefit as false for a family that never claimed. "
        "Housing Benefit disregards Child Benefit as income (Schedule 5 "
        "paragraph 65), so regulation 75C(4) supplies no alternative amount."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/5/section/13A",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/80",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/75C",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/65",
        "https://www.legislation.gov.uk/ukpga/1992/8/section/11A",
        "https://www.legislation.gov.uk/nisr/2016/216/regulation/80",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/73C",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/6/paragraph/64",
    )

    def formula(benunit, period, parameters):
        paid = benunit("child_benefit", period)
        benefit = benunit.simulation.tax_benefit_system.get_variable("child_benefit")
        if benefit.is_neutralized:
            return paid
        # A positive award already includes any resumed payment. A zero
        # alone establishes neither an election nor a claim.
        elected = (
            (paid == 0)
            & benunit("child_benefit_opts_out", period)
            & benunit("would_claim_child_benefit", period)
        )
        if not elected.any():
            return paid
        return where(elected, benunit("child_benefit_entitlement", period), paid)
