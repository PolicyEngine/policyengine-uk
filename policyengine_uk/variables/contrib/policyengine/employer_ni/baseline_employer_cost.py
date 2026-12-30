from policyengine_uk.model_api import *
from policyengine_uk.utils.employer_ni import (
    salary_sacrifice_cost_terms,
    by_secondary_rate,
    secondary_class_1,
    secondary_class_1_bands,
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
                "statutory_maternity_pay_received",
                "statutory_paternity_pay_received",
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
        # The secondary threshold, or the UST/AUST while a zero rate applies.
        bands_b = secondary_class_1_bands(
            person, period, baseline_class_1, current_law=True, employer_cost=True
        )
        p_b = baseline_parameters.gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions
        pen_con_subtracted_b = employer_pension_contributions
        if p_b:
            pen_con_subtracted_b = employer_pension_contributions
        else:
            pen_con_subtracted_b = 0

        earnings = ni_class_1_income - pen_con_subtracted_b + ni_only_earnings
        return by_secondary_rate(
            person,
            period,
            lambda rate: ni_class_1_income + secondary_class_1(earnings, bands_b, rate),
            baseline_class_1,
        )
