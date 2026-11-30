from policyengine_uk.model_api import *


class maintenance_loan_entitled_to_benefits(Variable):
    value_type = bool
    entity = Person
    label = "Entitled to benefits for maintenance loan assessment"
    documentation = (
        "Proxy for the Student Finance England 'students entitled to benefits' maintenance loan schedule. "
        "This uses observable parent/disability/ESA-related signals already present in the model: "
        "income-related ESA payable to the student (HB Regs 2006 reg 56(2)(a)), and, for a student "
        "who is the claimant or partner, the legacy disability premium proxy or a disability "
        "payment that meets the premium's additional condition (reg 56(2)(c)). "
        "The proxy omits the State Pension Credit age and limited capability for work conditions."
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
        # The payments that qualify for the severe premium also satisfy the
        # disability premium's additional condition in Schedule 3 paragraph 13.
        # The additional condition reads the payments directly, before any UC award.
        family_receives_disability_payment = benunit.any(
            claimant_or_partner
            & (
                qualifying_disability_support
                | (person("attendance_allowance", period) > 0)
            )
        )
        premium_in_applicable_amount = claimant_or_partner & (
            (benunit("disability_premium", period) > 0)
            | family_receives_disability_payment
        )

        return (
            has_child
            | qualifying_disability_support
            | receives_income_related_esa
            | premium_in_applicable_amount
        )
