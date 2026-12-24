from policyengine_uk.model_api import *
from policyengine_uk.utils.dates import (
    birth_instant,
    grid_month,
    yyyymmdd_to_grid_months,
)
from policyengine_uk.utils.supplied_inputs import latest_supplied_input_period
from policyengine_uk.variables.gov.dhsc.healthy_start._qualifying_benefits import (
    child_on_older_benefits,
)
from policyengine_uk.variables.household.demographic.country import Country


class healthy_start_vouchers(Variable):
    label = "Healthy Start"
    documentation = (
        "Annual Healthy Start credit for milk, formula, fruit, vegetables and "
        "pulses in England, Wales and Northern Ireland. A supplied amount, "
        "such as the survey's reported vouchers, is used as it is, and a year "
        "with no amount keeps the latest earlier one. As for any input, an "
        "amount supplied for one person means none for people left out. "
        "Without a supplied amount the model pays the weekly rates for "
        "children under four, doubled in the first year, and for the "
        "pregnancy weeks entered, prorated by the child's birth date. It "
        "treats annual circumstances, including a pregnant person's age, as "
        "representative throughout the year. In law the doubling is a second "
        "weekly amount for the child's mother. The model does not know who the "
        "mother is, so it pays the second amount for every eligible child in "
        "the first year, as the NHS's published amounts do. Where the benefit "
        "unit has a parent (is_parent) under 16, it pays the second amount "
        "only from that parent's 16th birthday. "
        "Scotland has Best Start Foods instead. The discretionary extension "
        "for families without access to public funds is not modelled, as the "
        "model does not hold immigration status."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2005/3262/contents",
        "https://www.legislation.gov.uk/nisr/2006/478/contents",
    )

    def formula(person, period, parameters):
        # Datasets give the reported amount for each year they cover, and
        # later years keep the latest one.
        latest = latest_supplied_input_period(person, "healthy_start_vouchers", period)
        if latest is not None:
            return person("healthy_start_vouchers", latest)
        p = parameters(period).gov.dhsc.healthy_start
        if p.basic_rate == 0:
            return 0
        country = person.household("country", period)
        in_scheme_area = (
            (country == Country.ENGLAND)
            | (country == Country.WALES)
            | (country == Country.NORTHERN_IRELAND)
        )
        age = person("age", period)
        birth = birth_instant(person, period)
        due_date = person("healthy_start_estimated_delivery_date", period)
        due = yyyymmdd_to_grid_months(where(due_date > 0, due_date, 19700106))
        start = grid_month(period.start.year, 4)
        end = start + MONTHS_IN_YEAR
        last_child_month = birth + p.child_age_limit * MONTHS_IN_YEAR
        # Regulation 3(3)(d)(ii): on the older benefits the second amount runs
        # to the first anniversary of the due date if that is later. The
        # Universal Credit and Pension Credit paragraphs, (da) and (db), stop
        # at the first birthday.
        runs_from_due_date = (due_date > 0) & child_on_older_benefits(person, period, p)
        last_higher_rate_month = min_(
            where(runs_from_due_date, max_(birth, due), birth)
            + p.higher_rate_age_limit * MONTHS_IN_YEAR,
            last_child_month,
        )
        first_eligible_month = max_(birth, start)
        child_months = max_(min_(last_child_month, end) - first_eligible_month, 0)
        # Paragraphs (d), (da) and (db) each need the mother to be 16. Paragraph
        # (5) gives her amount to the child where she lacks parental
        # responsibility, but does not lift the age condition. The youngest
        # flagged parent's birthday stands for the mother's.
        mother_reaches_age_limit = person.benunit.max(
            where(
                person("is_parent", period),
                birth + p.mother_age_limit * MONTHS_IN_YEAR,
                -np.inf,
            )
        )
        higher_rate_months = max_(
            min_(last_higher_rate_month, end)
            - max_(first_eligible_month, mother_reaches_age_limit),
            0,
        )
        child_weeks = (
            (child_months + higher_rate_months * (p.higher_rate_multiplier - 1))
            * WEEKS_IN_YEAR
            / MONTHS_IN_YEAR
        )
        pregnancy_weeks = clip(
            person("healthy_start_pregnancy_paid_weeks", period), 0, WEEKS_IN_YEAR
        )
        # Regulation 3(3)(b): under 18, pregnancy needs no qualifying benefit.
        eligible_in_pregnancy = (age < p.pregnancy_benefit_exception_age_limit) | (
            person("healthy_start_eligible_for_pregnancy", period)
        )
        weeks = (
            child_weeks * person("healthy_start_eligible_for_children", period)
            + pregnancy_weeks * eligible_in_pregnancy
        )
        return (
            in_scheme_area
            * person.benunit("would_claim_healthy_start", period)
            * p.basic_rate
            * weeks
        )
