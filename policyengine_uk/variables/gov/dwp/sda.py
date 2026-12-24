from policyengine_uk.model_api import *


class sda(Variable):
    value_type = float
    entity = Person
    label = "Severe Disablement Allowance"
    documentation = (
        "Severe Disablement Allowance payable after the overlapping benefits "
        "rules. Regulation 4(5)(a) of the Social Security (Overlapping "
        "Benefits) Regulations 1979 deducts a contributory benefit from a "
        "non-contributory one, regulation 6 and Schedule 1 deduct a war "
        "widow's or widower's pension, and regulation 12 deducts the whole of the "
        "other benefit except additional pension and graduated retirement "
        "benefit. Only the balance is payable. Carer's Allowance is reduced "
        "by this allowance, not the other way round "
        "(gov.dwp.carers_allowance.overlapping_benefits)."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/4",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/12",
        "https://www.legislation.gov.uk/uksi/1979/597/schedule/1",
    )

    def formula(person, period, parameters):
        overlapping_benefits = parameters(period).gov.dwp.sda.overlapping_benefits
        # A negative input for one benefit doesn't offset another.
        overlapping = sum(
            max_(person(benefit, period), 0) for benefit in overlapping_benefits
        )
        return max_(person("sda_pre_overlap", period) - overlapping, 0)
