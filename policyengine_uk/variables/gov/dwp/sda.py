from policyengine_uk.model_api import *
from policyengine_uk.utils.overlapping_benefits import total_above_nil

# Amounts are stored as 32-bit numbers, so a balance of exactly nil can come
# out as a small part of a penny, which rules that ask whether the allowance
# is paid would count.
HALF_PENNY = 0.005


def sda_after_overlap(person, period, parameters):
    """The full award less the overlapping benefits, never below nil."""
    benefits = parameters(period).gov.dwp.sda.overlapping_benefits
    balance = person("sda_pre_overlap", period) - total_above_nil(
        person, period, benefits
    )
    return where(balance < HALF_PENNY, 0, balance)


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
        return sda_after_overlap(person, period, parameters)
