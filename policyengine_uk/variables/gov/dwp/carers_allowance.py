from policyengine_uk.model_api import *
from policyengine_uk.utils.overlapping_benefits import (
    assessed_jsa_overlap,
    award_after_overlap,
    carer_award_duration,
    carer_maternity_overlap,
    award_share,
    in_northern_ireland,
    war_widows_pension_in,
)
from policyengine_uk.utils.benefit_unit import HALF_PENNY
from policyengine_uk.utils.supplied_inputs import supplied_input, supplied_rows
from policyengine_uk.utils.carers_allowance_taper import (
    carers_allowance_annual_award,
    carers_allowance_shares_of_year,
    calculated_by_model,
    carers_allowance_weekly_by_part_of_year,
    carries_parts_of_year,
)
from policyengine_uk.variables.gov.dwp.carers_allowance_pre_couple_limit import (
    carers_allowance_pre_couple_limit,
)
from policyengine_uk.variables.gov.dwp.carers_allowance_pre_overlap import (
    carers_allowance_pre_overlap,
)


class carers_allowance(Variable):
    value_type = float
    entity = Person
    label = "Carer's Allowance"
    documentation = (
        "Carer's Allowance payable after the overlapping-benefit adjustment: "
        "any other personal benefit that overlaps with it, such as State "
        "Pension, reduces the allowance, and the model pays only the balance. "
        "The model compares annual amounts, which gives the weekly rule's "
        "result when the overlapping benefit pays a constant rate all year. "
        "Where the overlapping benefit exceeds the carer rate in some weeks "
        "and falls short of it or stops in others, for example when it starts "
        "partway through the year, the annual comparison pays less than the "
        "weekly rule would. From 2025 the model places assessed GB "
        "contribution-based JSA in whole weeks only where the entries "
        "allow it. Otherwise it retains the previous comparison. Enter "
        "maternity_allowance_weeks to limit Maternity Allowance to its "
        "paid weeks. The model assumes maternity and care end together "
        "and places JSA outside maternity weeks. Beside a war widow's pension "
        "for part of the year it retains the previous comparison, if the "
        "care lasted all year. "
        "War_widows_pension_weeks gives "
        "the pension duration. A full-year pension comes off for the award "
        "weeks only. Before the taper, whole multiples of the weekly rate "
        "give the award weeks. With entered part-year Maternity Allowance, "
        "the pension also ends with the award. Otherwise two partial periods "
        "overlap only to the extent forced by the 52-week year, and the "
        "pension is left out where another overlapping benefit comes off too. An unknown "
        "award duration leaves the pension out. The pension does not "
        "come off in Northern Ireland, whose own rule is still to be read. In the "
        "year the Budget 2026 earnings taper starts, overlapping benefits "
        "come off only for the share of the year the allowance pays for. A "
        "carers_allowance_pre_overlap or carers_allowance_pre_couple_limit "
        "that an input supplies, or that a reform neutralizes, calculates "
        "with a formula of its own or otherwise changes, carries no dates, so "
        "other benefits come off in full. The payment "
        "reads the stage before the couple restriction only where the model "
        "calculates the award before overlap. Less than half a penny for the "
        "year is nil. During the Scottish transfer in 2023-24 and 2024-25, "
        "entered Carer Support Payment replaces the same amount of calculated "
        "Carer's Allowance. If either earlier entitlement amount is entered, "
        "assume separate spells up to 52 weeks at the common weekly rate "
        "and deduct only the excess."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/70",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/4",
        "https://www.legislation.gov.uk/uksi/1979/597/regulation/12",
        "https://www.legislation.gov.uk/ssi/2023/302/regulation/12",
        "https://www.legislation.gov.uk/ssi/2023/302/schedule/1",
    )

    def formula(person, period, parameters):
        pre_overlap = person("carers_allowance_pre_overlap", period)
        # A negative input never raises the payment.
        overlapping = max_(person("carers_allowance_overlapping_benefits", period), 0)
        parts = carers_allowance_weekly_by_part_of_year(person, period, parameters)
        ca = parameters(period).gov.dwp.carers_allowance
        award_year = award_share(pre_overlap, ca.rate)
        if ca.earnings_taper.applies:
            # A reduced rate can also represent a full year. Use the model's
            # duration for tapered awards, never infer it from the full rate.
            award_year = where(award_year == 1, 1, 0)
            if (
                len(parts) == 1
                and calculated_by_model(person, period, carers_allowance_pre_overlap)
                and calculated_by_model(
                    person, period, carers_allowance_pre_couple_limit
                )
            ):
                award_year = 1
        if len(parts) == 1 or not calculated_by_model(
            person, period, carers_allowance_pre_overlap
        ):
            # A pre-overlap award that an input supplies or a reform
            # calculates carries no dates, so the payment doesn't read the
            # stage before it.
            share_paid = 1
        else:
            # The overlap rule works week by week, so in the year the
            # earnings taper starts, the overlapping benefits come off only
            # for the share of the year the person keeps the award in, where
            # both stages before the payment carry the parts of the year.
            candidate = person("carers_allowance_pre_couple_limit", period)
            candidate_share, kept_share = carers_allowance_shares_of_year(
                person, period, parts
            )
            kept = kept_share / where(candidate_share > 0, candidate_share, 1)
            by_parts = carries_parts_of_year(
                person,
                period,
                carers_allowance_pre_couple_limit,
                candidate,
                carers_allowance_annual_award(parts),
            ) & carries_parts_of_year(
                person,
                period,
                carers_allowance_pre_overlap,
                pre_overlap,
                candidate * kept,
            )
            share_paid = where(by_parts, kept_share, 1)
            award_year = where(by_parts, kept_share, award_year)
        benefits = ca.overlapping_benefits
        pension, share = war_widows_pension_in(person, period, overlapping, benefits)
        # It is not in the overlapping total there.
        pension = where(in_northern_ireland(person, period), 0, pension)
        paid, _ = award_after_overlap(
            pre_overlap, overlapping, pension, share, award_year, share_paid
        )
        if "maternity_allowance" in benefits:
            paid = carer_maternity_overlap(
                person,
                period,
                pre_overlap,
                overlapping,
                pension,
                share,
                carer_award_duration(
                    pre_overlap, ca.rate, award_year, ca.earnings_taper.applies
                ),
                share_paid,
                paid,
            )
        assessed = assessed_jsa_overlap(
            person,
            period,
            parameters,
            benefits,
            pre_overlap,
            overlapping,
            pension,
            share,
            award_year,
            share_paid=share_paid,
        )
        if assessed is not None:
            active, amount, _ = assessed
            paid = where(active, amount, paid)
        if period.start.year in (2023, 2024):
            support = supplied_input(person, "carer_support_payment", period)
            if support is not None:
                country = person.household("country", period)
                moved = (country == country.possible_values.SCOTLAND) & (support > 0)
                deduction = support
                if (moved & (paid > 0)).any():
                    entered = supplied_rows(
                        person, "carers_allowance_pre_overlap", period
                    ) | supplied_rows(
                        person, "carers_allowance_pre_couple_limit", period
                    )
                    # Both schemes pay the same weekly rate. Only the excess
                    # over 52 weeks must cover the same period (reg 12).
                    excess = max_(pre_overlap + support - WEEKS_IN_YEAR * ca.rate, 0)
                    deduction = where(entered, excess, support)
                paid = where(moved, max_(paid - deduction, 0), paid)
        # Where an overlapping benefit equals the award, float32 leaves about a
        # thousandth of a pound, which is not a payment; a penny is.
        return where(paid < HALF_PENNY, 0, paid)
