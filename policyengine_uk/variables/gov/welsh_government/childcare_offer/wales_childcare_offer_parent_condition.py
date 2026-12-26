from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.bereavement_support_payment.bsp_calculated_initial_payment import (
    bsp_initial_payment_in_award,
)
from policyengine_uk.utils.single_precision import (
    exact_amount,
    exact_pence,
    whole_pence,
)


def add_exact(entity, period, variables):
    """Add variables in 64 bits, from the amounts the stored numbers stand for."""
    return sum(exact_amount(add(entity, period, [name])) for name in variables)


def gross_pence(entity, period, sources, calculated_sources):
    """Sum in pence and flag inputs too large to recover to the penny."""
    amounts = [entity(name, period) for name in sources]
    large = np.any([np.abs(amount) >= 131_072 for amount in amounts], axis=0)

    def pence(name, amount):
        # A calculated sum can be a few float32 steps off a whole penny.
        # Preserve fractions when the total itself was supplied.
        if period not in entity.get_holder(name).get_input_periods(
            entity.simulation.branch_name
        ):
            return exact_pence(amount, whole_pence(amount))
        return exact_pence(amount)

    return sum(pence(name, amount) for name, amount in zip(sources, amounts)), large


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
        personal = p.income.gross_income_sources
        shared = p.income.benunit_gross_income_sources
        parents = person.benunit.sum(claimant_or_partner)

        # Expand calculated statutory pay before its 32-bit sum loses precision.
        # A supplied total takes precedence over the components.
        sources = list(personal)
        pay = "employment_benefits"
        parts = person.entity.get_variable(pay)
        if (
            pay in sources
            and parts.adds
            and not parts.is_neutralized
            and period
            not in person.get_holder(pay).get_input_periods(
                person.simulation.branch_name
            )
        ):
            sources.remove(pay)
            sources.extend(parts.adds)
        calculated = (
            "social_security_income",
            "pension_contributions_via_salary_sacrifice_from_pay",
        )
        income, large = gross_pence(person, period, sources, calculated)
        benefits, large_benefit = gross_pence(person.benunit, period, shared, shared)

        def gross(amount, benefits, scale):
            share = where(claimant_or_partner, benefits / max_(parents, 1), 0)
            # Exclude the first month of BSP, a non-recurring lump sum.
            initial = (
                bsp_initial_payment_in_award(person, period) if "bsp" in personal else 0
            )
            return amount + share - initial * scale

        within_income_limit = gross(income, benefits, 100) <= p.income.limit * 100
        if np.any(large | large_benefit):
            stored = gross(
                add(person, period, personal), add(person.benunit, period, shared), 1
            )
            within_income_limit = where(
                large | large_benefit, stored <= p.income.limit, within_income_limit
            )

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
