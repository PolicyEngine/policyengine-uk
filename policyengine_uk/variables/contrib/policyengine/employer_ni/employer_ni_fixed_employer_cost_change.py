from policyengine_uk.model_api import *
from policyengine_uk.utils.employer_ni import (
    cost_before_employer_ni,
    salary_sacrifice_cost_terms,
    by_secondary_rate,
    secondary_class_1,
    secondary_class_1_bands,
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

        if not person.simulation.compares_with_current_law:
            return 0

        # Compare the baseline and reformed charge first: where a reform
        # leaves employer NI alone, no pay changes, and no baseline value is
        # worked out.
        baseline_parameters = person.simulation.current_law_system.parameters(period)
        baseline_class_1 = baseline_parameters.gov.hmrc.national_insurance.class_1
        # The secondary threshold, or the UST/AUST while a zero rate applies.
        bands_b = secondary_class_1_bands(
            person, period, baseline_class_1, current_law=True, employer_cost=True
        )
        p_b = baseline_parameters.gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions

        reform_parameters = parameters(period)
        reform_class_1 = reform_parameters.gov.hmrc.national_insurance.class_1
        bands_r = secondary_class_1_bands(
            person, period, reform_class_1, employer_cost=True
        )
        p_r = reform_parameters.gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions

        # A reform affecting one employee must not send other employees'
        # pay through a floating-point round trip. Compare the marginal
        # rate at each threshold, including bands that share a threshold.
        def same_schedule(r_b, r_r):
            unchanged = np.full(bands_b[0][0].shape, p_b == p_r)
            for kink in {limit for _, limit in bands_b + bands_r}:
                baseline = sum(share for share, limit in bands_b if limit == kink)
                reform = sum(share for share, limit in bands_r if limit == kink)
                unchanged &= r_b * baseline == r_r * reform
            return unchanged

        unchanged = by_secondary_rate(
            person, period, same_schedule, baseline_class_1, reform_class_1
        )
        if unchanged.all():
            return 0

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
                "statutory_maternity_pay_received",
                "statutory_paternity_pay_received",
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

        pen_con_subtracted_r = employer_pension_contributions if p_r else 0

        # Calculate new NIC earnings keeping employer cost constant. Solve
        # c_b = x + NI_r(x - offset) for x, the cost before employer NI, where
        # NI_r is the reformed charge and the offset is exempt pension
        # contributions less the NIC-only excess. NIC earnings include
        # statutory pay and the excess, so this also holds where pay alone is
        # below a threshold but NIC earnings are above it, and where a reform
        # moves the threshold across a person's earnings.
        # Find difference in employment income: the reformed pay before this
        # change includes the reform's own salary sacrifice pay terms.
        previous_employment_income = pay_before_sacrifice + sacrifice_pay_r

        def pay_change_at(r_b, r_r):
            c_b = ni_class_1_income + secondary_class_1(
                ni_class_1_income - pen_con_subtracted_b + ni_only_earnings_b,
                bands_b,
                r_b,
            )
            new_ni_class_1_income = cost_before_employer_ni(
                c_b, bands_r, r_r, pen_con_subtracted_r - ni_only_earnings_r
            )
            new_employment_income = (
                new_ni_class_1_income - benefits - employer_pension_contributions
            )
            # Pay cannot fall below zero.
            pay_change = max_(
                new_employment_income - previous_employment_income,
                -previous_employment_income,
            )
            # Apply incidence percentage
            return pay_change * employee_incidence

        interpolated_pay_change = by_secondary_rate(
            person, period, pay_change_at, baseline_class_1, reform_class_1
        )

        # Statutory pay and pension contributions are not adjusted, so a person
        # with no employment income has no pay to change.
        return where(
            (previous_employment_income > 0) & ~unchanged, interpolated_pay_change, 0
        )
