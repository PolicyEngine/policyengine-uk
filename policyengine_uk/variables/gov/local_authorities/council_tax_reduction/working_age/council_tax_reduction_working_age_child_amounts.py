from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction._scottish_assessment import (
    scottish_assessment_dates,
    scottish_values_at_dates,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.working_age._applicant import (
    working_age_child,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_scotland_scheme,
)


class council_tax_reduction_working_age_child_amounts(Variable):
    value_type = float
    entity = BenUnit
    label = "Working-age council tax reduction amounts for children"
    documentation = (
        "Annual amounts in a working-age applicable amount in Scotland or "
        "Wales for the children and young persons in the family: the child "
        "premium (Scotland) or child or young person amount (Wales) for each "
        "one, the family premium, and the disabled child premium and "
        "child enhanced disability premium. There is no limit on the number "
        "of children. From the 2022 Scottish scheme, an applicant on Universal "
        "Credit gets the disability premiums for each child whose UC award "
        "includes a disabled-child addition. The higher addition gives both "
        "premiums. In the ordinary assessment, disability benefits or blindness "
        "give the disabled-child premium, and the highest-rate DLA care or "
        "enhanced-rate PIP daily living give both premiums. Scotland pays its "
        "ordinary family premium through April 2016. A separate transitional "
        "premium applies where the award history establishes entitlement."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/35",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/98",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/2",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/3",
        "https://www.legislation.gov.uk/ssi/2021/249/schedule/1/paragraph/4",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/6/paragraph/1",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/7",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.local_authorities
        scot = p.scotland.council_tax_reduction.working_age
        wales = p.wales.council_tax_reduction.working_age
        scottish_rates = (
            parameters.gov.local_authorities.scotland.council_tax_reduction.working_age
        )
        dates = scottish_assessment_dates(benunit, period)
        scotland = is_scotland_scheme(benunit.household("country", period))
        person = benunit.members
        child = working_age_child(person, period)
        disabled = person("is_disabled_for_benefits", period) | person(
            "is_blind", period
        )
        severely_disabled = person("is_severely_disabled_for_benefits", period)
        children = benunit.sum(child)
        claims_uc = (
            scotland
            & (period.start.year >= 2022)
            & benunit("council_tax_reduction_universal_credit_award", period)
        )
        has_higher_uc_addition = (
            person("uc_individual_severely_disabled_child_element", period) > 0
        )
        has_lower_uc_addition = (
            person("uc_individual_disabled_child_element", period) > 0
        )
        uses_uc_additions = benunit.project(claims_uc)
        disabled_children = benunit.sum(
            child
            & where(
                uses_uc_additions,
                has_lower_uc_addition | has_higher_uc_addition,
                disabled | severely_disabled,
            )
        )
        severely_disabled_children = benunit.sum(
            child & where(uses_uc_additions, has_higher_uc_addition, severely_disabled)
        )
        per_child = where(scotland, scot.child_premium, wales.child_amount)

        protection = benunit(
            "council_tax_reduction_scottish_family_premium_protection", period
        )
        tiers = protection.possible_values
        protected_weekly = select(
            [protection == tiers.STANDARD, protection == tiers.HIGHER_LONE_PARENT],
            [
                scottish_values_at_dates(
                    scottish_rates.transitional_family_premium, dates
                ),
                scottish_values_at_dates(
                    scottish_rates.higher_transitional_family_premium, dates
                ),
            ],
            default=0,
        )
        scottish_family_premium = max_(
            scottish_values_at_dates(scottish_rates.family_premium, dates),
            protected_weekly,
        )
        family_premium = (children > 0) * where(
            scotland, scottish_family_premium, wales.family_premium
        )
        disabled_child_premium = where(
            scotland,
            scottish_values_at_dates(scottish_rates.disabled_child_premium, dates),
            wales.disabled_child_premium,
        )
        child_enhanced_disability_premium = where(
            scotland,
            scottish_values_at_dates(
                scottish_rates.child_enhanced_disability_premium, dates
            ),
            wales.child_enhanced_disability_premium,
        )
        weekly = (
            children * per_child
            + family_premium
            + disabled_children * disabled_child_premium
            + severely_disabled_children * child_enhanced_disability_premium
        )
        return weekly * WEEKS_IN_YEAR
