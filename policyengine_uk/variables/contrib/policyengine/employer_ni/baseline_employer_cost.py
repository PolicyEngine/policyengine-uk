from policyengine_uk.model_api import *
from policyengine_uk.utils.employer_ni import (
    CHARGE_VARIABLES,
    current_law_reader,
    salary_sacrifice_cost_terms,
    secondary_class_1_threshold,
)


class baseline_employer_cost(Variable):
    label = "baseline employer cost"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(person, period, parameters):
        if not person.simulation.compares_with_current_law:
            return 0
        prior_employment_income = person("employment_income_before_lsr", period)
        employment_income_behavioral_response = person(
            "employment_income_behavioral_response", period
        )
        benefits = add(
            person,
            period,
            [
                "statutory_sick_pay",
                "statutory_maternity_pay",
                "statutory_paternity_pay",
            ],
        )
        employer_pension_contributions = person(
            "employer_pension_contributions", period
        )
        # The baseline's salary sacrifice terms: returned pay and the
        # broad-base haircut are pay; the excess over the cap is NIC earnings
        # only.
        sacrifice_pay, ni_only_earnings = salary_sacrifice_cost_terms(
            person, period, current_law=True
        )
        ni_class_1_income = (
            prior_employment_income
            + employment_income_behavioral_response
            + sacrifice_pay
            + benefits
            + employer_pension_contributions
        )

        # Calculate baseline employer cost
        baseline_parameters = person.simulation.current_law_system.parameters(period)
        baseline_class_1 = baseline_parameters.gov.hmrc.national_insurance.class_1
        r_b = baseline_class_1.employer_scale.components[1].rate
        # What decides the person's charge is read under current law, at this
        # simulation's inputs.
        current_law = current_law_reader(person, period, CHARGE_VARIABLES)
        # The secondary threshold, or the UST/AUST where a zero rate applies.
        t_b = secondary_class_1_threshold(current_law, period, baseline_class_1)
        p_b = baseline_parameters.gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions
        pen_con_subtracted_b = employer_pension_contributions
        if p_b:
            pen_con_subtracted_b = employer_pension_contributions
        else:
            pen_con_subtracted_b = 0

        # An employer pays no secondary Class 1 on an earner under 16. A reform
        # can change who is liable, so the baseline takes current law's answer.
        baseline_employer_ni = (
            r_b
            * max_(0, ni_class_1_income - pen_con_subtracted_b + ni_only_earnings - t_b)
            * current_law("ni_class_1_secondary_liable", period)
        )
        return (
            ni_class_1_income
            + baseline_employer_ni
            + current_law("ni_class_1a", period)
        )
