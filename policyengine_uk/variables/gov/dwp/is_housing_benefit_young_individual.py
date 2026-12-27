from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit_unused_bedrooms import (
    has_spare_bedroom,
)


class is_housing_benefit_young_individual(Variable):
    value_type = bool
    entity = BenUnit
    label = "Young individual (Housing Benefit)"
    documentation = (
        "A single claimant below the shared accommodation age threshold "
        "counts as a young individual unless they are a lone parent or "
        "need overnight care. Qualifying parents and carers are also "
        "exempt from 4 December 2013 in Great Britain and 20 February 2017 "
        "in Northern Ireland. These dates also apply when the user supplies "
        "the carer's status. A care leaver under the age limit is exempt too "
        "(housing_benefit_care_leaver_exception_applies). Use "
        "has_other_housing_benefit_shared_rate_exemption "
        "for separately assessed exceptions. The model does not infer them for "
        "a housing association landlord, former hostel "
        "residents, offenders under multi-agency management, and victims of "
        "domestic violence and modern slavery."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2013/2828/regulation/2/made",
        "https://www.legislation.gov.uk/uksi/2021/546/made",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/2",
        "https://www.legislation.gov.uk/nisr/2021/118/made",
        "https://www.legislation.gov.uk/nisr/2016/326/regulation/3/made",
        "https://www.legislation.gov.uk/nisr/2016/432/regulation/7/made",
    )

    def formula(benunit, period, parameters):
        lha = parameters(period).gov.dwp.LHA
        threshold = lha.shared_accommodation_age_threshold
        person = benunit.members
        requires_overnight_care = benunit.any(
            person("is_claimant_or_partner", period)
            & person("meets_lha_overnight_care_condition", period)
        )
        # In Great Britain the exemption began after the extra bedroom.
        # Northern Ireland introduced both together.
        country = benunit.household("country", period)
        carer = lha.qualifying_parent_or_carer
        carer_exempt = where(
            country == country.possible_values.NORTHERN_IRELAND,
            carer.northern_ireland,
            carer.great_britain_young_individual_exemption,
        ) & benunit("is_housing_benefit_qualifying_parent_or_carer", period)
        return (
            benunit("is_housing_benefit_single_claimant", period)
            & (benunit("eldest_claimant_or_partner_age", period) < threshold)
            & ~benunit("housing_benefit_care_leaver_exception_applies", period)
            & ~requires_overnight_care
            & ~(carer_exempt & has_spare_bedroom(benunit, period))
            & ~benunit("has_other_housing_benefit_shared_rate_exemption", period)
        )
