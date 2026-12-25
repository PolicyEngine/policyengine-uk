from policyengine_uk.model_api import *
from policyengine_uk.utils.employer_ni import (
    baseline_employer_ni_change,
    baseline_ni_response,
    salary_sacrifice_cost_terms,
    secondary_class_1_threshold,
)


class employer_ni_fixed_employer_cost_change(Variable):
    label = "employer NI reform incidence"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    current_law_read = True
    documentation = (
        "The change in pay from employer NI reform. It starts from the "
        "baseline simulation's own change, which is nil unless the baseline is "
        "itself a reform that changed employer NI or was given other benefits in "
        "kind after it was built, and takes no more than this simulation's pay."
    )

    def formula(person, period, parameters):
        if not person.simulation.compares_with_current_law:
            return 0

        # Pay in the baseline already includes this, so it stays in pay
        # whatever this simulation's own reform does, as far as there is pay
        # for it to change. Read pay only where there is such a change.
        baseline_change = baseline_employer_ni_change(person, period)
        kept_change = 0
        if baseline_change.any():
            kept_change = baseline_ni_response(
                baseline_change,
                add(
                    person,
                    period,
                    [
                        "employment_income_before_lsr",
                        "employment_income_behavioral_response",
                        "salary_sacrifice_returned_to_income",
                        "salary_sacrifice_broad_base_haircut",
                    ],
                ),
            )

        employee_incidence = parameters(
            period
        ).gov.contrib.policyengine.employer_ni.employee_incidence
        if employee_incidence == 0:
            return kept_change

        # Compare the baseline and reformed charges first: where a reform
        # leaves employer NI alone, pay stays where the baseline has it, and
        # the only other baseline values worked out are Class 1A and who is
        # liable for Class 1.
        baseline_parameters = person.simulation.current_law_system.parameters(period)
        baseline_class_1 = baseline_parameters.gov.hmrc.national_insurance.class_1
        r_b = baseline_class_1.employer_scale.components[1].rate
        # The secondary threshold, or the UST/AUST where a zero rate applies.
        t_b = secondary_class_1_threshold(person, period, baseline_class_1)
        p_b = baseline_parameters.gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions

        reform_parameters = parameters(period)
        reform_class_1 = reform_parameters.gov.hmrc.national_insurance.class_1
        r_r = reform_class_1.employer_scale.components[1].rate
        t_r = secondary_class_1_threshold(person, period, reform_class_1)
        p_r = reform_parameters.gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions

        # Each person responds to a change in their own charge, whoever else is
        # in the simulation. That is their Class 1A, which can change with the
        # value of a benefit, or their Class 1: whether their employer pays it
        # on them at all, and the schedule if so. A change in the salary
        # sacrifice cap alone gives no response here. The model assumes that
        # employers spread that cost over everyone's pay
        # (salary_sacrifice_broad_base_haircut), so a response by the people
        # who sacrifice would count it twice.
        liable_b = person.current_law("ni_class_1_secondary_liable", period)
        liable_r = person("ni_class_1_secondary_liable", period)
        schedule_changes = (r_b != r_r) | (p_b != p_r) | (t_b != t_r)
        baseline_class_1a = person.current_law("ni_class_1a", period)
        reform_class_1a = person("ni_class_1a", period)
        charge_changes = (
            (liable_b != liable_r)
            | (liable_r & schedule_changes)
            | (baseline_class_1a != reform_class_1a)
        )
        if not charge_changes.any():
            return kept_change

        # Calculate the earnings the baseline and reformed employer NI charge.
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
        # Each schedule's salary sacrifice terms: returned pay and the
        # broad-base haircut are pay; the excess over the cap is NIC earnings
        # only, so it bears employer NI but is neither pay nor pension.
        sacrifice_pay_b, ni_only_earnings_b = salary_sacrifice_cost_terms(
            person, period, current_law=True
        )
        sacrifice_pay_r, ni_only_earnings_r = salary_sacrifice_cost_terms(
            person, period
        )
        pay_before_ni_responses = (
            prior_employment_income + employment_income_behavioral_response
        )
        # The baseline's pay is worked out with its own salary sacrifice terms.
        baseline_pay = pay_before_ni_responses + sacrifice_pay_b
        ni_class_1_income = (
            baseline_pay
            + baseline_ni_response(baseline_change, baseline_pay)
            + benefits
            + employer_pension_contributions
        )

        # Calculate baseline employer cost
        pen_con_subtracted_b = employer_pension_contributions if p_b else 0

        baseline_employer_ni = (
            r_b
            * max_(
                ni_class_1_income - pen_con_subtracted_b + ni_only_earnings_b - t_b, 0
            )
            * liable_b
        )
        c_b = ni_class_1_income + baseline_employer_ni + baseline_class_1a

        pen_con_subtracted_r = employer_pension_contributions if p_r else 0

        # Class 1A does not depend on pay. Take the reform's liability from the
        # baseline cost, then solve K = x + r_r * max(x - k_r, 0) for x, the
        # cost before secondary Class 1 contributions,
        # where k_r is the point at which the reformed charge starts: the
        # threshold plus exempt pension contributions, less the NIC-only
        # excess. The cost is continuous and strictly increasing in x, so
        # x = K where K is at or below k_r or the reform charges no secondary
        # Class 1 on this person, such as an earner under 16, and
        # otherwise the linear solution above it. NIC earnings include
        # statutory pay and the excess, so this also holds where pay alone is
        # below a threshold but NIC earnings are above it, and where a reform
        # moves the threshold across a person's earnings.
        class_1_cost_target = c_b - reform_class_1a
        k_r = pen_con_subtracted_r + t_r - ni_only_earnings_r
        new_ni_class_1_income = where(
            ~liable_r | (class_1_cost_target <= k_r),
            class_1_cost_target,
            (class_1_cost_target + r_r * k_r) / (1 + r_r),
        )

        # Find difference in employment income: the reformed pay before this
        # change includes the baseline's own change and the reform's own salary
        # sacrifice pay terms.
        pay_before_changes = pay_before_ni_responses + sacrifice_pay_r
        previous_employment_income = pay_before_changes + kept_change
        new_employment_income = (
            new_ni_class_1_income - benefits - employer_pension_contributions
        )

        # Pay cannot fall below zero.
        pay_change = max_(
            new_employment_income - previous_employment_income,
            -previous_employment_income,
        )

        # Apply incidence percentage
        interpolated_pay_change = pay_change * employee_incidence

        # Statutory pay and pension contributions are not adjusted, so a person
        # with no employment income has no pay to change. Someone whose pay the
        # baseline's own response cut to nil still has a job, so theirs can.
        return kept_change + where(
            charge_changes & (pay_before_changes > 0),
            interpolated_pay_change,
            0,
        )
