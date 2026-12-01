from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._scottish_assessment import (
    scottish_assessment_dates,
    scottish_values_at_dates,
)
from policyengine_uk.variables.household.demographic.country import Country


class council_tax_reduction_pensioner_family_premium(Variable):
    value_type = float
    entity = BenUnit
    label = "Council Tax Reduction pensioner family premium"
    documentation = (
        "Councils add the family premium to a pensioner's applicable amount "
        "when their family includes a child or young person. The Welsh "
        "Ministers retain it. The Secretary of State made England's nil for "
        "reduction weeks beginning after 1 May 2016. The Scottish Ministers "
        "removed the ordinary premium on 1 May 2016 and retain a separate "
        "premium where the applicant's award history establishes continuing "
        "entitlement. The annual model reads the Scottish rates on 30 April "
        "unless the assessment date is supplied, so the ordinary premium "
        "applies in model year 2016."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/6",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/2/part/2/paragraph/3",
        "https://www.legislation.gov.uk/uksi/2015/2041/regulation/3/made",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/1/paragraph/1",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/2/paragraph/3",
        "https://www.legislation.gov.uk/ssi/2016/81/regulation/2/made",
        "https://www.legislation.gov.uk/ssi/2016/81/regulation/18/made",
        "https://www.legislation.gov.uk/ssi/2012/319/regulation/20",
    )

    def formula(benunit, period, parameters):
        local_authorities = parameters(period).gov.local_authorities
        england = local_authorities.england.council_tax_reduction.pensioners
        wales = local_authorities.wales.council_tax_reduction.pensioners
        scotland = parameters.gov.local_authorities.scotland.council_tax_reduction.pensioners.applicable_amount
        dates = scottish_assessment_dates(benunit, period)
        protection = benunit(
            "council_tax_reduction_scottish_family_premium_protection", period
        )
        scottish_weekly = max_(
            scottish_values_at_dates(scotland.family_premium, dates),
            (protection == protection.possible_values.STANDARD)
            * scottish_values_at_dates(scotland.transitional_family_premium, dates),
        )
        country = benunit.household("country", period)
        weekly_premium = select(
            [
                country == Country.ENGLAND,
                country == Country.WALES,
                country == Country.SCOTLAND,
            ],
            [
                england.applicable_amount.family_premium,
                wales.applicable_amount.family_premium,
                scottish_weekly,
            ],
            default=0,
        )
        pensioner = benunit("council_tax_reduction_pensioner", period)
        # We assume the head who applies alone has no children in their family.
        has_child = ~benunit(
            "council_tax_reduction_head_applies_alone", period
        ) & benunit(
            "is_responsible_for_child_or_young_person_for_council_tax_reduction", period
        )
        return pensioner * has_child * weekly_premium * WEEKS_IN_YEAR
