from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.bereavement_support_payment.bsp_calculated_initial_payment import (
    bsp_initial_payment_in_award,
)
from policyengine_uk.utils.single_precision import exact_amount


def add_exact(entity, period, variables):
    """Add variables in 64 bits, from the amounts the stored numbers stand for."""
    return sum(exact_amount(add(entity, period, [name])) for name in variables)


class wales_childcare_offer_parent_condition(Variable):
    value_type = bool
    entity = Person
    label = "meets the parent conditions for the Childcare Offer for Wales"
    documentation = (
        "Whether this parent or partner meets the Childcare Offer for Wales "
        "parent conditions (guidance paras 57 to 71 and 87). Each must have "
        "gross income of no more than £100,000 a year, and either earn on "
        "average at least 16 hours a week at their minimum wage or be "
        "enrolled in further or higher education. A parent with a caring or "
        "incapacity benefit in the exception list meets the conditions when "
        "the other parent works or studies; a lone parent cannot qualify "
        "that way. Statutory leave and the newly self-employed exemption are "
        "not modelled."
    )
    definition_period = YEAR
    defined_for = "is_claimant_or_partner"
    reference = "https://www.gov.wales/sites/default/files/publications/2026-04/childcare-offer-for-wales-guidance-for-local-authorities-april-2026-english_0.pdf"

    def formula(person, period, parameters):
        p = parameters(period).gov.welsh_government.childcare_offer

        # Paras 57 and 69: gross income of no more than £100,000, counting
        # all income, from work or investments, including statutory pay and
        # maintenance (July 2020 income guidance, questions 8 and 9).
        # Benefits paid to the benefit unit count too, shared equally between
        # the claimant and any partner (a lone parent counts all of it).
        claimant_or_partner = person("is_claimant_or_partner", period)
        # Add the exact pence that the stored 32-bit amounts stand for: added
        # as stored, £100,000.00 can come out a fraction of a penny higher.
        benunit_income = add_exact(
            person.benunit, period, p.income.benunit_gross_income_sources
        )
        parents = person.benunit.sum(claimant_or_partner)
        benunit_share = where(claimant_or_partner, benunit_income / max_(parents, 1), 0)
        gross_income = (
            add_exact(person, period, p.income.gross_income_sources) + benunit_share
        )
        # The model reads the limit as a test of recurring income, so it
        # leaves out the first month's Bereavement Support Payment, a lump
        # sum, where the calculated award identifies it.
        if "bsp" in p.income.gross_income_sources:
            gross_income = gross_income - bsp_initial_payment_in_award(person, period)
        # Some sources, such as statutory pay, are themselves 32-bit sums and can
        # be a step off the penny. Allow for that, but not for half a penny.
        within_income_limit = gross_income <= p.income.limit + 0.004

        # Paras 62 to 64: employed or self-employed and earning on average at
        # least 16 hours a week at the relevant minimum wage.
        # Pay and profit that add up to the minimum can come out a fraction of a
        # penny below it, so add their exact pence over the year. From £131,072
        # a stored amount can stand for two different pennies, so adding the
        # pence of one would bring out its error: compare those as stored.
        minimum_wage = person("minimum_wage", period)
        hours = p.income.minimum_weekly_hours
        sources = p.income.countable_sources
        as_stored = add(person, period, sources) / WEEKS_IN_YEAR >= minimum_wage * hours
        minimum_earnings = exact_amount(minimum_wage) * hours * WEEKS_IN_YEAR
        # The allowance covers only the rounding of a 64-bit sum.
        to_the_penny = (
            add_exact(person, period, sources) >= minimum_earnings - 0.000_001
        )
        one_penny_fits = np.all(
            [np.abs(person(name, period)) < 131_072 for name in sources], axis=0
        )
        working = person("in_work", period) & where(
            one_penny_fits, to_the_penny, as_stored
        )

        # Para 71: enrolled on a further or higher education course.
        education = person("current_education", period)
        studying = np.isin(
            education.decode_to_str(), np.array(list(p.education_stages))
        )

        works_or_studies = (
            claimant_or_partner & (working | studying) & within_income_limit
        )

        # Para 87: a parent with a caring or incapacity benefit, whose
        # partner works or studies. A benefit-unit-level benefit in the list
        # (income-related ESA) counts for both members of a couple, as in
        # England.
        criteria = list(p.exception_criteria)
        person_criteria = [
            variable
            for variable in criteria
            if person.entity.get_variable(variable).entity.is_person
        ]
        group_criteria = [
            variable
            for variable in criteria
            if not person.entity.get_variable(variable).entity.is_person
        ]
        has_person_benefit = (
            add(person, period, person_criteria) > 0 if person_criteria else False
        )
        has_group_benefit = (
            add(person.benunit, period, group_criteria) > 0 if group_criteria else False
        )
        has_exception_benefit = has_person_benefit | has_group_benefit
        partner_works_or_studies = (
            person.benunit.sum(works_or_studies) - works_or_studies
        ) > 0
        exempt_through_partner = (
            claimant_or_partner
            & has_exception_benefit
            & partner_works_or_studies
            & within_income_limit
        )

        return works_or_studies | exempt_through_partner
