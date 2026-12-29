from policyengine_uk.model_api import *
from policyengine_uk.utils.employee_ni import contracted_out_primary
from policyengine_uk.utils.supplied_inputs import is_supplied_input


class ni_class_4_maximum(Variable):
    label = "NI Class 4 maximum liability"
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2001/1004/regulation/100"

    def formula(person, period, parameters):
        ni = parameters(period).gov.hmrc.national_insurance
        upl = ni.class_4.contribution_scale.components[2].threshold
        lpl = ni.class_4.contribution_scale.components[1].threshold
        # Regulation 100(3) defines its own limits as the lesser and greater
        # monetary sums. Section 15 still charges the bands as written.
        crossed = upl < lpl
        lpl, upl = sorted((lpl, upl))
        step_1 = upl - lpl
        # Regulation 100 writes its percentages out, but in every year from
        # 2015-16 they match the Class 4 rates: 9% and 2% (Steps Two, Five,
        # Eight and Nine) to 2021-22 and in 2023-24; 9.73% and 2.73% for
        # 2022-23 (Health and Social Care Levy (Repeal) Act 2022 Sch para
        # 6(2)); from 2024-25, 6% and 100/6 in Steps Two and Five (National
        # Insurance Contributions (Reduction in Rates) Act 2024 s 2(3)) with
        # Steps Eight and Nine still at 2%. So the steps read the rate
        # parameters.
        main_rate = ni.class_4.contribution_scale.components[1].rate
        add_rate = ni.class_4.contribution_scale.components[2].rate
        step_2 = step_1 * main_rate
        # Class 2 contributions drop out of regulation 100 from 6 April 2024.
        includes_class_2 = ni.class_4.annual_maximum.includes_class_2
        class_2_weeks_addition = 53 * ni.class_2.flat_rate * includes_class_2
        step_3 = step_2 + class_2_weeks_addition
        class_2_contributions = person("ni_class_2", period) * includes_class_2
        # Step Four takes off contributions paid. The component leaves out the
        # age test that ni_class_1_employee applies on each month's payday, so
        # count only the months it is payable. With no such month and no
        # Class 2 the maximum is not applied (ni_class_4), and this variable
        # keeps the component.
        months = period.get_subperiods(MONTH)
        liable = [person("ni_class_1_primary_liable", month) for month in months]
        neither_payable = ~np.logical_or.reduce(liable) & (
            person("ni_class_2", period) == 0
        )
        # Add the months in float64 and round once, as core adds up a year.
        primary_class_1_contributions = sum(
            person("ni_class_1_employee_primary", month).astype(np.float64)
            * (payable | neither_payable)
            for payable, month in zip(liable, months)
        ).astype(np.float32)
        if period.start.year == 2015:
            # Reconstruct the unreduced main charge when the rebate hid
            # liability or the entered payment may already include the rebate.
            entered = any(
                is_supplied_input(
                    person,
                    "ni_class_1_employee_primary",
                    month,
                    person("ni_class_1_employee_primary", month),
                )
                for month in months
            )
            hidden = (person("ni_class_1_employee", period) == 0) & (
                class_2_contributions == 0
            )
            unreduced = contracted_out_primary(
                person, period, ni.class_1, np.sum(liable, axis=0)
            )
            primary_class_1_contributions = where(
                (unreduced > 0) & (hidden | entered),
                unreduced,
                primary_class_1_contributions,
            ).astype(np.float32)
        step_4_raw = step_3 - class_2_contributions - primary_class_1_contributions
        step_4 = max_(step_4_raw, 0)
        # Case 1: Step Four exceeds primary Class 1 + Class 2 + main-rate
        # Class 4. Main-rate Class 4 is Step Two less the main rate on the
        # unused part of the main band, so this is equivalent to
        #   main rate x unused band + 53 weekly Class 2 rates
        #     > 2 x (primary Class 1 + Class 2).
        # Comparing the totals directly left the case to float32 rounding
        # when they were equal (profits above the UPL, no Class 1 or 2), and
        # a wrong Case 1 dropped the additional-rate band (#1878). The unused
        # band is exactly zero at or above the UPL, so that equality is now
        # decided exactly.
        profits = person("ni_class_4_profits", period)
        # When crossed, section 15 charges no main-rate Class 4 at all.
        unused_main_band = (
            step_1 if crossed else clip(upl - profits.astype(np.float64), 0, step_1)
        )
        case_1 = (step_4_raw >= 0) & (
            main_rate * unused_main_band + class_2_weeks_addition
            > 2
            * (
                class_2_contributions.astype(np.float64)
                + primary_class_1_contributions.astype(np.float64)
            )
        )
        # Step Five converts Step Four back to profits at the main rate. With a
        # zero main rate (a reform abolishing it) there is no main-rate
        # liability to limit, so the headroom is unlimited instead of 0 / 0.
        step_5 = np.divide(
            step_4,
            main_rate,
            out=np.full_like(step_4, np.inf),
            where=main_rate > 0,
        )
        step_6 = min_(upl, profits) - lpl
        step_7 = max_(0, step_6 - step_5)
        step_8 = step_7 * add_rate
        step_9 = max_(0, profits - upl) * add_rate

        return where(case_1, step_4, step_4 + step_8 + step_9)
