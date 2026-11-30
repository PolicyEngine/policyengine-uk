from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.parameters import fiscal_year_average


class child_minimum_guarantee_addition(Variable):
    label = "Child-related addition"
    entity = BenUnit
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2002/1792/regulation/6",
        "https://www.legislation.gov.uk/uksi/2002/1792/schedule/IIA",
    )

    def formula(benunit, period, parameters):
        gc = parameters(period).gov.dwp.pension_credit.guarantee_credit
        # Apply the addition for the part of the fiscal year it is in force.
        in_effect = parameters.gov.dwp.pension_credit.guarantee_credit.child.in_effect
        year = period.start.year
        share = (
            fiscal_year_average(in_effect, year, allow_boolean=True)
            if year >= 2015
            else None
        )
        if share is None:
            share = in_effect(period.start)
        if not share:
            return benunit.empty_array()
        person = benunit.members
        is_child_or_qualifying_young_person = person(
            "is_child_or_qualifying_young_person_for_pension_credit", period
        )
        # Sch IIA para 10: the eldest child or qualifying young person, by date
        # of birth, gets the first child amount if born before 6 April 2017.
        date_of_birth = birth_day(person, period)
        child_index = (
            person.get_rank(
                person.benunit,
                date_of_birth,
                condition=is_child_or_qualifying_young_person,
            )
            + 1
        )
        first_child_born_before_cutoff = (child_index == 1) & (
            date_of_birth < gc.child.first.born_before
        )
        standard_disability_benefits = gc.child.disability.eligibility
        severe_disability_benefits = gc.child.disability.severe.eligibility
        is_disabled = add(person, period, standard_disability_benefits) > 0
        is_severely_disabled = add(person, period, severe_disability_benefits) > 0
        is_standard_disabled = is_disabled & ~is_severely_disabled
        is_not_disabled = ~is_disabled
        child_addition = where(
            first_child_born_before_cutoff,
            gc.child.first.addition,
            gc.child.addition,
        )
        per_child_amount = (
            select(
                [
                    is_child_or_qualifying_young_person & is_not_disabled,
                    is_child_or_qualifying_young_person & is_standard_disabled,
                    is_child_or_qualifying_young_person & is_severely_disabled,
                ],
                [
                    child_addition,
                    child_addition + gc.child.disability.addition,
                    child_addition + gc.child.disability.severe.addition,
                ],
            )
            * WEEKS_IN_YEAR
        )
        # Reg 6(6)(d) applies Schedule IIA "except where paragraph (11)
        # applies", which is "the case of a person who is awarded, or who is
        # treated as having an award of, a tax credit" (reg 6(11)): child tax
        # credit or working tax credit (reg 6(17)), so a working tax credit
        # award alone, which need not include anything for the child, also
        # removes the amount. Reg 6(12) and (13) treat last year's award as
        # continuing from the start of a tax year until it is renewed or
        # finalised, and reg 6(14) to (16) end the amount when an award is
        # made late. The model has no renewal, finalisation or revision
        # history, so neither is modelled; a deemed award can be entered as
        # has_tax_credit_award.
        has_tax_credit_award = benunit("has_tax_credit_award", period)
        return benunit.sum(per_child_amount) * ~has_tax_credit_award * share
