import numpy as np
from policyengine_uk.model_api import *
from policyengine_uk.utils.school_travel import (
    FALSE,
    TRUE,
    UNKNOWN,
    INVALID,
    SchoolTravelEligibilityStatus,
    all_facts,
    any_route,
    attained_age,
    certified_fact,
    compulsory_school_age_fact,
    is_listed,
    measured_fact,
)


class school_travel_eligibility_status(Variable):
    value_type = Enum
    possible_values = SchoolTravelEligibilityStatus
    default_value = SchoolTravelEligibilityStatus.MISSING_FACTS
    entity = Person
    label = "School travel statutory eligibility status"
    definition_period = YEAR
    quantity_type = STOCK
    reference = "https://www.legislation.gov.uk/ukpga/1996/56/schedule/35B"
    documentation = (
        "Supported Schedule 35B eligible-child categories at an explicit 2026 "
        "assessment date. This is not a final section 508B provision decision, "
        "a transport booking, or a cash or service award."
    )

    def formula(person, period, parameters):
        year = period.this_year
        assessment = person("school_travel_assessment_date", year)
        birth = person("school_travel_verified_date_of_birth", year)
        territory = person("school_travel_assessment_territory", year)
        context = person("school_travel_assessment_context", year)
        csa = person("school_travel_compulsory_school_age", year)
        school = person("school_travel_qualifying_school", year)
        nearer = person("school_travel_nearer_school_arrangements", year)
        boarding = person("school_travel_suitable_boarding_arrangements", year)
        walking = person("school_travel_walking_distance", year)
        road = person("school_travel_road_distance", year)
        count = person("school_travel_nearer_suitable_school_count", year)
        mobility = person("school_travel_mobility_assessment", year)
        safety = person("school_travel_route_safety", year)
        financial = person("school_travel_financial_basis", year)
        belief = person("school_travel_religion_or_belief_preference", year)
        nearer_belief = person("school_travel_nearer_suitable_belief_school", year)

        # The software supports the 2026 table only. This supplies the table,
        # not an assessment date inferred from a model or fiscal period.
        p = parameters("2026-01-01").gov.dfe.school_travel
        # Core's default date and numpy's missing date both mean no date.
        marker = np.datetime64("0001-01-01", "D")
        assessment = np.where(np.isnat(assessment), marker, assessment)
        birth = np.where(np.isnat(birth), marker, birth)
        age = attained_age(assessment, birth)
        walking_limit = where(
            age < p.walking_distance_age_boundary,
            p.walking_distance_under_age_boundary,
            p.walking_distance_at_or_above_age_boundary,
        )
        common = all_facts(
            compulsory_school_age_fact(csa, assessment, birth),
            certified_fact(school, school.possible_values.YES),
        )
        no_nearer = certified_fact(nearer, nearer.possible_values.NO)
        primary_age = where(
            (age >= p.walking_distance_age_boundary)
            & (age < p.extended_rights_secondary_age),
            TRUE,
            FALSE,
        )
        secondary_age = where(age >= p.extended_rights_secondary_age, TRUE, FALSE)
        # Schedule 35B para 14(3) also counts a parent awarded the maximum
        # Working Tax Credit. It ended on 5 April 2025, so nobody has an award on
        # a 2026 date.
        financial_fact = np.select(
            [
                financial == financial.possible_values.TARGETED_FSM_512ZB4,
                financial
                == financial.possible_values.NEITHER_TARGETED_FSM_NOR_CURRENT_MAX_WTC,
                financial == financial.possible_values.MAX_WTC_ONLY,
                financial == financial.possible_values.UNKNOWN,
            ],
            [TRUE, FALSE, FALSE, UNKNOWN],
            default=INVALID,
        )
        extended_minimum = p.extended_rights_minimum_walking_distance

        def eligible_at(walking):
            """Combine the six routes for one walking distance per person."""
            beyond_walking = measured_fact(walking, walking > walking_limit)
            within_walking = measured_fact(walking, walking <= walking_limit)
            beyond_extended_minimum = measured_fact(walking, walking > extended_minimum)
            ordinary = all_facts(
                common,
                beyond_walking,
                no_nearer,
                certified_fact(boarding, boarding.possible_values.NO),
            )
            mobility_route = all_facts(
                common,
                within_walking,
                no_nearer,
                certified_fact(
                    mobility,
                    mobility.possible_values.UNABLE_EVEN_ACCOMPANIED_DUE_TO_SEN_DISABILITY_OR_MOBILITY,
                    mobility.possible_values.ABLE_ONLY_IF_ACCOMPANIED_AND_PARENT_CANNOT_REASONABLY_ACCOMPANY,
                ),
            )
            unsafe_route = all_facts(
                common,
                within_walking,
                no_nearer,
                certified_fact(
                    safety,
                    safety.possible_values.UNSAFE_EVEN_ACCOMPANIED_NO_REASONABLE_SAFE_ALTERNATIVE,
                    safety.possible_values.SAFE_ONLY_IF_ACCOMPANIED_AND_PARENT_CANNOT_REASONABLY_ACCOMPANY,
                ),
            )
            primary = all_facts(
                common, primary_age, financial_fact, beyond_extended_minimum, no_nearer
            )
            secondary = all_facts(
                common,
                secondary_age,
                financial_fact,
                beyond_extended_minimum,
                measured_fact(road, road <= p.secondary_maximum_road_distance),
                measured_fact(
                    count, count < p.secondary_nearer_school_count_limit, integral=True
                ),
            )
            religion_or_belief = all_facts(
                common,
                secondary_age,
                financial_fact,
                beyond_extended_minimum,
                measured_fact(road, road <= p.religion_or_belief_maximum_road_distance),
                certified_fact(belief, belief.possible_values.YES),
                certified_fact(nearer_belief, nearer_belief.possible_values.NO),
            )
            return any_route(
                ordinary,
                mobility_route,
                unsafe_route,
                primary,
                secondary,
                religion_or_belief,
            )

        # The routes only compare the distance with the two limits. If a child is
        # eligible at the lower limit, at the higher one and beyond both, no
        # distance changes the answer, so a missing or invalid one doesn't matter.
        higher = np.maximum(walking_limit, extended_minimum)
        eligible_at_any_distance = np.all(
            [
                eligible_at(distance) == TRUE
                for distance in (
                    np.minimum(walking_limit, extended_minimum),
                    higher,
                    higher + 1,
                )
            ],
            axis=0,
        )
        result = where(eligible_at_any_distance, TRUE, eligible_at(walking))
        assessment_missing = assessment == marker
        birth_missing = birth == marker
        unsupported_context = (
            territory == territory.possible_values.OTHER_TERRITORY
        ) | (
            is_listed(context)
            & (context != context.possible_values.UNKNOWN)
            & (context != context.possible_values.REGISTERED_SINGLE_NEW_ASSESSMENT)
        )
        unsupported_date = (year.start.year != 2026) | (
            ~assessment_missing
            & (assessment.astype("datetime64[Y]") != np.datetime64("2026", "Y"))
        )
        missing_essential = (
            assessment_missing
            | birth_missing
            | (territory == territory.possible_values.UNKNOWN)
            | (context == context.possible_values.UNKNOWN)
        )
        invalid_essential = (
            (birth > assessment) | ~is_listed(territory) | ~is_listed(context)
        )
        status = SchoolTravelEligibilityStatus
        return select(
            [
                unsupported_context,
                unsupported_date,
                missing_essential,
                invalid_essential,
                result == TRUE,
                result == FALSE,
                result == INVALID,
            ],
            [
                status.UNSUPPORTED_CONTEXT,
                status.UNSUPPORTED_DATE,
                status.MISSING_FACTS,
                status.INVALID_FACTS,
                status.ELIGIBLE_IN_SUPPORTED_COMPONENT,
                status.NOT_ELIGIBLE_IN_SUPPORTED_COMPONENT,
                status.INVALID_FACTS,
            ],
            default=status.MISSING_FACTS,
        )
