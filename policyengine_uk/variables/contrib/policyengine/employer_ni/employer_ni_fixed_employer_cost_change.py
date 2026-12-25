from policyengine_uk.model_api import *
from policyengine_uk.utils.employer_ni import (
    CHARGE_VARIABLES,
    CLASS_1_VARIABLES,
    before_pay_response,
    current_law_reader,
    is_redefined,
    is_removed,
    salary_sacrifice_cost_terms,
    secondary_class_1_threshold,
)


class employer_ni_fixed_employer_cost_change(Variable):
    label = "employer NI reform incidence"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP

    def formula(person, period, parameters):
        employee_incidence = parameters(
            period
        ).gov.contrib.policyengine.employer_ni.employee_incidence
        if employee_incidence == 0:
            return 0

        simulation = person.simulation
        if not simulation.compares_with_current_law:
            return 0

        # Compare the baseline and reformed charges first: where a reform
        # leaves employer NI alone, no pay changes, and the only baseline
        # values worked out are Class 1A, who is liable for Class 1 and what
        # decides their threshold. Each is current law's answer at this
        # simulation's inputs.
        reformed = before_pay_response(person, period)
        current_law = current_law_reader(person, period, CHARGE_VARIABLES)
        if current_law is person:
            # No current-law copy of these people: the same values on both sides.
            current_law = reformed
        baseline_parameters = simulation.current_law_system.parameters(period)
        baseline_class_1 = baseline_parameters.gov.hmrc.national_insurance.class_1
        r_b = baseline_class_1.employer_scale.components[1].rate
        # The secondary threshold, or the UST/AUST where a zero rate applies.
        t_b = secondary_class_1_threshold(current_law, period, baseline_class_1)
        p_b = baseline_parameters.gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions

        reform_parameters = parameters(period)
        reform_class_1 = reform_parameters.gov.hmrc.national_insurance.class_1
        r_r = reform_class_1.employer_scale.components[1].rate
        if is_removed(simulation, "ni_class_1_employer", period):
            # The reform takes secondary Class 1 away. Class 1A stands.
            r_r = 0
        t_r = secondary_class_1_threshold(reformed, period, reform_class_1)
        p_r = reform_parameters.gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions

        # Each person responds to a change in their own charge, whoever else is
        # in the simulation. That is their Class 1A, which can change with the
        # value of a benefit, or their Class 1: whether their employer pays it
        # on them at all, and the schedule if so. A change in the salary
        # sacrifice cap alone gives no response here. The model assumes that
        # employers spread that cost over everyone's pay
        # (salary_sacrifice_broad_base_haircut), so a response by the people
        # who sacrifice would count it twice.
        liable_b = current_law("ni_class_1_secondary_liable", period)
        liable_r = reformed("ni_class_1_secondary_liable", period)
        schedule_changes = (r_b != r_r) | (p_b != p_r) | (t_b != t_r)
        baseline_class_1a = current_law("ni_class_1a", period)
        reform_class_1a = reformed("ni_class_1a", period)
        charge_changes = (
            (liable_b != liable_r)
            | (liable_r & schedule_changes)
            | (baseline_class_1a != reform_class_1a)
        )
        # A reform can also remove a variable that the charge is worked out
        # from, or define one anew.
        class_1_redefined = is_redefined(simulation, CLASS_1_VARIABLES, period)
        if not charge_changes.any() and not class_1_redefined:
            return 0

        # Calculate the earnings the baseline and reformed employer NI charge.
        prior_employment_income = person("employment_income_before_lsr", period)
        employment_income_behavioral_response = person(
            "employment_income_behavioral_response", period
        )
        benefits = add(
            reformed,
            period,
            [
                "statutory_sick_pay",
                "statutory_maternity_pay",
                "statutory_paternity_pay",
            ],
        )
        employer_pension_contributions = reformed(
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
        pay_before_sacrifice = (
            prior_employment_income + employment_income_behavioral_response
        )
        ni_class_1_income = (
            pay_before_sacrifice
            + sacrifice_pay_b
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

        # Take the reform's Class 1A liability, at its value before this pay
        # response, from the baseline cost. Then solve
        # K = x + r_r * max(x - k_r, 0) for x, the cost before secondary
        # Class 1 contributions, where k_r is the point at which the reformed
        # charge starts: the threshold plus exempt pension contributions, less
        # the NIC-only excess. The cost is continuous and strictly increasing
        # in x, so x = K where K is at or below k_r or the reform charges no
        # secondary Class 1 on this person, such as an earner under 16, and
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
        # change includes the reform's own salary sacrifice pay terms.
        previous_employment_income = pay_before_sacrifice + sacrifice_pay_r

        if class_1_redefined:
            # The equation above is for the rule that charges a rate on
            # earnings above a threshold. Where the reform's charge at pay
            # before this response is another amount, take that amount from the
            # baseline cost instead: nothing where the charge is gone.
            reform_employer_ni = reformed("ni_employer", period)
            earnings_before = (
                previous_employment_income + benefits + employer_pension_contributions
            )
            by_the_rule = (
                r_r * max_(earnings_before - k_r, 0) * liable_r + reform_class_1a
            )
            # Beyond float32 rounding.
            another_amount = ~np.isclose(
                reform_employer_ni, by_the_rule, rtol=1e-6, atol=0.01
            )
            new_ni_class_1_income = where(
                another_amount, c_b - reform_employer_ni, new_ni_class_1_income
            )
            charge_changes = charge_changes | another_amount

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
        # with no employment income has no pay to change.
        return where(
            charge_changes & (previous_employment_income > 0),
            interpolated_pay_change,
            0,
        )
