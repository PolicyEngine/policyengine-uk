from policyengine_uk.model_api import *
from policyengine_uk.utils.uc_work_related_requirements import claimants


class uc_meets_earnings_threshold(Variable):
    value_type = bool
    entity = Person
    label = (
        "Subject to no Universal Credit work-related requirements because of earnings"
    )
    documentation = (
        "Whether earnings put the claimant in the group subject to no "
        "work-related requirements: their own monthly earnings reach their "
        "individual threshold; the couple's combined earnings reach the sum "
        "of the two thresholds (the partner of a claimant who must claim as "
        "a single person adds the pay for 35 hours at the national living "
        "wage); they are an apprentice whose earnings reach the pay for 30 "
        "hours, or their expected hours if fewer, at the apprentice rate; or "
        "the minimum income floor treats them as having earned income. DWP "
        "calls the individual and couple amounts the conditionality earnings "
        "thresholds. False for a claimant who has no requirements for another "
        "reason, such as caring: the regulations set them no threshold."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 90",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/90",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 6(1A)(a)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/6",
        ),
        dict(
            title="Universal Credit Regulations (Northern Ireland) 2016 reg. 89",
            href="https://www.legislation.gov.uk/nisr/2016/216/regulation/89",
        ),
    ]

    def formula(person, period, parameters):
        p = parameters(period)
        work = p.gov.dwp.universal_credit.work_requirements

        def threshold_over_year(annual):
            # Twelve times the monthly amount. Reg. 6(1A)(a) disregards
            # fractions of a pound in that amount. The tenth of a penny keeps
            # a whole number of pounds, stored a little low as a 32-bit
            # number, from losing a pound.
            return np.floor(annual / MONTHS_IN_YEAR + 0.001) * MONTHS_IN_YEAR

        member = person("is_uc_assessed_claimant", period)
        earnings = person("uc_gross_earned_income", period)
        # Reg. 90(2), and reg. 90(3)(b)(ii) for a partner who cannot be a
        # joint claimant.
        threshold = threshold_over_year(person("uc_minimum_income_floor_gross", period))
        individual = earnings >= threshold
        # Reg. 90(3): "the couple's combined monthly earnings" against the sum
        # of the two amounts. For a single claimant this is reg. 90(1).
        couple = person.benunit.sum(earnings * member) >= person.benunit.sum(
            threshold * member
        )
        # Reg. 90(4): apprentices.
        apprentice_hours = min_(
            work.apprentice_threshold_hours, person("uc_expected_hours", period)
        )
        apprentice = person("is_apprentice", period) & (
            earnings
            >= threshold_over_year(
                p.gov.hmrc.minimum_wage.apprentice * apprentice_hours * WEEKS_IN_YEAR
            )
        )
        # Reg. 90(5): "treated as having earned income in accordance with
        # regulation 62". The floor changes earned income only for a claimant
        # it applies to, and always raises it.
        treated_as_earning = person("uc_individual_earned_income", period) > person(
            "uc_individual_earned_income_before_mif", period
        )
        # Reg. 90(2) sets a threshold only for a claimant "who would otherwise
        # fall within" sections 20 to 22.
        group = person("uc_work_related_group_apart_from_earnings", period)
        otherwise_has_requirements = group != group.possible_values.NO_REQUIREMENTS
        return (
            claimants(person, period)
            & otherwise_has_requirements
            & (individual | couple | apprentice | treated_as_earning)
        )
