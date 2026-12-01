from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import supplied_input


class maintenance_loan_entitled_to_benefits(Variable):
    value_type = bool
    entity = Person
    label = "Entitled to benefits for maintenance loan assessment"
    documentation = (
        "Proxy for the Student Finance England schedule for students entitled "
        "to benefits. It uses parent status, the student's income-related ESA "
        "and the working-age Housing Benefit disability premium conditions "
        "for a claimant or partner. It uses a recorded finding of limited "
        "capability for work where supplied."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/71",
        "https://www.legislation.gov.uk/uksi/2011/1986/regulation/61",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/56",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/12",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/13",
    )

    def formula(person, period, parameters):
        qualifying_disability_support = (
            add(
                person,
                period,
                [
                    "pip_dl",
                    "pip_m",
                    "dla_sc",
                    "dla_m",
                    "armed_forces_independence_payment",
                ],
            )
            > 0
        )
        has_child = person("is_parent", period)
        # Income-related ESA payable to the student, not to a partner, parent or
        # other benefit-unit member. The schedule (SI 2011/1986 reg 71(1)(h)(iii))
        # follows the special support grant test in reg 61(2)(b), which in turn
        # follows HB Regs 2006 reg 56(2)(a): a full-time student "who is a person
        # on ... an income-related employment and support allowance", that is,
        # one to whom it "is payable" (reg 2(3A)).
        receives_income_related_esa = person("is_on_income_related_esa", period)
        benunit = person.benunit
        claimant_or_partner = person("is_claimant_or_partner", period)
        # Schedule 3 paragraphs 12 and 13 tie the additional condition to
        # the member who satisfies it. That member must be below Pension
        # Credit age, and the claimant must be capable of work.
        below_pension_credit_age = ~person(
            "has_attained_state_pension_credit_qualifying_age", period
        )
        disability_payment = qualifying_disability_support | (
            person("attendance_allowance", period) > 0
        )
        qualifying_member = (
            claimant_or_partner
            & below_pension_credit_age
            & (disability_payment | person("is_blind", period))
        )
        # A disability benefit alone gives no assessment of capability for work.
        assessed_lcw = supplied_input(person, "uc_limited_capability_for_work", period)
        if assessed_lcw is None:
            assessed_lcw = np.zeros_like(claimant_or_partner)
        claimant_has_lcw = benunit.any(person("is_benunit_head", period) & assessed_lcw)
        premium_in_applicable_amount = claimant_or_partner & (
            benunit.any(qualifying_member) & ~claimant_has_lcw
        )

        return has_child | receives_income_related_esa | premium_in_applicable_amount
