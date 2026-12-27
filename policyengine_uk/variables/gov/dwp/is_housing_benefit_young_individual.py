from policyengine_uk.model_api import *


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
        "the carer's status. A care leaver (is_care_leaver) under 25, or "
        "under 22 before 31 May 2021, is exempt too, with no minimum age. "
        "The model does not apply the exceptions for "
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
        # Reg 2(1) "young individual" paras (b) to (f) and (i) (Northern
        # Ireland: SR 2006/405 reg 2(1) paras (b) and (c)): a claimant "who has
        # not attained the age of 25 years" and has left care by a listed route.
        care_leaver = benunit.any(
            person("is_claimant_or_partner", period)
            & person("is_care_leaver", period)
            & (
                person("age", period)
                < lha.care_leaver_exception.housing_benefit_age_limit
            )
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
            & ~care_leaver
            & ~requires_overnight_care
            & ~carer_exempt
        )
